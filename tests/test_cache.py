"""缓存系统测试"""

import time

from search_cli.cache import SearchCache, get_cache
from search_cli.models import SearchResult, SearchResponse


class TestSearchCache:
    def test_cache_hit(self):
        cache = SearchCache(ttl=300)
        resp = SearchResponse(
            results=[SearchResult(title="T", url="https://x.com", snippet="S")],
            provider="brave",
        )

        cache.set("brave", "test query", resp)
        cached = cache.get("brave", "test query")

        assert cached is not None
        assert cached.results[0].title == "T"

    def test_cache_miss_different_query(self):
        cache = SearchCache(ttl=300)
        resp = SearchResponse(results=[], provider="brave")

        cache.set("brave", "query A", resp)
        cached = cache.get("brave", "query B")

        assert cached is None

    def test_cache_expiry(self):
        cache = SearchCache(ttl=0.1)  # 100ms TTL
        resp = SearchResponse(results=[], provider="brave")

        cache.set("brave", "test", resp)
        time.sleep(0.15)
        cached = cache.get("brave", "test")

        assert cached is None

    def test_cache_disabled(self):
        cache = SearchCache(ttl=0)  # 禁用缓存
        assert cache.is_enabled is False

        resp = SearchResponse(results=[], provider="brave")
        cache.set("brave", "test", resp)
        cached = cache.get("brave", "test")

        assert cached is None

    def test_cache_invalidate_all(self):
        cache = SearchCache(ttl=300)
        cache.set("brave", "q1", SearchResponse(results=[], provider="brave"))
        cache.set("querit", "q2", SearchResponse(results=[], provider="querit"))

        assert cache.size == 2

        cache.invalidate()
        assert cache.size == 0

    def test_cache_invalidate_provider(self):
        cache = SearchCache(ttl=300)
        cache.set("brave", "q1", SearchResponse(results=[], provider="brave"))
        cache.set("querit", "q2", SearchResponse(results=[], provider="querit"))

        assert cache.size == 2

        cache.invalidate(provider="brave")
        assert cache.size == 1

    def test_cache_max_size(self):
        cache = SearchCache(ttl=300, maxsize=3)

        for i in range(5):
            cache.set("brave", f"query_{i}", SearchResponse(results=[], provider="brave"))

        assert cache.size <= 3

    def test_lru_behavior(self):
        """最近使用的应该保留，最久未用的被淘汰"""
        cache = SearchCache(ttl=300, maxsize=3)

        cache.set("brave", "a", SearchResponse(results=[]))
        cache.set("brave", "b", SearchResponse(results=[]))
        cache.set("brave", "c", SearchResponse(results=[]))

        # 访问 a，让它成为最近使用
        cache.get("brave", "a")

        # 再添加一个，应该淘汰 b（最久未用）
        cache.set("brave", "d", SearchResponse(results=[]))

        assert cache.get("brave", "a") is not None  # 最近使用，应保留
        assert cache.get("brave", "b") is None  # 应被淘汰
        assert cache.get("brave", "d") is not None


class TestGlobalCache:
    def test_get_cache(self):
        cache = get_cache()
        assert cache is not None
        assert cache.is_enabled is True

    def test_get_cache_with_ttl(self):
        cache = get_cache(ttl=600)
        assert cache.is_enabled is True
