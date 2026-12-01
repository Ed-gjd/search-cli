"""配置管理 —— 跨平台配置加载/保存"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from platformdirs import user_config_dir

from search_cli.errors import ConfigError

CONFIG_DIR = Path(user_config_dir("search-cli", ensure_exists=True))
CONFIG_FILE = CONFIG_DIR / "config.toml"

# 兼容旧的 ~/.search-config.toml
LEGACY_CONFIG = Path.home() / ".search-config.toml"

# Provider 默认配置模板
PROVIDER_SCHEMAS: Dict[str, Dict[str, Any]] = {
    "demo": {
        "name": "Wikipedia Demo",
        "description": "零配置，无需 API Key，使用 Wikipedia 免费搜索（用于演示）",
        "url": "https://www.wikipedia.org",
        "default_api_key": "",
        "cost_per_1k": 0.0,
        "fields": [],
    },
    "brave": {
        "name": "Brave Search",
        "description": "独立搜索引擎，每月$5免费信用(~1000次)，零配置可用",
        "url": "https://brave.com/search/api/",
        "default_api_key": "",  # Brave 不需要默认 key，用免费信用
        "cost_per_1k": 5.0,
        "fields": [
            {"key": "api_key", "label": "API Key（可选，留空使用免费额度）", "optional": True},
        ],
    },
    "exa": {
        "name": "Exa",
        "description": "自有索引 + 神经检索，每月 $10 免费信用，中文覆盖实测最好",
        "url": "https://dashboard.exa.ai/api-keys",
        "default_api_key": "",
        "cost_per_1k": 12.0,
        "fields": [
            {"key": "api_key", "label": "API Key", "optional": True},
        ],
    },
    "querit": {
        "name": "Querit AI",
        "description": "AI 原生搜索，1000亿+网页，$4/千次请求，性价比最高",
        "url": "https://querit.ai",
        "default_api_key": "",
        "cost_per_1k": 4.0,
        "fields": [
            {"key": "api_key", "label": "API Key", "optional": True},
            {"key": "base_url", "label": "API 地址（默认 https://api.querit.ai/v1）", "optional": True,
             "default": "https://api.querit.ai/v1"},
        ],
    },
    "tavily": {
        "name": "Tavily",
        "description": "AI Agent 优化的搜索 API，原生 LangChain 集成",
        "url": "https://tavily.com",
        "default_api_key": "",
        "cost_per_1k": 8.0,
        "fields": [
            {"key": "api_key", "label": "API Key", "optional": True},
        ],
    },
    "serper": {
        "name": "Serper.dev",
        "description": "超低价 Google 搜索，批量仅 $0.30/千次",
        "url": "https://serper.dev",
        "default_api_key": "",
        "cost_per_1k": 1.0,
        "fields": [
            {"key": "api_key", "label": "API Key", "optional": True},
        ],
    },
    "search1api": {
        "name": "Search1API",
        "description": "多引擎聚合，支持百度/微信/B站等中文源",
        "url": "https://search1api.com",
        "default_api_key": "",
        "cost_per_1k": 1.2,
        "fields": [
            {"key": "api_key", "label": "API Key", "optional": True},
        ],
    },
}

DEFAULT_CONFIG: Dict[str, Any] = {
    "defaults": {
        "provider": "demo",  # 零配置可用（Wikipedia API，无需 Key）
        "fallback_providers": ["brave", "querit", "demo"],
        "cache_ttl": 300,
        "max_results": 10,
        "language": "",
        "region": "",
    },
    "cli": {
        "format": "auto",
        "color": True,
    },
    "mcp": {
        "enabled": True,
    },
    "providers": {},
}


def get_config_path() -> Path:
    """获取配置文件路径（当前目录 > XDG > 旧路径）"""
    # 1. 当前目录
    local_cfg = Path.cwd() / ".search-config.toml"
    if local_cfg.exists():
        return local_cfg
    # 2. 旧路径 ~/.search-config.toml
    if LEGACY_CONFIG.exists():
        return LEGACY_CONFIG
    # 3. XDG 默认路径
    return CONFIG_FILE


class Config:
    """配置管理器"""

    def __init__(self, data: Optional[Dict[str, Any]] = None):
        self.data = data or DEFAULT_CONFIG.copy()

    # ---- 读取 ----

    @classmethod
    def load(cls) -> "Config":
        """从文件加载配置"""
        path = get_config_path()
        if not path.exists():
            return cls()

        try:
            import tomllib  # Python 3.11+
            with open(path, "rb") as f:
                data = tomllib.load(f)
        except ImportError:
            try:
                import tomli as tomllib
                with open(path, "rb") as f:
                    data = tomllib.load(f)
            except ImportError:
                raise ConfigError("需要 tomli 库来读取 TOML 配置: pip install tomli")
        except Exception as e:
            raise ConfigError(f"读取配置文件失败 {path}: {e}")

        cfg = cls(data)

        # 如果用了旧路径，迁移到新路径
        if path == LEGACY_CONFIG and path.exists():
            cfg.save()
            LEGACY_CONFIG.unlink(missing_ok=True)

        return cfg

    def save(self):
        """保存配置到文件（优先存当前目录）"""
        # 如果有旧配置在某个位置，更新它；否则存当前目录
        existing = get_config_path()
        if existing.exists() and existing != CONFIG_FILE:
            path = existing  # 更新现有配置
        else:
            # 存当前目录
            path = Path.cwd() / ".search-config.toml"
        path.parent.mkdir(parents=True, exist_ok=True)

        try:
            toml_content = self._to_toml()
            path.write_text(toml_content, encoding="utf-8")
        except Exception as e:
            raise ConfigError(f"保存配置失败: {e}")

    def get_config_path(self) -> Path:
        """获取当前配置文件的路径"""
        return get_config_path()

    def _to_toml(self) -> str:
        """将配置序列化为 TOML 字符串"""
        lines = []
        for section, values in self.data.items():
            if isinstance(values, dict):
                lines.append(f"\n[{section}]")
                for k, v in values.items():
                    if isinstance(v, dict):
                        lines.append(f"\n[{section}.{k}]")
                        for sk, sv in v.items():
                            lines.append(self._toml_line(sk, sv))
                    else:
                        lines.append(self._toml_line(k, v))
            else:
                lines.append(self._toml_line(section, values))
        return "\n".join(lines)

    @staticmethod
    def _toml_line(key: str, value: Any) -> str:
        """序列化单个 TOML 键值对"""
        if isinstance(value, str):
            return f'{key} = "{value}"'
        elif isinstance(value, bool):
            return f"{key} = {'true' if value else 'false'}"
        elif value is None:
            return f"#{key} = null"
        else:
            return f"{key} = {value}"

    # ---- 获取配置项 ----

    @property
    def default_provider(self) -> str:
        return self.data.get("defaults", {}).get("provider", "brave")

    @property
    def fallback_providers(self) -> List[str]:
        return self.data.get("defaults", {}).get("fallback_providers", [])

    @property
    def cache_ttl(self) -> int:
        return self.data.get("defaults", {}).get("cache_ttl", 300)

    @property
    def max_results(self) -> int:
        return self.data.get("defaults", {}).get("max_results", 10)

    @property
    def language(self) -> str:
        return self.data.get("defaults", {}).get("language", "")

    @property
    def region(self) -> str:
        return self.data.get("defaults", {}).get("region", "")

    @property
    def cli_format(self) -> str:
        return self.data.get("cli", {}).get("format", "auto")

    def get_provider_config(self, name: str) -> dict:
        """获取特定 Provider 的配置"""
        return self.data.get("providers", {}).get(name, {})

    def set_provider_config(self, name: str, config: dict):
        """设置特定 Provider 的配置"""
        if "providers" not in self.data:
            self.data["providers"] = {}
        self.data["providers"][name] = config

    def set_default(self, key: str, value: Any):
        """设置默认配置项"""
        if "defaults" not in self.data:
            self.data["defaults"] = {}
        self.data["defaults"][key] = value

    def get_api_key(self, provider: str) -> Optional[str]:
        """获取 Provider 的 API Key，支持环境变量引用"""
        provider_cfg = self.get_provider_config(provider)
        api_key = provider_cfg.get("api_key", "")

        # 支持 { env: "VAR_NAME" } 语法从环境变量读取
        if isinstance(api_key, dict) and "env" in api_key:
            return os.environ.get(api_key["env"])

        return api_key or None

    def get(self, provider: str, key: str, default=None):
        """获取 Provider 配置项"""
        provider_cfg = self.get_provider_config(provider)
        return provider_cfg.get(key, default)

    @property
    def configured_providers(self) -> List[str]:
        """返回所有已配置的 provider 名称"""
        return list(self.data.get("providers", {}).keys())

    def is_provider_configured(self, name: str) -> bool:
        """检查 provider 是否有有效配置"""
        cfg = self.get_provider_config(name)
        if not cfg:
            return False
        api_key = cfg.get("api_key", "")
        if isinstance(api_key, dict):
            return bool(os.environ.get(api_key.get("env", "")))
        return bool(api_key)

    def all_available_providers(self) -> List[str]:
        """返回所有可用的 provider（含零配置的 demo 和 brave）"""
        available = ["demo", "brave"]  # demo 和 brave 始终可用
        for name in self.configured_providers:
            if name not in ("demo", "brave"):
                available.append(name)
        return available

    # ---- 验证 ----

    def validate(self) -> List[str]:
        """验证配置，返回错误列表"""
        errors = []
        for name in self.configured_providers:
            if name not in PROVIDER_SCHEMAS:
                errors.append(f"未知的 provider: {name}")
        return errors
