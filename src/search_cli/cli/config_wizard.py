"""交互式配置向导 —— 不是让人手写 TOML，而是引导式配置"""

from __future__ import annotations

from typing import Dict, List, Optional

from rich.console import Console
from rich.panel import Panel
from rich.prompt import Confirm, Prompt
from rich.table import Table
from rich.text import Text

from search_cli.config import PROVIDER_SCHEMAS, Config

console = Console()


def run_config_wizard() -> Config:
    """交互式配置向导入口"""
    console.print(
        Panel.fit(
            "[bold blue]🔍 search-cli 配置向导[/bold blue]\n\n"
            "让我帮你快速配置搜索服务。你可以随时跳过，后期用 search config 再调整。",
            border_style="blue",
        )
    )

    cfg = Config.load()

    # 1. 选择默认搜索服务
    select_default_provider(cfg)

    # 2. 逐一配置 Provider
    configure_providers_step(cfg)

    # 3. 配置 CLI 偏好
    configure_cli_prefs(cfg)

    # 4. 保存并测试
    save_and_test(cfg)

    return cfg


def select_default_provider(cfg: Config):
    """选择默认搜索服务"""
    console.print("\n[bold]📌 选择默认搜索服务[/bold]")
    console.print("  你可以设置多个，但每次搜索默认使用这个：\n")

    options = [
        ("demo", "Wikipedia Demo", "✅ 零配置·无需 Key·立即可用", True),
        ("brave", "Brave Search", "✅ 零配置·每月免费~1000次·速度快", False),
        ("querit", "Querit AI", "💰 $4/千次·1000亿+网页·性价比最高", False),
    ]

    for i, (key, name, desc, default) in enumerate(options, 1):
        marker = "👉" if default else "  "
        console.print(f"  {marker} [{i}] {name}")
        console.print(f"      {desc}")

    choice = Prompt.ask(
        "\n选择 (1-3)",
        choices=["1", "2", "3"],
        default="1",
    )

    provider_map = {"1": "demo", "2": "brave", "3": "querit"}
    selected = provider_map[choice]
    cfg.set_default("provider", selected)
    console.print(f"  ✅ 默认搜索服务已设为: [bold]{PROVIDER_SCHEMAS[selected]['name']}[/bold]\n")


def configure_providers_step(cfg: Config):
    """逐一配置 Provider"""
    console.print("\n[bold]🔑 配置搜索服务 API Key[/bold]")
    console.print("  留空=跳过，后期可用 search config 补配\n")

    providers_to_ask = [
        ("brave", "Brave Search", "你有 Brave API Key 吗？（没配置则使用免费额度）"),
        ("querit", "Querit AI", "Querit AI 是新锐搜索API，$4/千次，性价比极高。有 Key 吗？"),
        ("tavily", "Tavily", "Tavily 是 AI Agent 常用搜索，被 Nebius 收购。有 Key 吗？"),
        ("serper", "Serper.dev", "Serper 超低价 ($0.30/千次批量)，适合大量查询。有 Key 吗？"),
        ("search1api", "Search1API", "Search1API 支持百度/微信/B站等中文源。有 Key 吗？"),
    ]

    for key, name, prompt_text in providers_to_ask:
        if key == "brave":
            # Brave 特殊处理：询问是否配 Key，不配也能用
            api_key = Prompt.ask(
                f"  [{name}] API Key（回车跳过使用免费额度）",
                default="",
            )
        else:
            if not Confirm.ask(f"\n  {prompt_text}", default=False):
                continue
            api_key = Prompt.ask(f"  [{name}] API Key")

        if api_key:
            cfg.set_provider_config(key, {"api_key": api_key})
            console.print(f"  ✅ {name} 配置完成\n")


def configure_cli_prefs(cfg: Config):
    """配置 CLI 偏好"""
    console.print("\n[bold]🎨 命令行偏好[/bold]")

    fmt = Prompt.ask(
        "  默认输出格式",
        choices=["auto", "table", "json", "markdown"],
        default="auto",
    )
    cfg.data.setdefault("cli", {})["format"] = fmt

    color = Confirm.ask("  启用彩色输出？", default=True)
    cfg.data.setdefault("cli", {})["color"] = color


def save_and_test(cfg: Config):
    """保存配置并测试连通性"""
    cfg.save()
    console.print(f"\n[green]✅ 配置已保存到: {cfg.get_config_path()}[/green]")

    if Confirm.ask("\n  是否测试已配置的 API 连通性？", default=True):
        test_connectivity(cfg)
    else:
        console.print("  随时可用 [bold]search config test[/bold] 测试连通性")


