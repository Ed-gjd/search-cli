"""CLI 入口 —— 统一搜索工具

用法:
  search "关键词"              ← 直接搜索（默认行为）
  search history              ← 查看历史
  search cost                 ← 查看费用
  search config               ← 管理配置
  search providers            ← 查看 Provider
  search mcp                  ← 启动 MCP Server
"""

from __future__ import annotations

import asyncio
import shutil
import sys
import time
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table as RichTable
from rich.text import Text

from search_cli import __version__
from search_cli.cache import get_cache
from search_cli.cli.config_wizard import run_config_wizard, show_config, test_connectivity
from search_cli.config import Config, PROVIDER_SCHEMAS
from search_cli.cost_tracker import GLOBAL_COST_TRACKER, estimate_cost
from search_cli.errors import ProviderMissingKey, SearchError
from search_cli.history import GLOBAL_HISTORY
from search_cli.hybrid import hybrid_search
from search_cli.key_prompt import prompt_missing_key, show_all_free_tiers
from search_cli.models import SearchRequest, SearchResponse
from search_cli.providers import (
    get_provider,
    get_provider_info,
    get_provider_names,
    list_providers,
    recommend_provider,
    route_candidates,
)

console = Console()


def _usage_snapshot() -> tuple[dict, dict]:
    """本月各 provider 已用次数 / 已花美元，喂给选路做额度判断。"""
    spent: dict = {}
    spent_usd: dict = {}
    try:
        for item in GLOBAL_COST_TRACKER.summary():
            spent[item.provider] = item.query_count
            spent_usd[item.provider] = item.estimated_cost
    except Exception:
        pass
    return spent, spent_usd


# ============================================================
#  主应用 —— 搜索作为默认行为
# ============================================================

app = typer.Typer(
    name="search",
    help="search-cli 统一搜索入口\n\n🔍 统一搜索入口 —— 终端里、Agent 里，一句话获取全球信息",
    no_args_is_help=True,
    add_completion=False,
    rich_markup_mode="rich",
)


@app.callback(invoke_without_command=True)
def main_callback(
    ctx: typer.Context,
    version: bool = typer.Option(False, "--version", "-V", help="显示版本信息"),
):
    """search-cli — 统一搜索入口"""
    if version:
        console.print(f"search-cli v{__version__}")
        raise typer.Exit()
    # 如果有子命令，让子命令处理
    if ctx.invoked_subcommand is not None:
        return


# ---- 将 search 函数注册为默认命令（同时也是子命令） ----
# Typer 中通过设置 hidden=True 让 `search search` 不显示在 help 中
# 但用户可以通过 `search "query"` 直接搜索（通过 _search_default）

@app.command(name="search", hidden=False, help='搜索网页（默认命令：search "关键词"）')
def search_command(
    query: str = typer.Argument(..., help="搜索关键词"),
    provider: str = typer.Option("", "--provider", "-p",
                                 help="搜索服务 (demo/brave/querit/tavily/serper/search1api)"),
    hybrid: bool = typer.Option(False, "--hybrid", "-H", help="混合搜索（多引擎并行去重）"),
    count: int = typer.Option(10, "--count", "-n", help="返回结果数量", min=1, max=50),
    language: Optional[str] = typer.Option(None, "--language", "-l", help="语言过滤 (zh-CN/en/ja)"),
    region: Optional[str] = typer.Option(None, "--region", "-r", help="地区过滤 (cn/us/jp)"),
    time_range: Optional[str] = typer.Option(None, "--time", "-t", help="时间范围 (d1/w1/m1/y1)"),
    sites_exclude: Optional[str] = typer.Option(None, "--exclude", help="排除站点 (逗号分隔)"),
    raw_content: bool = typer.Option(False, "--raw", help="获取完整页面文本"),
    json_output: bool = typer.Option(False, "--json", "-j", help="JSON 格式输出"),
    markdown: bool = typer.Option(False, "--markdown", "-m", help="Markdown 格式输出"),
    no_cache: bool = typer.Option(False, "--no-cache", help="跳过缓存"),
    interactive: bool = typer.Option(False, "--interactive", "-i", help="交互式结果浏览"),
    auto_provider: bool = typer.Option(False, "--auto", "-a", help="智能推荐 Provider"),
):
    """搜索网页，返回结构化结果"""
    _execute_search(query, provider, hybrid, count, language, region, time_range,
                    sites_exclude, raw_content, json_output, markdown, no_cache,
                    interactive, auto_provider)


