"""Brave Search API Provider"""

from __future__ import annotations

from typing import Dict, List, Optional

import httpx

from search_cli.errors import ProviderMissingKey
from search_cli.models import SearchRequest, SearchResult, SearchResponse
from search_cli.providers.base import BaseSearchProvider

BRAVE_WEB_SEARCH_URL = "https://api.search.brave.com/res/v1/web/search"
BRAVE_FREE_KEY = ""


class BraveProvider(BaseSearchProvider):
    name = "brave"
    display_name = "Brave Search"
    cost_per_1k = 5.0

    def __init__(self, api_key: Optional[str] = None, **kwargs):
        super().__init__(api_key, **kwargs)

    async def search(self, req: SearchRequest) -> SearchResponse:
        if not self.api_key:
            raise ProviderMissingKey(
                "Brave Search 需要 API Key。\n"
                "  1. 访问 https://brave.com/search/api/ 注册免费账号\n"
                "  2. 运行 search config 配置 API Key\n"
            )

        headers = {
            "Accept": "application/json",
            "Accept-Encoding": "gzip",
            "X-Subscription-Token": self.api_key,
        }

        params: Dict[str, str] = {
            "q": req.query,
            "count": str(min(req.count, 20)),
            "offset": str(req.offset),
        }

        if req.language:
            params["lang"] = req.language
        if req.region:
            params["country"] = req.region
        if req.safe_search:
            params["safesearch"] = "strict"
        else:
            params["safesearch"] = "off"
        if req.time_range:
            params["freshness"] = self._map_time_range(req.time_range)

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                BRAVE_WEB_SEARCH_URL,
                headers=headers,
                params=params,
            )

            if response.status_code == 401:
                raise PermissionError("Brave API Key 无效，请检查配置")
            elif response.status_code == 429:
                raise ProviderMissingKey("Brave API 请求频率超限，请稍后再试")
            elif response.status_code != 200:
                raise ValueError(
                    f"Brave API 返回错误 (HTTP {response.status_code}): {response.text[:200]}"
                )

            data = response.json()
            return self._parse_response(data, req)

    def _parse_response(self, data: dict, req: SearchRequest) -> SearchResponse:
        results: List[SearchResult] = []
        web_results = data.get("web", {}).get("results", [])

        for item in web_results:
            result = SearchResult(
                title=item.get("title", ""),
                url=item.get("url", ""),
                snippet=item.get("description", ""),
                score=item.get("score", 0.0),
                published=item.get("age", ""),
                source="web",
                language=req.language or "",
                provider="brave",
            )
            results.append(result)

        total = data.get("web", {}).get("total_results", len(results))

        return SearchResponse(
            results=results[: req.count],
            total=total,
            provider="brave",
        )

    @staticmethod
    def _map_time_range(tr: str) -> str:
        mapping = {"d1": "pd", "w1": "pw", "m1": "pm", "y1": "py"}
        return mapping.get(tr, "pd")
