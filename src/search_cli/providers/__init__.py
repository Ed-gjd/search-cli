"""Provider 注册与发现"""

from __future__ import annotations

from typing import Dict, Optional, Type

from search_cli.config import Config
from search_cli.providers.base import BaseSearchProvider
from search_cli.providers.brave import BraveProvider
from search_cli.providers.demo import DemoProvider
from search_cli.providers.querit import QueritProvider
from search_cli.providers.tavily import TavilyProvider
from search_cli.providers.serper import SerperProvider
from search_cli.providers.search1api import Search1APIProvider

# Provider 注册表
_registry: Dict[str, Type[BaseSearchProvider]] = {}


def register_provider(cls: Type[BaseSearchProvider]):
    """注册 Provider"""
    _registry[cls.name] = cls


def get_provider(name: str, config: Optional[Config] = None) -> BaseSearchProvider:
    """获取指定名称的 Provider 实例，自动注入配置"""
    cls = _registry.get(name)
    if not cls:
        raise ValueError(f"未知的 Provider: {name}，可用: {list(_registry.keys())}")

    api_key = None
    kwargs = {}

    if config:
        api_key = config.get_api_key(name)
        provider_cfg = config.get_provider_config(name)
        if "base_url" in provider_cfg:
            kwargs["base_url"] = provider_cfg["base_url"]

    return cls(api_key=api_key, **kwargs)


def list_providers() -> Dict[str, Type[BaseSearchProvider]]:
    """列出所有已注册的 Provider"""
    return dict(_registry)


def get_provider_names() -> list[str]:
    """返回所有已注册的 Provider 名称列表"""
    return list(_registry.keys())


def get_provider_info(name: str) -> Optional[dict]:
    """获取 Provider 的展示信息"""
    cls = _registry.get(name)
    if not cls:
        return None
    return {
        "name": cls.name,
        "display_name": cls.display_name,
        "cost_per_1k": cls.cost_per_1k,
    }


def recommend_provider(query: str, language: str = "", region: str = "",
                       config: Optional[Config] = None) -> str:
    """根据 query、语言和配置情况智能推荐最佳 Provider"""
    # 没有配置任何 Key → 推荐 demo（零配置）
    if config is None:
        return "demo"

    configured = config.configured_providers
    has_real_provider = any(p != "demo" for p in configured) or bool(config.get_api_key("brave"))

    if not has_real_provider:
        return "demo"  # 没配 Key → 用 demo

    lang = language.lower()
    if lang.startswith("zh") or region == "cn":
        return "search1api" if "search1api" in configured else "demo"
    if len(query) > 50 or any(kw in query.lower() for kw in
                              ["compare", "vs", "对比", "versus", "difference"]):
        return "tavily" if "tavily" in configured else "demo"
    return "brave" if "brave" in configured else "demo"


# ---- 自动注册所有内置 Provider ----
for provider_cls in [
    BraveProvider,
    DemoProvider,
    QueritProvider,
    TavilyProvider,
    SerperProvider,
    Search1APIProvider,
]:
    register_provider(provider_cls)