# 默认搜索入口 —— 拦截无子命令时的调用
# 通过 main() 函数实现：检查第一个参数，如果不是子命令则当做 query
def _default_search(query: str, **kwargs):
    """直接搜索（绕过子命令系统）"""
    _execute_search(query, **kwargs)


def _execute_search(
    query: str,
    provider: str = "",
    hybrid: bool = False,
    count: int = 10,
    language: Optional[str] = None,
    region: Optional[str] = None,
    time_range: Optional[str] = None,
    sites_exclude: Optional[str] = None,
    raw_content: bool = False,
    json_output: bool = False,
    markdown: bool = False,
    no_cache: bool = False,
    interactive: bool = False,
    auto_provider: bool = False,
):
    """搜索核心逻辑"""
    try:
        cfg = Config.load()

        # 智能推荐 Provider
        if auto_provider:
            spent, spent_usd = _usage_snapshot()
            provider = recommend_provider(
                query, language or "", region or "", cfg,
                spent=spent, spent_usd=spent_usd, fresh=bool(time_range),
            )
            console.print(f"[dim]🤖 推荐使用: {PROVIDER_SCHEMAS.get(provider, {}).get('name', provider)}[/dim]")

        # 混合搜索
        if hybrid:
            _run_hybrid_search(query, cfg, count, language, region, time_range,
                               sites_exclude, raw_content, json_output, markdown, no_cache)
            return

        provider_name = provider or cfg.default_provider or "demo"
        exclude_list = [s.strip() for s in sites_exclude.split(",")] if sites_exclude else None

        req = SearchRequest(
            query=query,
            count=count,
            language=language or cfg.language or None,
            region=region or cfg.region or None,
            time_range=time_range,
            sites_exclude=exclude_list,
            raw_content=raw_content,
        )

        # 缓存
        if not no_cache:
            cache = get_cache(cfg.cache_ttl)
            cached = cache.get(provider_name, query, count, time_range)
            if cached is not None:
                _output_results(cached, json_output, markdown, cached=True)
                return

        # 搜索
        start = time.monotonic()
        response = asyncio.run(_run_search(provider_name, req, cfg))
        elapsed = (time.monotonic() - start) * 1000
        response.elapsed_ms = int(elapsed)

        # 记录（免费调用也记，否则算不出哪家额度快烧完）
        cost = estimate_cost(provider_name, 1)
        GLOBAL_HISTORY.record(query, provider_name, response, int(elapsed), cost)
        GLOBAL_COST_TRACKER.record(provider_name, 1, cost)

        # 写缓存
        if not no_cache:
            cache.set(provider_name, query, response, count, time_range)

        _output_results(response, json_output, markdown)

        # 交互模式
        if not json_output and not markdown and interactive and response.results:
            _interactive_mode(response)

    except ProviderMissingKey as e:
        console.print(f"[yellow]🔑 {e}[/yellow]")
        # 显示交互式 Key 配置引导
        prompted_key = prompt_missing_key(provider_name or cfg.default_provider)
        if prompted_key:
            # 用户配了 Key，重试
            console.print("[green]重试搜索...[/green]")
            return _execute_search(
                query=query, provider=provider_name, hybrid=hybrid,
                count=count, language=language, region=region,
                time_range=time_range, sites_exclude=sites_exclude,
                raw_content=raw_content, json_output=json_output,
                markdown=markdown, no_cache=no_cache,
                interactive=interactive, auto_provider=False,
            )
        # 显示免费额度对比
        console.print("\n[dim]查看所有 Provider 免费额度: search keys[/dim]")
        raise typer.Exit(code=1)
    except SearchError as e:
        console.print(f"[red]❌ {e}[/red]")
        raise typer.Exit(code=1)
    except Exception as e:
        console.print(f"[red]❌ 搜索失败: {e}[/red]")
        if "--debug" in sys.argv:
            import traceback
            traceback.print_exc()
        raise typer.Exit(code=1)