def test_connectivity(cfg: Config):
    """测试所有已配置的 Provider"""
    from search_cli.providers import get_provider

    console.print("\n[bold]🔌 测试 API 连通性...[/bold]\n")

    results = []
    providers_to_test = cfg.all_available_providers()

    for name in providers_to_test:
        try:
            provider = get_provider(name, cfg)
            status = provider.health_check()
            if status.available:
                results.append((name, True, f"{status.latency_ms:.0f}ms"))
            else:
                results.append((name, False, status.error or "未知错误"))
        except Exception as e:
            results.append((name, False, str(e)))

    table = Table(title="连通性测试结果")
    table.add_column("Provider", style="bold")
    table.add_column("状态")
    table.add_column("延迟/信息")

    for name, ok, info in results:
        status_str = "[green]✅ 可用[/green]" if ok else "[red]❌ 不可用[/red]"
        table.add_row(PROVIDER_SCHEMAS.get(name, {}).get("name", name), status_str, info)

    console.print(table)


def show_config():
    """显示当前配置"""
    cfg = Config.load()
    path = getattr(cfg, "_path", None) or cfg.get_config_path()

    console.print(f"\n[bold]📋 当前配置 ({path})[/bold]\n")

    # 默认设置
    defaults = cfg.data.get("defaults", {})
    defaults_table = Table(title="默认设置", show_header=False)
    defaults_table.add_column("项")
    defaults_table.add_column("值")
    for k, v in defaults.items():
        defaults_table.add_row(k, str(v))
    console.print(defaults_table)

    # Provider 配置
    providers = cfg.data.get("providers", {})
    if providers:
        provider_table = Table(title="已配置的 Provider")
        provider_table.add_column("Provider")
        provider_table.add_column("API Key")
        provider_table.add_column("其他")

        for name, pcfg in providers.items():
            api_key = pcfg.get("api_key", "")
            masked = api_key[:8] + "..." if len(api_key) > 10 else (api_key or "未设置")
            other = ", ".join(f"{k}={v}" for k, v in pcfg.items() if k != "api_key")
            provider_table.add_row(
                PROVIDER_SCHEMAS.get(name, {}).get("name", name),
                masked,
                other or "-",
            )
        console.print(provider_table)
    else:
        console.print("[yellow]⚠ 未配置任何 Provider，默认使用 Brave 免费额度[/yellow]")

    # CLI 设置
    cli_conf = cfg.data.get("cli", {})
    if cli_conf:
        cli_table = Table(title="CLI 设置", show_header=False)
        cli_table.add_column("项")
        cli_table.add_column("值")
        for k, v in cli_conf.items():
            cli_table.add_row(k, str(v))
        console.print(cli_table)

    # 可用命令提示
    console.print("\n[dim]💡 常用命令:[/dim]")
    console.print("  [bold]search config[/bold]      — 重新配置")
    console.print("  [bold]search config test[/bold] — 测试连通性")
    console.print('  [bold]search "关键词"[/bold]  — 开始搜索')
    console.print("  [bold]search mcp --install[/bold] — 注册到 Claude Code")


def configure_single_provider(provider: str) -> str:
    """配置单个 Provider 的 API Key（交互式）

    Args:
        provider: Provider 名称

    Returns:
        配置的 API Key
    """
    schema = PROVIDER_SCHEMAS.get(provider)
    if not schema:
        console.print(f"[red]❌ 未知 Provider: {provider}[/red]")
        return ""

    console.print(f"\n[bold]🔑 配置 {schema['name']}[/bold]")
    console.print(f"  {schema['description']}")
    console.print(f"  网址: {schema['url']}")
    console.print(f"  费用: ${schema['cost_per_1k']}/千次\n")

    cfg = Config.load()
    fields = schema.get("fields", [])

    if not fields:
        # 不需要配 Key
        return ""

    for field in fields:
        key = field["key"]
        label = field["label"]
        is_optional = field.get("optional", False)

        if is_optional:
            api_key = Prompt.ask(f"  {label}", default="")
        else:
            api_key = Prompt.ask(f"  {label}")

        if api_key:
            pcfg = cfg.get_provider_config(provider)
            pcfg[key] = api_key
            cfg.set_provider_config(provider, pcfg)

    cfg.save()

    # 更新默认 Provider
    if Confirm.ask(f"  是否将 {schema['name']} 设为默认搜索？", default=True):
        cfg.set_default("provider", provider)
        cfg.save()

    console.print(f"[green]✅ {schema['name']} 配置完成！[/green]")
    return cfg.get_api_key(provider) or ""
