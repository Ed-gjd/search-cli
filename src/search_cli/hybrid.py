"""混合搜索 —— 多引擎并行查询，自动去重合并排序

search --hybrid "关键词"
  → 同时查询默认 Provider + 备用 Provider
  → 按 URL 去重
  → 按分数加权合并排序
  → 返回统一结果
"""

from __future__ import annotations

import hashlib
from typing import Callable, List, Optional, Tuple

from search_cli.config import Config
from search_cli.models import SearchRequest, SearchResult, SearchResponse
from search_cli.providers import get_provider, get_provider_names

# 每个 Provider 的权重（会影响合并排序时的分数）
PROVIDER_WEIGHTS = {
    "tavily": 1.0,
    "querit": 1.0,
    "brave": 0.9,
    "serper": 0.85,
    "search1api": 0.9,
}


def url_fingerprint(url: str) -> str:
    """URL 去重指纹（忽略协议和末尾斜杠）"""
    url = url.strip().lower()
    url = url.replace("https://", "").replace("http://", "")
    url = url.rstrip("/")
    return hashlib.md5(url.encode()).hexdigest()


def merge_results(responses: List[Tuple[str, SearchResponse]]) -> SearchResponse:
    """合并多个 Provider 的结果，去重 + 重排序"""
    seen: set[str] = set()
    merged: List[SearchResult] = []
    total = 0
    max_elapsed = 0
    providers_used: List[str] = []

    for provider_name, resp in responses:
        if resp.elapsed_ms > max_elapsed:
            max_elapsed = resp.elapsed_ms
        total += resp.total
        providers_used.append(provider_name)

        weight = PROVIDER_WEIGHTS.get(provider_name, 0.5)

        for r in resp.results:
            fp = url_fingerprint(r.url)
            if fp in seen:
                continue
            if not r.url:
                continue
            seen.add(fp)

            # 按权重调整分数
            r.score = r.score * weight
            merged.append(r)

    # 按分数降序排列
    merged.sort(key=lambda r: r.score, reverse=True)

    provider_tag = "+".join(providers_used)

    return SearchResponse(
        results=merged,
        total=len(merged),
        elapsed_ms=max_elapsed,
        provider=f"hybrid({provider_tag})",
    )


async def hybrid_search(
    req: SearchRequest,
    config: Config,
    providers: Optional[List[str]] = None,
    progress_callback: Optional[Callable[[str], None]] = None,
) -> SearchResponse:
    """执行混合搜索

    Args:
        req: 搜索请求
        config: 配置
        providers: 指定引擎列表，默认 [默认Provider, 首选备用]
        progress_callback: 进度回调

    Returns:
        合并后的搜索结果
    """
    if providers is None:
        providers = [
            config.default_provider,
            *[p for p in config.fallback_providers if p != config.default_provider],
        ]

    # 限制并发数，避免速率限制
    import asyncio
    semaphore = asyncio.Semaphore(3)

    async def _search_single(name: str) -> Tuple[str, Optional[SearchResponse]]:
        async with semaphore:
            try:
                provider_inst = get_provider(name, config)
                if progress_callback:
                    progress_callback(f"🔍 {name}...")
                resp = await provider_inst.search(req)
                return name, resp
            except Exception as e:
                if progress_callback:
                    progress_callback(f"⚠ {name}: {e}")
                return name, None

    tasks = [_search_single(name) for name in providers]
    results = await asyncio.gather(*tasks)

    # 过滤成功的结果
    valid: List[Tuple[str, SearchResponse]] = [
        (name, resp) for name, resp in results if resp is not None
    ]

    if not valid:
        raise RuntimeError(f"所有 Provider 都不可用: {providers}")

    return merge_results(valid)