def _run_hybrid_search(query, cfg, count, language, region, time_range,
                       sites_exclude, raw_content, json_output, markdown, no_cache):
    exclude_list = [s.strip() for s in sites_exclude.split(",")] if sites_exclude else None
    req = SearchRequest(
        query=query, count=count,
        language=language or cfg.language or None,
        region=region or cfg.region or None,
        time_range=time_range,
        sites_exclude=exclude_list,
    )

    console.print(f"[dim]🔀 混合搜索模式: 并行查询多个引擎...[/dim]")

    async def _do():
        return await hybrid_search(
            req, cfg,
            progress_callback=lambda msg: console.print(f"  {msg}"),
        )

    start = time.monotonic()
    try:
        response = asyncio.run(_do())
    except RuntimeError as e:
        console.print(f"[red]❌ {e}[/red]")
        raise typer.Exit(code=1)

    elapsed = (time.monotonic() - start) * 1000
    response.elapsed_ms = int(elapsed)

    cost = estimate_cost("hybrid", 1)
    GLOBAL_HISTORY.record(query, response.provider, response, int(elapsed), cost)

    _output_results(response, json_output, markdown)
    console.print(f"[dim]🔀 混合搜索完成: {response.provider}[/dim]")


async def _run_search(provider_name: str, req: SearchRequest, cfg: Config) -> SearchResponse:
    provider = get_provider(provider_name, cfg)
    try:
        return await provider.search(req)
    except Exception as e:
        # 降级沿同一条路线走：中文题绝不退到 Querit（它没有中文索引）
        fallbacks = route_candidates(req.query, req.language or "", req.region or "")
        if provider_name not in fallbacks:
            fallbacks = list(cfg.fallback_providers) + fallbacks
        if fallbacks:
            for fb_name in fallbacks:
                if fb_name == provider_name:
                    continue
                try:
                    fb_provider = get_provider(fb_name, cfg)
                    console.print(f"[yellow]⚠ {provider_name} 不可用，降级到 {fb_name}...[/yellow]")
                    return await fb_provider.search(req)
                except Exception:
                    continue
        raise


def _output_results(response: SearchResponse, json_output: bool, markdown: bool, cached: bool = False):
    if response.empty:
        console.print("[yellow]😕 没有找到结果[/yellow]")
        return

    if json_output:
        console.print(response.to_json())
        return

    if markdown:
        console.print(response.to_markdown())
        return

    cache_tag = " [dim](缓存)[/dim]" if cached else ""
    table = RichTable(
        title=f"🔍 {response.provider} 搜索结果 [{response.elapsed_ms}ms]{cache_tag}",
        show_header=False,
        box=None,
        padding=(0, 1),
        border_style="dim",
    )

    for i, r in enumerate(response.results, 1):
        title_text = Text(str(r.title), style="bold cyan", no_wrap=False)
        url_text = Text(f"  📎 {r.url}", style="dim blue", no_wrap=False)
        snippet_text = Text(f"  {r.snippet[:200]}", style="white", no_wrap=False)
        meta_parts = []
        if r.published:
            meta_parts.append(f"📅 {r.published}")
        if r.score:
            meta_parts.append(f"⭐ {r.score:.2f}")
        meta_text = Text(f"  {' | '.join(meta_parts)}", style="dim green") if meta_parts else Text("")

        table.add_row(Text.assemble(
            Text(f"{i}. ", style="dim"), title_text, "\n", url_text, "\n", snippet_text,
            "\n" if meta_parts else "", meta_text,
        ))
        if i < len(response.results):
            table.add_row(Text("─" * 60, style="dim"))

    console.print(table)
    console.print(
        Text.assemble(
            Text(f"\n⚡ {response.elapsed_ms}ms · ", style="dim"),
            Text(f"{len(response.results)} 条结果 · ", style="dim"),
            Text(f"来源: {response.provider}", style="dim"),
            Text(" · -i 交互浏览 · --json 看更多", style="dim italic"),
        )
    )


# ============================================================
#  history 命令
# ============================================================

