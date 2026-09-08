"""MCP Server —— 供 Claude Code 调用的搜索工具

注册方式：
  1. search mcp --install（自动注册到 Claude Code settings）
  2. 或手动在 settings.local.json 中添加 MCP 配置
"""

from __future__ import annotations

import asyncio
import json
import sys
from typing import Any, Optional

from search_cli.cache import get_cache
from search_cli.config import Config
from search_cli.errors import SearchError
from search_cli.models import SearchRequest

# ---- MCP SDK 导入 ----
try:
    from mcp.server import Server
    from mcp.server.stdio import stdio_server
    from mcp.types import Tool, TextContent
    HAS_MCP = True
except ImportError:
    HAS_MCP = False


def _make_web_search_tool() -> Tool:
    """创建 web_search 工具定义"""
    return Tool(
        name="web_search",
        description="""搜索网页，返回结构化结果（含标题、链接、摘要）。

当你需要获取最新信息、实时数据、或搜索特定主题时使用此工具。

支持时间过滤和语言/地区过滤。

注意：返回的是列表格式，包含标题、URL、摘要、日期等信息。
""",
        inputSchema={
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "搜索关键词（建议用中文或英文，清晰描述）",
                },
                "count": {
                    "type": "integer",
                    "description": "返回结果数量 (1-20)",
                    "default": 10,
                    "minimum": 1,
                    "maximum": 20,
                },
                "time_range": {
                    "type": "string",
                    "description": "时间范围过滤: d1(一天内) w1(一周内) m1(一月内) y1(一年内)",
                    "enum": ["d1", "w1", "m1", "y1"],
                },
                "language": {
                    "type": "string",
                    "description": "语言过滤，如 zh-CN, en, ja",
                },
                "raw_content": {
                    "type": "boolean",
                    "description": "是否获取完整页面文本（用于深度阅读）",
                    "default": False,
                },
                "provider": {
                    "type": "string",
                    "description": "搜索服务 (brave/querit)，不填使用默认",
                    "enum": ["brave", "querit"],
                },
            },
            "required": ["query"],
        },
    )


async def _handle_web_search(
    query: str,
    count: int = 10,
    time_range: Optional[str] = None,
    language: Optional[str] = None,
    raw_content: bool = False,
    provider: Optional[str] = None,
) -> str:
    """处理 web_search 调用"""
    cfg = Config.load()
    provider_name = provider or cfg.default_provider or "brave"

    req = SearchRequest(
        query=query,
        count=min(count, 20),
        language=language or cfg.language or None,
        time_range=time_range,
        raw_content=raw_content,
    )

    # 尝试缓存
    cache = get_cache(cfg.cache_ttl)
    cached = cache.get(provider_name, query, count, time_range)
    if cached is not None:
        return _format_results(cached, cached=True)

    from search_cli.providers import get_provider

    try:
        provider_inst = get_provider(provider_name, cfg)
        response = await provider_inst.search(req)
    except Exception as e:
        # 尝试降级
        fallbacks = cfg.fallback_providers
        if fallbacks:
            for fb_name in fallbacks:
                if fb_name == provider_name:
                    continue
                try:
                    fb_provider = get_provider(fb_name, cfg)
                    response = await fb_provider.search(req)
                    provider_name = fb_name
                    break
                except Exception:
                    continue
            else:
                raise SearchError(f"搜索失败: {e}")
        else:
            raise SearchError(f"搜索失败: {e}")

    cache.set(provider_name, query, response, count, time_range)
    return _format_results(response)


def _format_results(response, cached: bool = False) -> str:
    """将搜索结果格式化为 Markdown"""
    if response.empty:
        return "没有找到相关结果。"

    lines = [f"**搜索结果** | ⚡ {response.elapsed_ms}ms | 来源: {response.provider}"]
    if cached:
        lines.append("*(来自缓存)*")
    lines.append("")

    for i, r in enumerate(response.results, 1):
        lines.append(f"### {i}. {r.title}")
        lines.append(f"📎 {r.url}")
        meta = []
        if r.published:
            meta.append(f"📅 {r.published}")
        if r.score:
            meta.append(f"⭐ 相关性: {r.score:.2f}")
        if meta:
            lines.append(" | ".join(meta))
        lines.append("")
        lines.append(r.snippet)
        lines.append("")
        if r.content:
            lines.append("> 完整内容:")
            lines.append(f"> {r.content[:500]}")
            lines.append("")

    lines.append(f"---\n⚡ {response.elapsed_ms}ms · {len(response.results)} 条结果 · 来源: {response.provider}")
    return "\n".join(lines)


async def _serve_stdio():
    """通过 stdio 提供 MCP 服务"""
    app = Server("search")

    @app.list_tools()
    async def list_tools():
        return [_make_web_search_tool()]

    @app.call_tool()
    async def call_tool(name: str, arguments: Any):
        if name != "web_search":
            raise ValueError(f"未知工具: {name}")

        args = arguments if isinstance(arguments, dict) else json.loads(arguments)

        try:
            result = await _handle_web_search(**args)
            return [TextContent(type="text", text=result)]
        except Exception as e:
            return [TextContent(type="text", text=f"搜索失败: {e}")]

    async with stdio_server() as (read_stream, write_stream):
        await app.run(read_stream, write_stream, app.create_initialization_options())


def run_mcp_server(port: int = 8765, use_sse: bool = False):
    """启动 MCP Server"""
    if not HAS_MCP:
        print("错误: MCP SDK 未安装。请执行: pip install 'mcp>=1.0'", file=sys.stderr)
        sys.exit(1)

    if use_sse:
        print(f"SSE 模式暂不支持，请使用默认的 stdio 模式。", file=sys.stderr)
        sys.exit(1)

    try:
        asyncio.run(_serve_stdio())
    except KeyboardInterrupt:
        pass


def server_main():
    """search-mcp 命令入口"""
    run_mcp_server()


if __name__ == "__main__":
    server_main()
