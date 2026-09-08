"""Provider 抽象基类 —— 所有搜索服务适配器需实现此接口"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Optional

from search_cli.models import ProviderStatus, SearchRequest, SearchResponse


class BaseSearchProvider(ABC):
    """所有搜索 Provider 必须实现的接口"""

    # Provider 唯一标识
    name: str = "base"

    # 友好名称
    display_name: str = "Base"

    # 每千次请求费用 (USD)
    cost_per_1k: float = 0.0

    def __init__(self, api_key: Optional[str] = None, **kwargs):
        self.api_key = api_key or ""
        self._extra = kwargs

    @abstractmethod
    async def search(self, req: SearchRequest) -> SearchResponse:
        """执行搜索"""
        ...

    def health_check(self) -> ProviderStatus:
        """检查 API 连通性（默认实现：发一个简单搜索）"""
        import asyncio
        import time

        start = time.monotonic()
        try:
            result = asyncio.run(self.search(SearchRequest(query="test", count=1)))
            latency = (time.monotonic() - start) * 1000
            return ProviderStatus(
                name=self.name,
                available=True,
                latency_ms=latency,
                configured=bool(self.api_key),
            )
        except Exception as e:
            latency = (time.monotonic() - start) * 1000
            return ProviderStatus(
                name=self.name,
                available=False,
                latency_ms=latency,
                error=str(e),
                configured=bool(self.api_key),
            )

    @property
    def is_configured(self) -> bool:
        """是否已配置 API Key"""
        return bool(self.api_key)

    def __repr__(self) -> str:
        return f"<{self.display_name}>"
