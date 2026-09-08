"""混合搜索测试"""

import pytest

from search_cli.hybrid import url_fingerprint, merge_results
from search_cli.models import SearchResult, SearchResponse


class TestUrlFingerprint:
    def test_same_url_normalized(self):
        fp1 = url_fingerprint("https://example.com/page")
        fp2 = url_fingerprint("http://EXAMPLE.COM/page/")
        assert fp1 == fp2

    def test_different_urls(self):
        fp1 = url_fingerprint("https://example.com/a")
        fp2 = url_fingerprint("https://example.com/b")
        assert fp1 != fp2

    def test_trailing_slash(self):
        fp1 = url_fingerprint("https://example.com/")
        fp2 = url_fingerprint("https://example.com")
        assert fp1 == fp2


class TestMergeResults:
    def test_simple_merge(self):
        r1 = SearchResult(title="A", url="https://a.com", snippet="a", score=0.9, provider="brave")
        r2 = SearchResult(title="B", url="https://b.com", snippet="b", score=0.8, provider="tavily")

        resp1 = SearchResponse(results=[r1], total=1, provider="brave")
        resp2 = SearchResponse(results=[r2], total=1, provider="tavily")

        merged = merge_results([("brave", resp1), ("tavily", resp2)])

        assert len(merged.results) == 2
        assert merged.provider == "hybrid(brave+tavily)"

    def test_dedup_same_url(self):
        r1 = SearchResult(title="Same", url="https://example.com", snippet="v1", score=0.9)
        r2 = SearchResult(title="Same", url="https://EXAMPLE.COM/", snippet="v2", score=0.8)

        resp1 = SearchResponse(results=[r1], total=1, provider="brave")
        resp2 = SearchResponse(results=[r2], total=1, provider="querit")

        merged = merge_results([("brave", resp1), ("querit", resp2)])
        assert len(merged.results) == 1  # 去重

    def test_score_weighting(self):
        """不同 Provider 的权重影响排序"""
        r1 = SearchResult(title="High", url="https://a.com", snippet="",
                          score=1.0, provider="tavily")
        r2 = SearchResult(title="Low", url="https://b.com", snippet="",
                          score=1.0, provider="serper")

        resp1 = SearchResponse(results=[r1], total=1, provider="tavily")
        resp2 = SearchResponse(results=[r2], total=1, provider="serper")

        # Tavily weight=1.0, Serper weight=0.85
        # 所以 r1.score=1.0, r2.score=0.85
        merged = merge_results([("tavily", resp1), ("serper", resp2)])
        assert merged.results[0].provider == "tavily"
        assert merged.results[0].score > merged.results[1].score

    def test_empty_results(self):
        resp1 = SearchResponse(results=[], total=0, provider="brave")
        resp2 = SearchResponse(results=[], total=0, provider="querit")

        merged = merge_results([("brave", resp1), ("querit", resp2)])
        assert len(merged.results) == 0

    def test_max_elapsed(self):
        r = SearchResult(title="T", url="https://x.com", snippet="s")
        resp1 = SearchResponse(results=[r], total=1, elapsed_ms=100, provider="brave")
        resp2 = SearchResponse(results=[r], total=1, elapsed_ms=500, provider="querit")

        merged = merge_results([("brave", resp1), ("querit", resp2)])
        assert merged.elapsed_ms == 500

    def test_skip_empty_url(self):
        r1 = SearchResult(title="No URL", url="", snippet="test", score=0.9)
        r2 = SearchResult(title="Has URL", url="https://valid.com", snippet="test", score=0.8)

        resp = SearchResponse(results=[r1, r2], total=2, provider="test")
        merged = merge_results([("test", resp)])

        assert len(merged.results) == 1
        assert merged.results[0].url == "https://valid.com"
