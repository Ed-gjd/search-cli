"""完整 Provider 测试（Tavily / Serper / Search1API）"""

import pytest

from search_cli.providers.tavily import TavilyProvider
from search_cli.providers.serper import SerperProvider
from search_cli.providers.search1api import Search1APIProvider
from search_cli.providers import get_provider, list_providers, recommend_provider
from search_cli.config import Config
from search_cli.errors import ProviderMissingKey
from search_cli.models import SearchRequest


class TestTavilyProvider:
    def test_provider_attributes(self):
        p = TavilyProvider()
        assert p.name == "tavily"
        assert p.display_name == "Tavily"
        assert p.cost_per_1k == 8.0

    def test_search_without_key(self):
        p = TavilyProvider()
        with pytest.raises(ProviderMissingKey):
            import asyncio
            asyncio.run(p.search(SearchRequest(query="test")))

    def test_extract_without_key(self):
        p = TavilyProvider()
        with pytest.raises(ProviderMissingKey):
            import asyncio
            asyncio.run(p.extract(["https://example.com"]))


class TestSerperProvider:
    def test_provider_attributes(self):
        p = SerperProvider()
        assert p.name == "serper"
        assert p.display_name == "Serper.dev"
        assert p.cost_per_1k == 1.0

    def test_search_without_key(self):
        p = SerperProvider()
        with pytest.raises(ProviderMissingKey):
            import asyncio
            asyncio.run(p.search(SearchRequest(query="test")))

    def test_response_parsing(self):
        """测试 Serper 响应解析（不需要网络）"""
        p = SerperProvider()

        mock_data = {
            "organic": [
                {"title": "Test Result", "link": "https://example.com",
                 "snippet": "This is a test", "position": 1},
                {"title": "Second", "link": "https://test.com",
                 "snippet": "Second result", "position": 2},
            ],
            "answerBox": {"title": "Featured", "link": "https://featured.com",
                          "snippet": "Featured answer"},
            "knowledgeGraph": {"title": "Python", "website": "https://python.org",
                               "description": "Programming language"},
            "relatedSearches": ["Python 3", "Python vs Java"],
        }

        req = SearchRequest(query="python", count=5)
        resp = p._parse_response(mock_data, req)

        assert len(resp.results) > 0
        assert resp.provider == "serper"

        # 检查精选摘要排在最前
        assert resp.results[0].source == "featured_snippet"
        assert resp.results[0].score == 1.0

        # 检查知识图谱
        assert any(r.source == "knowledge_graph" for r in resp.results)


class TestSearch1APIProvider:
    def test_provider_attributes(self):
        p = Search1APIProvider()
        assert p.name == "search1api"
        assert p.display_name == "Search1API"
        assert p.cost_per_1k == 1.2

    def test_search_without_key(self):
        p = Search1APIProvider()
        with pytest.raises(ProviderMissingKey):
            import asyncio
            asyncio.run(p.search(SearchRequest(query="test")))

    def test_engine_selection(self):
        p = Search1APIProvider()
        assert p._pick_engine("zh-CN") == "baidu"
        assert p._pick_engine("zh") == "baidu"
        assert p._pick_engine("en") == "google"
        assert p._pick_engine("ja") == "google"

    def test_list_engines(self):
        p = Search1APIProvider()
        engines = p.list_engines()
        assert "google" in engines
        assert "baidu" in engines
        assert "wechat" in engines
        assert "bilibili" in engines
        assert len(engines) >= 15

    def test_response_parsing(self):
        p = Search1APIProvider()
        mock_data = {
            "results": [
                {"title": "Test", "link": "https://example.com",
                 "snippet": "Snippet text", "score": 0.9},
            ]
        }
        req = SearchRequest(query="test", count=5)
        resp = p._parse_response(mock_data, req, "google")
        assert len(resp.results) == 1
        assert resp.results[0].title == "Test"

    def test_response_parsing_alternative_format(self):
        p = Search1APIProvider()
        mock_data = {
            "organic": [
                {"title": "Alt", "url": "https://alt.com",
                 "description": "Desc text"},
            ]
        }
        req = SearchRequest(query="test")
        resp = p._parse_response(mock_data, req, "baidu")
        assert len(resp.results) == 1
        assert resp.results[0].title == "Alt"
        assert resp.results[0].url == "https://alt.com"


class TestProviderRegistry:
    def test_all_providers_registered(self):
        names = list_providers()
        assert "tavily" in names
        assert "serper" in names
        assert "search1api" in names
        assert "brave" in names
        assert "querit" in names
        assert len(names) >= 5

    def test_get_provider_info(self):
        from search_cli.providers import get_provider_info
        info = get_provider_info("tavily")
        assert info is not None
        assert info["name"] == "tavily"
        assert info["cost_per_1k"] == 8.0

        assert get_provider_info("nonexistent") is None

    def test_recommend_provider(self):
        from search_cli.config import Config

        # 有配置时才能推荐真实 Provider
        cfg = Config()
        cfg.set_provider_config("exa", {"api_key": "test"})
        cfg.set_provider_config("search1api", {"api_key": "test"})
        cfg.set_provider_config("tavily", {"api_key": "test"})
        cfg.set_provider_config("brave", {"api_key": "test"})

        # 中文 → exa（实测中文覆盖最好；search1api 降为末位备胎）
        assert recommend_provider("测试", language="zh-CN", config=cfg) == "exa"
        assert recommend_provider("测试", region="cn", config=cfg) == "exa"
        # Exa 额度烧光 → 退到 tavily
        assert recommend_provider("测试", language="zh-CN", config=cfg,
                                  spent_usd={"exa": 9.5}) == "tavily"
        # 对比查询 → tavily
        assert recommend_provider("compare A vs B", config=cfg) == "tavily"
        # 默认 → brave
        assert recommend_provider("hello world", language="en", config=cfg) == "brave"

        # 无配置时 → demo
        assert recommend_provider("hello") == "demo"
