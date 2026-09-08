"""Serper.dev Search API Provider"""

from __future__ import annotations

from typing import Dict, List, Optional

import httpx

from search_cli.errors import ProviderMissingKey
from search_cli.models import SearchRequest, SearchResult, SearchResponse
from search_cli.providers.base import BaseSearchProvider

SERPER_API_URL = "https://google.serper.dev/search"


class SerperProvider(BaseSearchProvider):
    name = "serper"
    display_name = "Serper.dev"
    cost_per_1k = 1.0

    def __init__(self, api_key: Optional[str] = None, **kwargs):
        super().__init__(api_key, **kwargs)

    async def search(self, req: SearchRequest) -> SearchResponse:
        if not self.api_key:
            raise ProviderMissingKey(
                "Serper.dev 需要 API Key。\n"
                "  1. 访问 https://serper.dev 注册（免费 2500 次）\n"
                "  2. 运行 search config 配置\n"
            )

        headers = {
            "X-API-KEY": self.api_key,
            "Content-Type": "application/json",
        }

        payload: dict = {
            "q": req.query,
            "num": min(req.count, 20),
        }

        if req.language:
            payload["hl"] = req.language.replace("-", "_")
        if req.safe_search:
            payload["safe"] = "active"

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                SERPER_API_URL,
                headers=headers,
                json=payload,
            )

            if response.status_code == 401:
                raise PermissionError("Serper API Key 无效")
            elif response.status_code == 429:
                raise ValueError("Serper API 请求超限")
            elif response.status_code != 200:
                raise ValueError(
                    f"Serper API 返回错误 (HTTP {response.status_code}): {response.text[:200]}"
                )

            data = response.json()
            return self._parse_response(data, req)

    def _parse_response(self, data: dict, req: SearchRequest) -> SearchResponse:
        results: List[SearchResult] = []

        for item in data.get("organic", []):
            r = SearchResult(
                title=item.get("title", ""),
                url=item.get("link", ""),
                snippet=item.get("snippet", ""),
                score=item.get("position", 99) / 100.0,
                source="web",
                provider="serper",
            )
            pos = item.get("position", 99)
            r.score = max(0, 1.0 - pos / 100)
            results.append(r)

        answer_box = data.get("answerBox")
        if answer_box:
            results.insert(0, SearchResult(
                title=answer_box.get("title", "精选答案"),
                url=answer_box.get("link", ""),
                snippet=answer_box.get("snippet", ""),
                score=1.0,
                source="featured_snippet",
                provider="serper",
            ))

        kg = data.get("knowledgeGraph")
        if kg:
            results.insert(1, SearchResult(
                title=kg.get("title", ""),
                url=kg.get("website", ""),
                snippet=kg.get("description", ""),
                score=0.95,
                source="knowledge_graph",
                provider="serper",
            ))

        related = data.get("relatedSearches", [])
        for item in related[:3]:
            results.append(SearchResult(
                title=f"相关搜索: {item}",
                url=f"https://google.com/search?q={item}",
                snippet="",
                score=0.1,
                source="related",
                provider="serper",
            ))

        return SearchResponse(
            results=results[: req.count],
            total=len(results),
            provider="serper",
        )
