"""核心模型测试"""

import pytest
from search_cli.models import SearchRequest, SearchResult, SearchResponse
from search_cli.models import ProviderStatus, SearchCost


class TestSearchRequest:
    def test_default_values(self):
        req = SearchRequest(query="test")
        assert req.query == "test"
        assert req.count == 10
        assert req.offset == 0
        assert req.language is None
        assert req.time_range is None

    def test_all_fields(self):
        req = SearchRequest(
            query="hello world",
            count=20,
            offset=5,
            language="zh-CN",
            region="cn",
            time_range="w1",
            sites_exclude=["bad.com"],
            sites_include=["good.com"],
            raw_content=True,
            safe_search=False,
        )
        assert req.query == "hello world"
        assert req.count == 20
        assert req.sites_exclude == ["bad.com"]
        assert req.raw_content is True
        assert req.safe_search is False


class TestSearchResult:
    def test_defaults(self):
        r = SearchResult(title="T", url="https://example.com", snippet="S")
        assert r.title == "T"
        assert r.score == 0.0
        assert r.provider == ""

    def test_to_markdown(self):
        r = SearchResult(
            title="Test Title",
            url="https://example.com",
            snippet="This is a snippet",
            published="2026-07-01",
        )
        md = r.to_markdown()
        assert "Test Title" in md
        assert "example.com" in md
        assert "2026-07-01" in md

    def test_to_dict(self):
        r = SearchResult(title="T", url="https://example.com", snippet="S")
        d = r.to_dict()
        assert d["title"] == "T"
        assert d["score"] == 0.0


class TestSearchResponse:
    def test_empty(self):
        resp = SearchResponse(results=[])
        assert resp.empty is True
        assert len(resp) == 0

    def test_with_results(self):
        results = [
            SearchResult(title="A", url="https://a.com", snippet="a"),
            SearchResult(title="B", url="https://b.com", snippet="b"),
        ]
        resp = SearchResponse(results=results, total=2, provider="brave")
        assert resp.empty is False
        assert len(resp) == 2
        assert resp.provider == "brave"

    def test_to_json(self):
        results = [
            SearchResult(title="Test", url="https://test.com", snippet="Hello")
        ]
        resp = SearchResponse(results=results, total=1, elapsed_ms=123)
        json_str = resp.to_json()
        assert "Test" in json_str
        assert "123" in json_str


class TestProviderStatus:
    def test_available(self):
        s = ProviderStatus(name="brave", available=True, latency_ms=100)
        assert s.available is True
        assert s.latency_ms == 100

    def test_unavailable(self):
        s = ProviderStatus(name="querit", available=False, error="timeout")
        assert s.available is False
        assert s.error == "timeout"


class TestSearchCost:
    def test_zero_cost(self):
        c = SearchCost(provider="brave", cost_per_1k=5.0)
        assert "免费" in str(c)

    def test_has_cost(self):
        c = SearchCost(provider="querit", queries=10, cost_per_1k=4.0, estimated_cost=0.04)
        assert "$0.04" in str(c)
