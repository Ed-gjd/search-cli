"""结果缓存 —— 内存 LRU 缓存"""

from __future__ import annotations

import time
from collections import OrderedDict
from typing import Optional

from search_cli.models import SearchResponse


class SearchCache:
    """搜索结果缓存（内存 LRU）

    相同 query 在 TTL 内不重复请求，节省 API 费用
    """

    def __init__(self, ttl: int = 300, maxsize: int = 128):
        self._ttl = ttl
        self._maxsize = maxsize
        self._cache: OrderedDict[str, tuple[float, SearchResponse]] = OrderedDict()

    def _make_key(
        self,
        provider: str,
        query: str,
        count: int = 10,
        time_range: Optional[str] = None,
    ) -> str:
        return f"{provider}:{query}:{count}:{time_range or ''}"

    def get(
        self,
        provider: str,
        query: str,
        count: int = 10,
        time_range: Optional[str] = None,
    ) -> Optional[SearchResponse]:
        if self._ttl <= 0:
            return None

        key = self._make_key(provider, query, count, time_range)
        entry = self._cache.get(key)
        if entry is None:
            return None

        timestamp, response = entry
        if time.monotonic() - timestamp > self._ttl:
            del self._cache[key]
            return None

        # 移到末尾（LRU）
        self._cache.move_to_end(key)
        return response

    def set(
        self,
        provider: str,
        query: str,
        response: SearchResponse,
        count: int = 10,
        time_range: Optional[str] = None,
    ):
        if self._ttl <= 0:
            return

        key = self._make_key(provider, query, count, time_range)

        # 如果满了，删除最早使用的
        if len(self._cache) >= self._maxsize:
            self._cache.popitem(last=False)

        self._cache[key] = (time.monotonic(), response)

    def invalidate(self, provider: Optional[str] = None):
        """清除缓存。如果指定 provider，只清除该 provider 的"""
        if provider is None:
            self._cache.clear()
        else:
            keys_to_delete = [k for k in self._cache if k.startswith(f"{provider}:")]
            for k in keys_to_delete:
                del self._cache[k]

    @property
    def size(self) -> int:
        return len(self._cache)

    @property
    def is_enabled(self) -> bool:
        return self._ttl > 0


# 全局缓存实例
GLOBAL_CACHE = SearchCache()


def get_cache(ttl: Optional[int] = None) -> SearchCache:
    """获取缓存实例，可选覆盖 TTL"""
    if ttl is not None:
        return SearchCache(ttl=ttl)
    return GLOBAL_CACHE
