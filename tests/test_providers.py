"""Provider 系统测试"""

import pytest

from search_cli.providers import get_provider, list_providers, register_provider
from search_cli.providers.base import BaseSearchProvider
from search_cli.providers.brave import BraveProvider
from search_cli.providers.querit import QueritProvider
from search_cli.config import Config
from search_cli.errors import ProviderMissingKey
from search_cli.models import SearchRequest


class TestProviderRegistry:
    def test_list_providers(self):
        providers = list_providers()
        assert "brave" in providers
        assert "querit" in providers

    def test_get_provider_brave(self):
        provider = get_provider("brave")
        assert isinstance(provider, BraveProvider)
        assert provider.name == "brave"

    def test_get_provider_querit(self):
        provider = get_provider("querit")
        assert isinstance(provider, QueritProvider)
        assert provider.name == "querit"

    def test_get_provider_with_config(self):
        cfg = Config()
        cfg.set_provider_config("querit", {"api_key": "test-key"})
        provider = get_provider("querit", cfg)
        assert provider.api_key == "test-key"

    def test_get_nonexistent_provider(self):
        with pytest.raises(ValueError):
            get_provider("nonexistent")

    def test_custom_provider_registration(self):
        class TestProvider(BaseSearchProvider):
            name = "test_provider"
            display_name = "Test"
            cost_per_1k = 0.0

            async def search(self, req):
                from search_cli.models import SearchResponse
                return SearchResponse(results=[])

        register_provider(TestProvider)
        providers = list_providers()
        assert "test_provider" in providers


class TestBraveProvider:
    def test_provider_attributes(self):
        p = BraveProvider()
        assert p.name == "brave"
        assert p.cost_per_1k == 5.0
        assert p.is_configured is False

    def test_provider_with_key(self):
        p = BraveProvider(api_key="test-key")
        assert p.is_configured is True

    def test_search_without_key(self):
        """无 Key 时应给出明确提示"""
        p = BraveProvider()
        req = SearchRequest(query="test")
        with pytest.raises(ProviderMissingKey) as exc:
            import asyncio
            asyncio.run(p.search(req))
        assert "API Key" in str(exc.value)


class TestQueritProvider:
    def test_provider_attributes(self):
        p = QueritProvider()
        assert p.name == "querit"
        assert p.cost_per_1k == 4.0

    def test_provider_with_base_url(self):
        p = QueritProvider(api_key="k", base_url="https://custom.url/api")
        assert p.base_url == "https://custom.url/api"

    def test_search_without_key(self):
        p = QueritProvider()
        req = SearchRequest(query="test")
        with pytest.raises(ProviderMissingKey) as exc:
            import asyncio
            asyncio.run(p.search(req))
        assert "API Key" in str(exc.value)