@app.command(help="查看搜索历史", rich_help_panel="搜索")
def history(
    repeat: Optional[int] = typer.Option(None, "--repeat", "-r", help="重复执行第 N 条搜索"),
    search_kw: Optional[str] = typer.Option(None, "--search", "-s", help="搜索历史记录"),
    clear: bool = typer.Option(False, "--clear", help="清除所有历史"),
    limit: int = typer.Option(20, "--limit", "-n", help="显示条数"),
):
    """查看和管理搜索历史"""
    from search_cli.history import GLOBAL_HISTORY as hist

    if clear:
        hist.clear()
        console.print("[green]✅ 历史已清除[/green]")
        return

    if repeat is not None:
        entry = hist.get(repeat)
        if not entry:
            console.print(f"[red]❌ 找不到 ID={repeat} 的历史记录[/red]")
            raise typer.Exit(code=1)
        console.print(f"[dim]🔁 重复搜索: {entry.query}[/dim]")
        cfg = Config.load()
        req = SearchRequest(query=entry.query, count=10)
        response = asyncio.run(_run_search(entry.provider or cfg.default_provider, req, cfg))
        _output_results(response, False, False)
        return

    entries = hist.search(search_kw) if search_kw else hist.recent(limit)
    if not entries:
        console.print("[yellow]📭 暂无搜索历史[/yellow]")
        console.print("  搜索后自动记录，用 [bold]search history[/bold] 查看")
        return

    table = RichTable(title=f"📋 最近 {len(entries)} 条搜索记录")
    table.add_column("ID", style="dim")
    table.add_column("时间", style="green")
    table.add_column("关键词", style="cyan")
    table.add_column("来源", style="blue")
    table.add_column("结果", justify="right")
    table.add_column("耗时", justify="right")

    for e in entries:
        table.add_row(
            str(e.id),
            time.strftime("%m-%d %H:%M", time.localtime(e.timestamp)),
            e.query[:50] + ("..." if len(e.query) > 50 else ""),
            e.provider,
            str(e.result_count),
            f"{e.elapsed_ms}ms",
        )
    console.print(table)
    console.print("[dim]💡 search history -r <ID> 重复搜索[/dim]")


# ============================================================
#  cost 命令
# ============================================================

@app.command(help="查看费用统计", rich_help_panel="搜索")
def cost(
    year: Optional[int] = typer.Option(None, "--year", "-y", help="年份"),
    month: Optional[int] = typer.Option(None, "--month", "-m", help="月份"),
    detail: bool = typer.Option(False, "--detail", "-d", help="显示详细统计"),
    clear: bool = typer.Option(False, "--clear", help="清除费用记录"),
):
    """查看搜索费用统计"""
    if clear:
        GLOBAL_COST_TRACKER.clear()
        console.print("[green]✅ 费用记录已清除[/green]")
        return

    summaries = GLOBAL_COST_TRACKER.summary(year=year, month=month, group_by_provider=True)
    now = time.localtime()
    y = year or now.tm_year
    m = month or now.tm_mon

    table = RichTable(title=f"💰 {y}年{m}月 搜索费用")
    table.add_column("Provider", style="bold")
    table.add_column("查询次数", justify="right")
    table.add_column("免费额度/月", justify="right")
    table.add_column("预估费用")
    table.add_column("单价 (/1K)")

    total_cost = 0.0
    total_queries = 0

    for s in summaries:
        info = PROVIDER_SCHEMAS.get(s.provider, {})
        display_name = info.get("name", s.display_name)
        cost_per_k = info.get("cost_per_1k", "-")
        table.add_row(
            display_name,
            str(s.query_count),
            str(s.free_tier) if s.free_tier > 0 else "-",
            s.display_cost,
            f"${cost_per_k}" if isinstance(cost_per_k, (int, float)) else str(cost_per_k),
        )
        total_cost += s.estimated_cost
        total_queries += s.query_count

    console.print(table)
    if total_cost > 0:
        console.print(f"\n[bold]总计:[/bold] {total_queries} 次查询, [bold]${total_cost:.4f}[/bold]")
    else:
        console.print(f"\n[bold]总计:[/bold] {total_queries} 次查询, [green]全部免费[/green]")
    console.print("\n[dim]💡 费用为预估值，实际费用以 Provider 账单为准[/dim]")
    if detail:
        _show_cost_detail()


