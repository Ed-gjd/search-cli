"""一键配置向导 —— 告诉你配什么、去哪配、自动打开浏览器

用法:
  search setup            → 交互式选择要配置的 Provider
  search setup serper     → 直接配置 Serper.dev
"""

from __future__ import annotations

import subprocess
import sys
import webbrowser
from typing import Dict, List, Optional, Tuple

from rich.console import Console
from rich.panel import Panel
from rich.prompt import Confirm, Prompt
from rich.table import Table
from rich.text import Text

from search_cli.config import PROVIDER_SCHEMAS, Config

console = Console()

# 每个 Provider 的配置指南 —— 要配什么、去哪配、步骤
SETUP_GUIDES: Dict[str, Dict] = {
    "serper": {
        "name": "Serper.dev",
        "url": "https://serper.dev",
        "items": [
            ("API Key", "注册后从 Dashboard 复制"),
        ],
        "steps": [
            "1. 浏览器打开 https://serper.dev",
            "2. 点击右上角 [bold]Sign in with Google[/bold]",
            "3. 登录成功后自动跳转到 Dashboard",
            "4. [green]API Key 就在页面顶部，直接复制[/green]",
            "5. 回到终端粘贴即可",
        ],
        "after": "配好后默认使用 Serper，2500 次免费查询",
        "free": "2500 次免费",
    },
    "brave": {
        "name": "Brave Search",
        "url": "https://brave.com/search/api/",
        "items": [
            ("API Key", "注册后从控制台获取"),
        ],
        "steps": [
            "1. 浏览器打开 https://brave.com/search/api/",
            "2. 点击 [bold]Get started free[/bold]",
            "3. 注册账号（邮箱或 Google）",
            "4. 登录后在 Dashboard 找到 API Key",
            "5. 复制并粘贴到终端",
        ],
        "after": "每月 $5 免费信用（约 1000 次查询）",
        "free": "≈1000 次/月",
    },
    "querit": {
        "name": "Querit AI",
        "url": "https://querit.ai",
        "items": [
            ("API Key", "注册后从控制台获取"),
            ("API 地址", "可选，默认 https://api.querit.ai/v1"),
        ],
        "steps": [
            "1. 浏览器打开 https://querit.ai",
            "2. 注册账号",
            "3. 在控制台找到 API Key",
            "4. 复制并粘贴到终端",
        ],
        "after": "$4/千次，1000亿+ 网页索引，新用户 1000 次免费",
        "free": "1000 次免费",
    },
    "tavily": {
        "name": "Tavily",
        "url": "https://tavily.com",
        "items": [
            ("API Key", "注册后从 Dashboard 获取"),
        ],
        "steps": [
            "1. 浏览器打开 https://tavily.com",
            "2. 注册账号",
            "3. 在 Dashboard 找到 API Key",
            "4. 复制并粘贴到终端",
        ],
        "after": "AI Agent 原生搜索，支持 Extract/Crawl，每月 1000 次免费",
        "free": "1000 次/月",
    },
    "search1api": {
        "name": "Search1API",
        "url": "https://search1api.com",
        "items": [
            ("API Key", "注册并充值后获取"),
        ],
        "steps": [
            "1. 浏览器打开 https://search1api.com",
            "2. 注册账号",
            "3. 充值后获取 API Key",
            "4. 复制并粘贴到终端",
        ],
        "after": "支持百度/微信/B站等 20+ 中文源",
        "free": "无免费额度",
    },
}


def run_setup_wizard(target_provider: Optional[str] = None):
    """一键配置向导入口"""
    if target_provider:
        if target_provider not in SETUP_GUIDES:
            console.print(f"[red]❌ 未知 Provider: {target_provider}[/red]")
            console.print(f"  可用: {', '.join(SETUP_GUIDES.keys())}")
            return
        _setup_single(target_provider)
        return

    # 选择要配置的 Provider
    provider = _select_provider()
    if not provider:
        return
    _setup_single(provider)


