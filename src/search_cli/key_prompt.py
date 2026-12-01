"""API Key 缺失提示 —— 统一的交互式引导

当用户使用需要 Key 的 Provider 时，弹出友好提示：
1. 显示可用方案（含免费额度）
2. 提供注册链接
3. 询问是否立即配置
"""

from __future__ import annotations

from typing import Optional

from rich.console import Console
from rich.panel import Panel
from rich.prompt import Confirm
from rich.table import Table

from search_cli.config import PROVIDER_SCHEMAS

console = Console()


PROVIDER_SETUP_GUIDE = {
    "exa": {
        "name": "Exa",
        "url": "https://dashboard.exa.ai/api-keys",
        "free": "每月 $10 信用（约 833 次）",
        "steps": [
            "1. 打开 https://dashboard.exa.ai/api-keys",
            "2. 邮箱注册（不需要信用卡）",
            "3. 复制 API Key",
            "4. 运行: search config --set api_key=你的key --provider exa",
        ],
        "note": "中文覆盖实测最好 · $7/1k 搜索 + 摘要",
    },
    "brave": {
        "name": "Brave Search",
        "url": "https://brave.com/search/api/",
        "free": "每月 $5 信用 (≈1000 次)",
        "steps": [
            "1. 打开 https://brave.com/search/api/",
            "2. 点击 'Get API Key' 注册账号",
            "3. 复制 API Key",
            "4. 运行: search config --set api_key=你的key --provider brave",
        ],
        "note": "只用免费额度不花钱，超出自动停",
    },
    "querit": {
        "name": "Querit AI",
        "url": "https://querit.ai",
        "free": "新用户 1000 次免费",
        "steps": [
            "1. 打开 https://querit.ai 注册",
            "2. 在控制台获取 API Key",
            "3. 运行: search config --set api_key=你的key --provider querit",
        ],
        "note": "$4/千次 · 1000亿+ 网页索引",
    },
    "tavily": {
        "name": "Tavily",
        "url": "https://tavily.com",
        "free": "每月 1000 次免费",
        "steps": [
            "1. 打开 https://tavily.com 注册",
            "2. 在 Dashboard 获取 API Key",
            "3. 运行: search config --set api_key=你的key --provider tavily",
        ],
        "note": "AI Agent 原生搜索，被 Nebius 收购",
    },
    "serper": {
        "name": "Serper.dev",
        "url": "https://serper.dev",
        "free": "2500 次免费（无需信用卡）🔥",
        "steps": [
            "1. 打开 https://serper.dev",
            "2. 用 Google/GitHub 一键登录（最快）",
            "3. 自动获得 API Key，直接复制",
            "4. 运行: search config --set api_key=你的key --provider serper",
        ],
        "note": "最推荐！注册最快，$1/千次，批量 $0.30",
    },
    "search1api": {
        "name": "Search1API",
        "url": "https://search1api.com",
        "free": "无免费额度",
        "steps": [
            "1. 打开 https://search1api.com 注册",
            "2. 充值后获取 API Key",
            "3. 运行: search config --set api_key=你的key --provider search1api",
        ],
        "note": "支持百度/微信/B站等中文源",
    },
}


def prompt_missing_key(provider: str, auto_configure: bool = True) -> str:
    """当 Provider 缺少 Key 时显示交互式引导

    Args:
        provider: Provider 名称
        auto_configure: 是否询问立即配置

    Returns:
        用户输入的 API Key（如果有），否则空字符串
    """
    guide = PROVIDER_SETUP_GUIDE.get(provider)
    if not guide:
        return ""

    console.print()
    console.print(
        Panel.fit(
            f"[bold yellow]🔑 {guide['name']} 需要 API Key[/bold yellow]\n\n"
            f"[dim]{guide['note']}[/dim]\n"
            f"[green]免费额度: {guide['free']}[/green]",
            border_style="yellow",
        )
    )

    if auto_configure:
        choice = Confirm.ask("  是否现在配置？", default=True)
        if choice:
            from search_cli.cli.config_wizard import configure_single_provider
            return configure_single_provider(provider)

        console.print("\n[dim]推荐使用一键配置:[/dim]")
        console.print(f"  [bold]search setup {provider}[/bold]")
        console.print("  → 自动打开浏览器 → 引导注册 → 粘贴 Key → 测试连通")

    return ""


def show_all_free_tiers():
    """显示所有 Provider 的免费额度对比"""
    table = Table(title="🎁 免费额度一览")
    table.add_column("Provider", style="bold")
    table.add_column("免费额度")
    table.add_column("注册难度")
    table.add_column("推荐指数")
    table.add_column("注册链接")

    from search_cli.quota import FREE_CREDIT_USD, FREE_TIER

    # 额度数字唯一事实源是 quota.py，这里只负责“怎么用”的说明
    roles = {
        "exa": ("中文主力 / 语义检索", "简单", "⭐⭐⭐⭐⭐", "dashboard.exa.ai"),
        "brave": ("英文泛搜 / Goggles 重排", "需代理", "⭐⭐⭐⭐", "brave.com/search/api"),
        "tavily": ("答案 + 整页抽取", "简单", "⭐⭐⭐⭐", "tavily.com"),
        "querit": ("英文时效（中文不支持）", "简单", "⭐⭐⭐", "querit.ai"),
        "serper": ("Google 结果转售", "最简单", "⭐⭐⭐", "serper.dev"),
        "search1api": ("中文源聚合", "简单", "⭐⭐", "search1api.com"),
    }

    table.add_row("Wikipedia Demo", "无限制 🆓", "无需注册", "⭐⭐⭐", "—")
    for prov, limit in FREE_TIER.items():
        role, difficulty, stars, url = roles.get(prov, ("—", "—", "⭐", prov))
        if prov in FREE_CREDIT_USD:
            free = f"${FREE_CREDIT_USD[prov]:.0f}/月（约 {limit} 次）"
        elif limit > 0:
            free = f"{limit} 次/月"
        else:
            free = "无"
        table.add_row(prov.capitalize(), free, difficulty, stars, url)

    console.print(table)
    console.print(
        "\n[dim]💡 每月免费合计约 7,800 次：中文走 Exa，英文时效走 Querit，"
        "长题/抽取走 Tavily，英文泛搜留 Brave。额度烧到 90% 自动换下一家。[/dim]"
    )