def _show_cost_detail():
    console.print("\n[bold]各 Provider 免费额度[/bold]")
    from search_cli.cost_tracker import FREE_TIER, PROVIDER_COST_MAP
    table = RichTable()
    table.add_column("Provider", style="bold")
    table.add_column("免费/月", justify="right")
    table.add_column("超量单价")
    for prov, free in FREE_TIER.items():
        info = PROVIDER_SCHEMAS.get(prov, {})
        cost_k = PROVIDER_COST_MAP.get(prov, 0)
        table.add_row(
            info.get("name", prov),
            str(free) if free > 0 else "无",
            f"${cost_k}/1K" if cost_k > 0 else "免费",
        )
    console.print(table)


# ============================================================
#  providers 命令
# ============================================================

@app.command(help="查看/测试搜索 Provider", rich_help_panel="配置")
def providers(
    list_available: bool = typer.Option(False, "--list", "-l", help="列出所有 Provider"),
    test: bool = typer.Option(False, "--test", "-t", help="测试连通性"),
    info: Optional[str] = typer.Option(None, "--info", help="查看指定 Provider 详情"),
):
    """管理搜索 Provider"""
    if info:
        schema = PROVIDER_SCHEMAS.get(info)
        if not schema:
            console.print(f"[red]❌ 未知 Provider: {info}[/red]")
            console.print(f"  可用: {', '.join(PROVIDER_SCHEMAS.keys())}")
            raise typer.Exit(code=1)
        console.print(f"\n[bold]{schema['name']}[/bold]")
        console.print(f"  描述: {schema['description']}")
        console.print(f"  网址: {schema['url']}")
        console.print(f"  费用: ${schema['cost_per_1k']}/千次")
        console.print(f"  字段: {', '.join(f.get('key', '') for f in schema.get('fields', []))}")
        return

    if list_available:
        table = RichTable(title="🔌 可用搜索 Provider")
        table.add_column("名称", style="bold")
        table.add_column("标识", style="dim")
        table.add_column("费用 (/1K)")
        table.add_column("描述")
        for name, schema in PROVIDER_SCHEMAS.items():
            table.add_row(
                schema["name"],
                name,
                f"${schema['cost_per_1k']}",
                schema["description"][:60],
            )
        console.print(table)
        console.print(f"\n[dim]共 {len(PROVIDER_SCHEMAS)} 个 Provider, 已实现: {', '.join(get_provider_names())}[/dim]")
        return

    if test:
        test_connectivity(Config.load())
        return

    console.print("[yellow]请指定操作: --list / --test / --info <name>[/yellow]")


# ============================================================
#  keys 命令
# ============================================================

@app.command(help="查看免费额度与注册指南", rich_help_panel="配置")
def keys():
    """查看所有 Provider 的免费额度及注册方式"""
    show_all_free_tiers()
    console.print("\n[bold]快速配置:[/bold]")
    console.print("  [dim]search config --set api_key=你的key --provider serper[/dim]")
    console.print("  [dim]search config --init  (交互式向导)[/dim]")


# ============================================================
#  setup 命令
# ============================================================

@app.command(help="一键配置搜索服务（打开浏览器→注册→配Key→测试）", rich_help_panel="配置")
def setup(
    provider: Optional[str] = typer.Argument(None, help="要配置的 Provider (serper/brave/querit/tavily/search1api)"),
):
    """一键配置搜索服务

    自动打开浏览器到注册页面，引导你完成注册、获取 Key、配置、测试的全流程。
    比 search config 更详细的步骤指引。
    """
    from search_cli.setup_wizard import run_setup_wizard
    run_setup_wizard(provider)


# ============================================================
#  config 命令
# ============================================================

