"""Querit AI Search API Provider"""

from __future__ import annotations

from typing import Dict, List, Optional

import httpx

from search_cli.errors import ProviderMissingKey
from search_cli.models import SearchRequest, SearchResult, SearchResponse
from search_cli.providers.base import BaseSearchProvider

DEFAULT_BASE_URL = "https://api.querit.ai/v1"

# 官方 languages.include 只接受这八个值，没有 chinese —— 中文 query 一律不过滤
_SUPPORTED_LANGS = {
    "en": "english", "english": "english",
    "ja": "japanese", "japanese": "japanese",
    "ko": "korean", "korean": "korean",
    "de": "german", "german": "german",
    "fr": "french", "french": "french",
    "es": "spanish", "spanish": "spanish",
    "pt": "portuguese", "portuguese": "portuguese",
    "ru": "russian", "russian": "russian",
}


def _querit_language(language: Optional[str]) -> Optional[str]:
    if not language:
        return None
    return _SUPPORTED_LANGS.get(language.strip().lower())


class QueritProvider(BaseSearchProvider):
    name = "querit"
    display_name = "Querit AI"
    cost_per_1k = 4.0

    def __init__(self, api_key: Optional[str] = None, **kwargs):
        super().__init__(api_key, **kwargs)
        self.base_url = kwargs.get("base_url", DEFAULT_BASE_URL)
        self.base_url = self.base_url.rstrip("/")

    async def search(self, req: SearchRequest) -> SearchResponse:
        if not self.api_key:
            raise ProviderMissingKey(
                "Querit AI 需要 API Key。\n"
                "  1. 访问 https://querit.ai 注册并获取 API Key\n"
                "  2. 运行 search config 配置\n"
                "  提示: 新用户有 1000 次免费请求额度\n"
            )

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        payload: dict = {
            "query": req.query,
            "count": min(req.count, 50),
        }

        # 官方只认 filters 下的四个维度；语言枚举不含中文，中文 query 不要传过滤
        if req.time_range:
            payload.setdefault("filters", {})
            payload["filters"]["timeRange"] = {"date": req.time_range}
        lang = _querit_language(req.language)
        if lang:
            payload.setdefault("filters", {})
            payload["filters"]["languages"] = {"include": [lang]}
        if req.sites_exclude or req.sites_include:
            payload.setdefault("filters", {})
            sites = payload["filters"].setdefault("sites", {})
            if req.sites_include:
                sites["include"] = req.sites_include
            if req.sites_exclude:
                sites["exclude"] = req.sites_exclude
        # 带时间范围时偏向新鲜结果，这是 Querit 唯一强过别家的场景
        if req.time_range:
            payload["rank"] = {"preference": "freshness"}

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{self.base_url}/search",
                headers=headers,
                json=payload,
            )

            if response.status_code == 401:
                raise PermissionError("Querit API Key 无效，请检查配置")
            elif response.status_code == 429:
                raise ValueError("Querit API 请求频率超限 (20 QPS)，请稍后再试")
            elif response.status_code != 200:
                raise ValueError(
                    f"Querit API 返回错误 (HTTP {response.status_code}): {response.text[:200]}"
                )

            data = response.json()
            return self._parse_response(data, req)

    def _parse_response(self, data: dict, req: SearchRequest) -> SearchResponse:
        results: List[SearchResult] = []
        raw_results = data.get("results", data.get("data", []))
        # 真实响应是 {"results": {"result": [...]}}，不是平铺数组
        if isinstance(raw_results, dict):
            raw_results = raw_results.get("result", [])

        for item in raw_results:
            result = SearchResult(
                title=item.get("title", ""),
                url=item.get("url", item.get("link", "")),
                snippet=item.get("snippet", item.get("description", "")),
                content=item.get("content", item.get("raw_content")),
                score=item.get("score", item.get("relevance", 0.0)),
                published=item.get("page_age") or item.get("published_date") or "",
                source=item.get("source", "web"),
                language=item.get("language", req.language or ""),
                provider="querit",
            )
            results.append(result)

        total = data.get("total", len(results))
        query_id = data.get("query_id", data.get("id", ""))
        elapsed = data.get("elapsed_ms", 0)

        return SearchResponse(
            results=results[: req.count],
            total=total,
            query_id=query_id,
            elapsed_ms=elapsed,
            provider="querit",
        )
