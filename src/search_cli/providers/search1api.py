"""Search1API Provider"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import httpx

from search_cli.errors import ProviderMissingKey
from search_cli.models import SearchRequest, SearchResult, SearchResponse
from search_cli.providers.base import BaseSearchProvider

SEARCH1API_URL = "https://api.search1api.com/search"


class Search1APIProvider(BaseSearchProvider):
    name = "search1api"
    display_name = "Search1API"
    cost_per_1k = 1.2

    ENGINES = [
        "google", "bing", "duckduckgo", "yandex", "yahoo",
        "baidu", "sogou", "quark", "360",
        "wechat", "bilibili", "zhihu",
        "reddit", "github", "arxiv", "hackernews",
        "wikipedia", "imdb", "reuters",
    ]

    ENGINE_LANG_HINT: Dict[str, str] = {
        "baidu": "zh-CN", "sogou": "zh-CN", "quark": "zh-CN", "360": "zh-CN",
        "wechat": "zh-CN", "bilibili": "zh-CN", "zhihu": "zh-CN",
        "reddit": "en", "github": "en", "arxiv": "en", "hackernews": "en",
    }

    def __init__(self, api_key: Optional[str] = None, **kwargs):
        super().__init__(api_key, **kwargs)

    async def search(self, req: SearchRequest) -> SearchResponse:
        if not self.api_key:
            raise ProviderMissingKey(
                "Search1API 需要 API Key。\n"
                "  1. 访问 https://search1api.com 注册\n"
                "  2. 运行 search config 配置\n"
            )

        engine = self._pick_engine(req.language or "")

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        payload: Dict[str, Any] = {
            "query": req.query,
            "engine": engine,
            "max_results": min(req.count, 20),
        }

        if req.time_range:
            payload["time_range"] = self._map_time_range(req.time_range)
        if req.language:
            payload["language"] = req.language
        if req.sites_exclude:
            payload["exclude_sites"] = req.sites_exclude
        if req.raw_content:
            payload["crawl_results"] = min(req.count, 5)

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                SEARCH1API_URL,
                headers=headers,
                json=payload,
            )

            if response.status_code == 401:
                raise PermissionError("Search1API Key 无效")
            elif response.status_code == 429:
                raise ValueError("Search1API 请求超限")
            elif response.status_code != 200:
                raise ValueError(
                    f"Search1API 返回错误 (HTTP {response.status_code}): {response.text[:200]}"
                )

            data = response.json()
            return self._parse_response(data, req, engine)

    def _pick_engine(self, language: str) -> str:
        lang = language.lower()
        if lang.startswith("zh"):
            return "baidu"
        return "google"

    def _parse_response(self, data: dict, req: SearchRequest, engine: str) -> SearchResponse:
        results: List[SearchResult] = []
        raw_results = data.get("results", data.get("organic", []))

        for item in raw_results:
            snippet = item.get("snippet") or item.get("description", "")
            content = None
            if req.raw_content:
                content = item.get("content") or item.get("text")

            result = SearchResult(
                title=item.get("title", ""),
                url=item.get("link") or item.get("url", ""),
                snippet=snippet,
                content=content,
                score=item.get("score", 0.5),
                published=item.get("date", item.get("published", "")),
                source=engine,
                language=req.language or "",
                provider="search1api",
            )
            results.append(result)

        return SearchResponse(
            results=results[: req.count],
            total=len(results),
            provider="search1api",
        )

    @staticmethod
    def _map_time_range(tr: str) -> str:
        return {"d1": "day", "w1": "week", "m1": "month", "y1": "year"}.get(tr, "week")

    def list_engines(self) -> List[str]:
        return self.ENGINES.copy()
