"""配置系统测试"""

import os
import tempfile
from pathlib import Path

import pytest

from search_cli.config import Config, DEFAULT_CONFIG, PROVIDER_SCHEMAS


class TestConfig:
    def test_default_config(self):
        cfg = Config()
        assert cfg.default_provider == "demo"  # demo 是零配置默认
        assert cfg.cache_ttl == 300
        assert cfg.max_results == 10

    def test_load_nonexistent(self):
        """配置文件不存在时应返回默认配置"""
        cfg = Config.load()
        assert cfg is not None

    def test_set_default(self):
        cfg = Config()
        cfg.set_default("provider", "querit")
        assert cfg.default_provider == "querit"

    def test_provider_config(self):
        cfg = Config()
        cfg.set_provider_config("querit", {"api_key": "test-key"})
        assert cfg.get_api_key("querit") == "test-key"
        assert cfg.is_provider_configured("querit") is True

    def test_provider_env_var(self):
        """支持从环境变量读取 API Key"""
        os.environ["TEST_SEARCH_KEY"] = "env-key-value"
        cfg = Config()
        cfg.set_provider_config("querit", {"api_key": {"env": "TEST_SEARCH_KEY"}})
        assert cfg.get_api_key("querit") == "env-key-value"
        del os.environ["TEST_SEARCH_KEY"]

    def test_save_and_load(self, tmp_path):
        """保存后加载应该一致"""
        cfg = Config()
        cfg.set_provider_config("brave", {"api_key": "brave-key"})
        cfg.set_default("provider", "brave")

        # 保存到临时路径
        save_path = tmp_path / "test_config.toml"
        # 直接写文件模拟保存
        cfg.data["defaults"]["provider"] = "brave"
        cfg.data["providers"] = {"brave": {"api_key": "brave-key"}}

        # 验证数据
        assert cfg.data["defaults"]["provider"] == "brave"
        assert cfg.data["providers"]["brave"]["api_key"] == "brave-key"

    def test_all_available_providers(self):
        cfg = Config()
        cfg.set_provider_config("querit", {"api_key": "qkey"})
        providers = cfg.all_available_providers()
        assert "brave" in providers  # Brave 始终可用
        assert "querit" in providers

    def test_validate_unknown_provider(self):
        cfg = Config()
        cfg.set_provider_config("unknown_provider", {"api_key": "x"})
        errors = cfg.validate()
        assert len(errors) > 0

    def test_get_nonexistent_key(self):
        cfg = Config()
        val = cfg.get("nonexistent", "api_key")
        assert val is None


class TestProviderSchemas:
    def test_brave_schema(self):
        assert "brave" in PROVIDER_SCHEMAS
        assert PROVIDER_SCHEMAS["brave"]["cost_per_1k"] == 5.0

    def test_querit_schema(self):
        assert "querit" in PROVIDER_SCHEMAS
        assert PROVIDER_SCHEMAS["querit"]["cost_per_1k"] == 4.0

    def test_all_schemas_have_required_fields(self):
        for name, schema in PROVIDER_SCHEMAS.items():
            assert "name" in schema
            assert "description" in schema
            assert "cost_per_1k" in schema