def _select_provider() -> Optional[str]:
    """选择要配置的 Provider"""
    console.print()
    console.print(Panel.fit(
        "[bold blue]🔑 search-cli 一键配置[/bold blue]\n\n"
        "选择要配置的搜索服务。配好后就能搜索真实网络了。\n"
        "[dim]💡 推荐先配 Serper.dev（2500 次免费，Google 登录即得）[/dim]",
        border_style="blue",
    ))

    options = [
        ("serper", "Serper.dev", "2500 次免费 🔥", "Google 登录即得，最快"),
        ("brave", "Brave Search", "≈1000次/月", "独立搜索引擎"),
        ("querit", "Querit AI", "1000 次免费", "$4/千次 · 1000亿+ 网页"),
        ("tavily", "Tavily", "1000次/月", "AI Agent 原生"),
        ("search1api", "Search1API", "无免费", "支持中文源"),
    ]

    table = Table(show_header=False, box=None)
    table.add_column("#", style="dim")
    table.add_column("服务", style="bold")
    table.add_column("免费额度", style="green")
    table.add_column("说明", style="dim")

    for i, (key, name, free, desc) in enumerate(options, 1):
        table.add_row(str(i), name, free, desc)

    console.print(table)

    choice = Prompt.ask(
        "\n选择要配置的服务 (1-5, 或回车跳过)",
        default="",
    )
    if not choice:
        return None

    try:
        idx = int(choice) - 1
        if 0 <= idx < len(options):
            return options[idx][0]
    except ValueError:
        pass

    return None


def _setup_single(provider: str):
    """配置单个 Provider 的完整流程"""
    guide = SETUP_GUIDES.get(provider)
    schema = PROVIDER_SCHEMAS.get(provider)

    if not guide or not schema:
        console.print(f"[red]❌ 未知 Provider: {provider}[/red]")
        return

    console.print()
    console.print(Panel.fit(
        f"[bold yellow]🔑 配置 {guide['name']}[/bold yellow]\n\n"
        f"[green]免费额度: {guide['free']}[/green]\n"
        f"[dim]{guide['after']}[/dim]",
        border_style="yellow",
    ))

    # 显示需要配置的项目
    console.print("\n[bold]你需要提供:[/bold]")
    for item_name, item_desc in guide["items"]:
        console.print(f"  • [cyan]{item_name}[/cyan] — {item_desc}")

    # 显示步骤
    console.print("\n[bold]配置步骤:[/bold]")
    for step in guide["steps"]:
        console.print(f"  {step}")

    # 自动打开浏览器
    console.print()
    if Confirm.ask("  打开浏览器前往注册页面？", default=True):
        _open_browser(guide["url"])

    # 收集配置项
    console.print()
    cfg = Config.load()
    provider_cfg = cfg.get_provider_config(provider)

    for item_name, item_desc in guide["items"]:
        key = item_name.lower().replace(" ", "_").replace("(", "").replace(")", "")

        if item_name == "API 地址":
            val = Prompt.ask(f"  {item_name}（可选，直接回车用默认）",
                             default=provider_cfg.get(key, schema.get("fields", [{}])[1].get("default", "")) if len(schema.get("fields", [])) > 1 else "")
        else:
            val = Prompt.ask(f"  [bold]粘贴你的 {item_name}[/bold]")

        if val:
            provider_cfg[key] = val

    cfg.set_provider_config(provider, provider_cfg)

    # 设为默认
    if Confirm.ask(f"  将 {guide['name']} 设为默认搜索？", default=True):
        cfg.set_default("provider", provider)
        console.print(f"  [green]✅ {guide['name']} 已设为默认搜索[/green]")

    cfg.save()

    # 测试连通性
    console.print("\n[bold]🔌 测试连通性...[/bold]")
    _test_provider(provider, cfg)

    console.print(f"\n[green]✅ {guide['name']} 配置完成！[/green]")
    console.print(f"  现在可以搜索了: [bold]search \"关键词\"[/bold]")
    console.print(f"  测试连接: [bold]search config --test[/bold]")


def _open_browser(url: str):
    """打开浏览器"""
    try:
        if sys.platform == "win32":
            import os
            os.startfile(url)
        elif sys.platform == "darwin":
            subprocess.run(["open", url], check=False)
        else:
            # Linux: 尝试多个浏览器
            for browser in ["xdg-open", "google-chrome", "firefox", "chromium"]:
                try:
                    subprocess.run([browser, url], check=False,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    return
                except FileNotFoundError:
                    continue
            # fallback: webbrowser
            webbrowser.open(url)
        console.print(f"  [dim]🌐 浏览器已打开: {url}[/dim]")
    except Exception:
        console.print(f"  [yellow]无法自动打开浏览器，请手动访问:[/yellow]")
        console.print(f"  [cyan]{url}[/cyan]")


def _test_provider(provider: str, cfg: Config):
    """测试 Provider 连通性"""
    import asyncio

    from search_cli.providers import get_provider

    try:
        p = get_provider(provider, cfg)
        status = asyncio.run(p.search(SearchRequest(query="test", count=1)))
        console.print(f"  [green]✅ 连通成功！{status.elapsed_ms}ms[/green]")
    except Exception as e:
        console.print(f"  [red]❌ 连接失败: {e}[/red]")
        console.print(f"  [yellow]请检查 API Key 是否正确，或重新运行: search setup {provider}[/yellow]")


# 需要在模块顶部导入
from search_cli.models import SearchRequest
