"""Tavily Search API Provider"""

from __future__ import annotations

from typing import Dict, List, Optional

import httpx

from search_cli.errors import ProviderMissingKey
from search_cli.models import SearchRequest, SearchResult, SearchResponse
from search_cli.providers.base import BaseSearchProvider

TAVILY_SEARCH_URL = "https://api.tavily.com/search"
TAVILY_EXTRACT_URL = "https://api.tavily.com/extract"


class TavilyProvider(BaseSearchProvider):
    name = "tavily"
    display_name = "Tavily"
    cost_per_1k = 8.0

    def __init__(self, api_key: Optional[str] = None, **kwargs):
        super().__init__(api_key, **kwargs)

    async def search(self, req: SearchRequest) -> SearchResponse:
        if not self.api_key:
            raise ProviderMissingKey(
                "Tavily 需要 API Key。\n"
                "  1. 访问 https://tavily.com 注册并获取 API Key\n"
                "  2. 运行 search config 配置\n"
            )

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }

        payload: dict = {
            "query": req.query,
            "search_depth": "advanced" if req.raw_content else "basic",
            "max_results": min(req.count, 20),
            "include_answer": True,
            "include_raw_content": req.raw_content,
        }

        if req.time_range:
            payload["time_range"] = self._map_time_range(req.time_range)
        if req.language:
            payload["lang"] = req.language
        if req.sites_include:
            payload["include_domains"] = req.sites_include
        if req.sites_exclude:
            payload["exclude_domains"] = req.sites_exclude
        if req.safe_search:
            payload["topic"] = "general"

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                TAVILY_SEARCH_URL,
                headers=headers,
                json=payload,
            )

            if response.status_code == 401:
                raise PermissionError("Tavily API Key 无效，请检查配置")
            elif response.status_code == 429:
                raise ValueError("Tavily API 请求频率超限")
            elif response.status_code != 200:
                raise ValueError(
                    f"Tavily API 返回错误 (HTTP {response.status_code}): {response.text[:200]}"
                )

            data = response.json()
            return self._parse_response(data, req)

    async def extract(self, urls: List[str]) -> List[SearchResult]:
        """提取指定 URL 的完整内容"""
        if not self.api_key:
            raise ProviderMissingKey("Tavily 需要 API Key")

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }
        payload = {"urls": urls}
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(TAVILY_EXTRACT_URL, headers=headers, json=payload)
            if resp.status_code != 200:
                raise ValueError(f"Extract 失败: {resp.text[:200]}")
            data = resp.json()
            results = []
            for item in data.get("results", []):
                results.append(SearchResult(
                    title=item.get("title", ""),
                    url=item.get("url", ""),
                    snippet=item.get("content", "")[:300],
                    content=item.get("content"),
                    provider="tavily",
                ))
            return results

    def _parse_response(self, data: dict, req: SearchRequest) -> SearchResponse:
        results: List[SearchResult] = []
        raw = data.get("results", [])

        for item in raw:
            r = SearchResult(
                title=item.get("title", ""),
                url=item.get("url", ""),
                snippet=item.get("content", "")[:300],
                content=item.get("raw_content") if req.raw_content else None,
                score=item.get("score", 0.0),
                published=item.get("published_date", ""),
                source="web",
                provider="tavily",
            )
            results.append(r)

        answer = data.get("answer", "")
        if answer and not results:
            results.append(SearchResult(
                title=f"AI 摘要: {req.query}",
                url="",
                snippet=answer[:300],
                content=answer,
                score=1.0,
                provider="tavily",
            ))

        return SearchResponse(
            results=results[: req.count],
            total=len(results),
            provider="tavily",
        )

    @staticmethod
    def _map_time_range(tr: str) -> str:
        return {"d1": "day", "w1": "week", "m1": "month", "y1": "year"}.get(tr, "week")
