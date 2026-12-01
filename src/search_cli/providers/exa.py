"""Exa Provider —— 自有索引 + 神经检索；实测中文覆盖最好的一家"""

from __future__ import annotations

import datetime as dt
import re
from typing import List, Optional

import httpx

from search_cli.errors import ProviderMissingKey
from search_cli.models import SearchRequest, SearchResult, SearchResponse
from search_cli.providers.base import BaseSearchProvider

DEFAULT_BASE_URL = "https://api.exa.ai"


def _published_after(time_range: Optional[str]) -> Optional[str]:
    """把 d1/w1/m1/y1 转成 Exa 要的 ISO 日期"""
    if not time_range:
        return None
    m = re.fullmatch(r"([dwmy])(\d+)", time_range.strip().lower())
    if not m:
        return None
    unit, n = m.group(1), int(m.group(2))
    days = {"d": 1, "w": 7, "m": 30, "y": 365}[unit] * n
    return (dt.date.today() - dt.timedelta(days=days)).isoformat()


class ExaProvider(BaseSearchProvider):
    name = "exa"
    display_name = "Exa"
    # $7/1k 搜索 + 摘要约 $1/1k 页 ≈ $0.012/次（默认 5 条）
    cost_per_1k = 12.0

    def __init__(self, api_key: Optional[str] = None, **kwargs):
        super().__init__(api_key, **kwargs)
        self.base_url = (kwargs.get("base_url") or DEFAULT_BASE_URL).rstrip("/")
        self.last_cost: Optional[float] = None

    async def search(self, req: SearchRequest) -> SearchResponse:
        if not self.api_key:
            raise ProviderMissingKey(
                "Exa 需要 API Key。\n"
                "  1. 访问 https://dashboard.exa.ai/api-keys 注册（不要绑卡）\n"
                "  2. 运行 search config 配置，或设环境变量 EXA_API_KEY\n"
                "  提示: 每月 $10 免费信用，Lite $4/1k\n"
            )

        headers = {"x-api-key": self.api_key, "Content-Type": "application/json"}
        payload: dict = {
            "query": req.query,
            "numResults": max(1, min(req.count, 20)),
            "type": "auto",
            # 只要命中的片段，不取全文：正文按页计费，全文会再多花几美分
            "contents": {"highlights": {"maxCharacters": 400}},
        }
        if req.raw_content:
            payload["contents"]["text"] = {"maxCharacters": 4000}
        if req.sites_include:
            payload["includeDomains"] = req.sites_include
        if req.sites_exclude:
            payload["excludeDomains"] = req.sites_exclude
        after = _published_after(req.time_range)
        if after:
            payload["startPublishedDate"] = after

        async with httpx.AsyncClient(timeout=40.0) as client:
            response = await client.post(
                f"{self.base_url}/search", headers=headers, json=payload
            )

        if response.status_code == 401:
            raise PermissionError("Exa API Key 无效，请检查配置")
        if response.status_code == 429:
            raise ValueError("Exa 速率超限或免费额度已用尽，请稍后再试")
        if response.status_code != 200:
            raise ValueError(
                f"Exa API 返回错误 (HTTP {response.status_code}): {response.text[:200]}"
            )

        return self._parse_response(response.json(), req)

    def _parse_response(self, data: dict, req: SearchRequest) -> SearchResponse:
        results: List[SearchResult] = []
        for item in data.get("results", []) or []:
            highlights = item.get("highlights") or []
            text = item.get("text") or ""
            snippet = " … ".join(str(h) for h in highlights)[:600] or text[:600]
            results.append(
                SearchResult(
                    title=item.get("title") or item.get("url", ""),
                    url=item.get("url", ""),
                    snippet=snippet,
                    content=text or None,
                    score=float(item.get("score") or 0.0),
                    published=item.get("publishedDate") or "",
                    source="web",
                    language=req.language or "",
                    provider="exa",
                )
            )

        cost = (data.get("costDollars") or {}).get("total")
        self.last_cost = float(cost) if isinstance(cost, (int, float)) else None

        return SearchResponse(
            results=results[: req.count],
            total=len(results),
            query_id=str(data.get("requestId") or ""),
            elapsed_ms=0,
            provider="exa",
        )
