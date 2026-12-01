"""Provider 注册与发现"""

from __future__ import annotations

from typing import Dict, Optional, Type

from search_cli.config import Config
from search_cli.providers.base import BaseSearchProvider
from search_cli.providers.brave import BraveProvider
from search_cli.providers.demo import DemoProvider
from search_cli.providers.exa import ExaProvider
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


# 免费额度内的选路顺序（见 quota.py）。一家烧完自动换下一家，不到最后不碰 demo。
FREE_ROUTES_ZH = ["exa", "tavily", "brave", "search1api", "querit", "demo"]
FREE_ROUTES_FRESH = ["querit", "brave", "exa", "tavily", "demo"]
FREE_ROUTES_ANSWER = ["tavily", "exa", "brave", "querit", "demo"]
FREE_ROUTES_DEFAULT = ["brave", "exa", "tavily", "querit", "demo"]

_FRESH_KW = ["最新", "今天", "本周", "这周", "刚刚", "实时",
             "latest", "today", "this week", "breaking"]
_ANSWER_KW = ["compare", "vs", "对比", "versus", "difference"]


def _has_cjk(text: str) -> bool:
    return any("一" <= ch <= "鿿" for ch in text)


def route_candidates(query: str, language: str = "", region: str = "",
                     fresh: bool = False) -> list[str]:
    """返回该题应该在的降级顺序（选路和失败降级共用同一条）"""
    q = query.lower()
    zh = language.lower().startswith("zh") or region == "cn" or _has_cjk(query)
    answerish = len(query) > 50 or any(k in q for k in _ANSWER_KW)
    freshish = fresh or any(k in q for k in _FRESH_KW)

    if zh:
        return list(FREE_ROUTES_ZH)
    if freshish:
        return list(FREE_ROUTES_FRESH)
    if answerish:
        return list(FREE_ROUTES_ANSWER)
    return list(FREE_ROUTES_DEFAULT)


def recommend_provider(query: str, language: str = "", region: str = "",
                       config: Optional[Config] = None,
                       spent: Optional[Dict[str, int]] = None,
                       spent_usd: Optional[Dict[str, float]] = None,
                       fresh: bool = False) -> str:
    """按语言/意图/剩余额度选引擎。

    中文 → Exa（实测唯一能打的中文覆盖）；英文时效 → Querit（400ms 级）；
    长题/对比 → Tavily；其余 → Brave（5,000 次/月）。额度烧到 90% 自动下一家。
    """
    from search_cli.quota import has_quota

    if config is None:
        return "demo"

    configured = set(config.configured_providers)
    route = route_candidates(query, language, region, fresh)

    for name in route:
        if name == "demo":
            return "demo"
        if name in configured and has_quota(name, spent, spent_usd):
            return name
    return "demo"


# ---- 自动注册所有内置 Provider ----
for provider_cls in [
    BraveProvider,
    DemoProvider,
    ExaProvider,
    QueritProvider,
    TavilyProvider,
    SerperProvider,
    Search1APIProvider,
]:
    register_provider(provider_cls)