@app.command(help="管理配置", rich_help_panel="配置")
def config(
    init: bool = typer.Option(False, "--init", help="运行配置向导"),
    show: bool = typer.Option(False, "--show", help="显示当前配置"),
    test: bool = typer.Option(False, "--test", help="测试 API 连通性"),
    set_key: Optional[str] = typer.Option(None, "--set", help="设置配置项 (key=value)"),
    provider: Optional[str] = typer.Option(None, "--provider", "-p", help="指定 Provider"),
):
    """管理 search-cli 配置"""
    if init or (not show and not test and not set_key and not provider):
        run_config_wizard()
        return
    if show:
        show_config()
        return
    if test:
        test_connectivity(Config.load())
        return
    if set_key and provider:
        key, _, value = set_key.partition("=")
        cfg = Config.load()
        pcfg = cfg.get_provider_config(provider)
        pcfg[key] = value
        cfg.set_provider_config(provider, pcfg)
        cfg.save()
        console.print(f"[green]✅ 已设置 {provider}.{key}[/green]")
        return
    if provider:
        from search_cli.cli.config_wizard import configure_providers_step
        cfg = Config.load()
        configure_providers_step(cfg)
        cfg.save()
        return


# ============================================================
#  mcp 命令
# ============================================================

@app.command(help="启动 MCP Server（Claude Code 集成）", rich_help_panel="集成")
def mcp(
    install: bool = typer.Option(False, "--install", help="自动注册到 Claude Code"),
):
    """启动 MCP Server 供 Claude Code 调用"""
    if install:
        _install_mcp()
        return
    from search_cli.mcp.server import run_mcp_server
    run_mcp_server()


def _install_mcp():
    claude_settings_dir = Path.home() / ".claude"
    settings_file = claude_settings_dir / "settings.local.json"
    if not claude_settings_dir.exists():
        claude_settings_dir.mkdir(parents=True, exist_ok=True)

    import json
    settings = {}
    if settings_file.exists():
        with open(settings_file) as f:
            settings = json.load(f)

    search_path = shutil.which("search-mcp") or shutil.which("search")
    if not search_path:
        console.print("[red]❌ 找不到 search 命令。请确保已安装: pip install search-cli[/red]")
        raise typer.Exit(code=1)

    settings.setdefault("mcpServers", {})["search"] = {
        "command": str(search_path),
        "args": ["mcp"],
    }

    with open(settings_file, "w") as f:
        json.dump(settings, f, indent=2)

    console.print("[green]✅ 已注册 MCP 到 Claude Code![/green]")
    console.print(f"  配置文件: {settings_file}")
    console.print("\n  重启 Claude Code 会话后即可使用。")
    console.print("  测试: [bold]search mcp[/bold]")


# ============================================================
#  交互式浏览模式
# ============================================================

def _interactive_mode(response: SearchResponse):
    try:
        import termios
        import tty
        import select
        import os
    except ImportError:
        console.print("[yellow]⚠ 交互模式需要 TTY[/yellow]")
        return

    results = response.results
    idx = 0
    total = len(results)

    def _draw():
        console.print("\033[2J\033[H", end="")
        r = results[idx]
        console.print(f"[bold cyan]{r.title}[/bold cyan]")
        console.print(f"[dim blue]📎 {r.url}[/dim blue]")
        if r.published:
            console.print(f"[dim green]📅 {r.published}[/dim green]")
        console.print("")
        console.print(r.snippet)
        if r.content:
            console.print(f"\n[dim]📄 全文 ({len(r.content)} 字符):[/dim]")
            console.print(r.content[:1000] + ("..." if len(r.content) > 1000 else ""))
        console.print(f"\n[dim]{idx+1}/{total} | [j]下一条 [k]上一条 [o]打开链接 [c]复制 [s]搜索 [q]退出[/dim]")

    def _getch() -> str:
        fd = sys.stdin.fileno()
        old = termios.tcgetattr(fd)
        try:
            tty.setraw(fd)
            ch = sys.stdin.read(1)
            if ch == "\x1b":
                ch += sys.stdin.read(2) if select.select([sys.stdin], [], [], 0.05)[0] else ""
            return ch
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, old)

    _draw()
    while True:
        ch = _getch()
        if ch == "j" or ch == "\x1b[B":
            idx = (idx + 1) % total
            _draw()
        elif ch == "k" or ch == "\x1b[A":
            idx = (idx - 1) % total
            _draw()
        elif ch == "o":
            url = results[idx].url
            if url:
                console.print(f"\n[dim]🔗 打开: {url}[/dim]")
                import subprocess as sp
                try:
                    if sys.platform == "win32":
                        os.startfile(url)
                    elif sys.platform == "darwin":
                        sp.run(["open", url], check=False)
                    else:
                        sp.run(["xdg-open", url], check=False)
                except Exception:
                    console.print(f"  [dim]请手动打开: {url}[/dim]")
        elif ch == "c":
            url = results[idx].url
            try:
                import pyperclip
                pyperclip.copy(url)
                console.print("\n[green]✅ 已复制链接[/green]")
            except ImportError:
                console.print(f"\n[dim]已复制: {url}[/dim]")
        elif ch == "/":
            console.print("\n[dim]在结果中搜索: ", end="")
            kw = sys.stdin.readline().strip()
            found = [i for i, r in enumerate(results)
                     if kw.lower() in r.title.lower() or kw.lower() in r.snippet.lower()]
            if found:
                idx = found[0]
                console.print(f"[green]找到 {len(found)} 条匹配[/green]")
            else:
                console.print("[yellow]未找到匹配[/yellow]")
            _draw()
        elif ch == "q" or ch == "\x1b":
            break


# ============================================================
#  入口
# ============================================================

def main():
    """主入口：处理 `search "query"` 默认搜索行为"""
    import sys as _sys

    # 检查：如果第一个参数不是子命令名，当做搜索 query
    known_subcommands = {"search", "history", "cost", "providers", "config", "mcp", "keys", "setup"}
    args = _sys.argv[1:] if len(_sys.argv) > 1 else []

    if args and args[0] not in known_subcommands and not args[0].startswith("-"):
        # 第一个参数不是子命令 → 当作搜索 query
        query = args[0]
        rest = args[1:]

        # 解析 --provider, -p 等选项
        provider = ""
        hybrid = False
        count = 10
        language = None
        region = None
        time_range = None
        sites_exclude = None
        raw_content = False
        json_output = False
        markdown = False
        no_cache = False
        interactive = False
        auto_provider = False

        i = 0
        while i < len(rest):
            if rest[i] in ("-p", "--provider") and i + 1 < len(rest):
                provider = rest[i + 1]
                i += 2
            elif rest[i] in ("-H", "--hybrid"):
                hybrid = True
                i += 1
            elif rest[i] in ("-n", "--count") and i + 1 < len(rest):
                try:
                    count = int(rest[i + 1])
                except ValueError:
                    pass
                i += 2
            elif rest[i] in ("-l", "--language") and i + 1 < len(rest):
                language = rest[i + 1]
                i += 2
            elif rest[i] in ("-r", "--region") and i + 1 < len(rest):
                region = rest[i + 1]
                i += 2
            elif rest[i] in ("-t", "--time") and i + 1 < len(rest):
                time_range = rest[i + 1]
                i += 2
            elif rest[i] == "--exclude" and i + 1 < len(rest):
                sites_exclude = rest[i + 1]
                i += 2
            elif rest[i] == "--raw":
                raw_content = True
                i += 1
            elif rest[i] in ("-j", "--json"):
                json_output = True
                i += 1
            elif rest[i] in ("-m", "--markdown"):
                markdown = True
                i += 1
            elif rest[i] == "--no-cache":
                no_cache = True
                i += 1
            elif rest[i] in ("-i", "--interactive"):
                interactive = True
                i += 1
            elif rest[i] in ("-a", "--auto"):
                auto_provider = True
                i += 1
            elif rest[i] in ("-V", "--version"):
                console.print(f"search-cli v{__version__}")
                return
            elif rest[i] == "--help":
                console.print(app.get_help())
                return
            else:
                i += 1

        _execute_search(
            query=query, provider=provider, hybrid=hybrid, count=count,
            language=language, region=region, time_range=time_range,
            sites_exclude=sites_exclude, raw_content=raw_content,
            json_output=json_output, markdown=markdown,
            no_cache=no_cache, interactive=interactive,
            auto_provider=auto_provider,
        )
    else:
        # 有子命令或 --help/--version → 走 Typer 正常流程
        app()


if __name__ == "__main__":
    main()
