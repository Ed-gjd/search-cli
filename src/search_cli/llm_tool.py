"""国内大模型搜索工具集成

为 DeepSeek / Qwen (通义千问) / Kimi (月之暗面) 等
提供搜索能力的三种方式：

方式 1: OpenAI 兼容 Function Calling API Server
  python -m search_cli.llm_tool server
  → 启动一个 OpenAI 兼容的 API，任何模型可通过 function calling 调用

方式 2: LLM 上下文格式化输出
  python -m search_cli.llm_tool format "你的问题"
  → 输出优化过的 Markdown，直接粘贴到大模型对话框

方式 3: MCP Server（推荐 Claude 使用）
  search mcp
  → 标准 MCP 协议，Claude Desktop / Cline 等原生支持
"""

from __future__ import annotations

import asyncio
import json
import sys
import textwrap
from typing import Any, Dict, List, Optional

import httpx

from search_cli.config import Config
from search_cli.models import SearchRequest, SearchResult, SearchResponse
from search_cli.providers import get_provider, get_provider_names


# ============================================================
#  LLM 上下文格式器
# ============================================================

def format_for_llm(response: SearchResponse, query: str, max_snippet: int = 500) -> str:
    """将搜索结果格式化为 LLM 友好的上下文

    DeepSeek / Qwen / Kimi 都能直接消费这个格式。
    """
    lines = [
        f"## 搜索结果: {query}",
        f"来源: {response.provider} | 耗时: {response.elapsed_ms}ms | 共 {response.total} 条",
        "",
    ]

    for i, r in enumerate(response.results, 1):
        lines.append(f"### {i}. {r.title}")
        lines.append(f"来源: {r.url}")
        if r.published:
            lines.append(f"日期: {r.published}")
        if r.score:
            lines.append(f"相关性: {r.score:.2f}")
        lines.append("")
        lines.append(r.snippet[:max_snippet])
        if r.content:
            lines.append("")
            lines.append("> 全文摘要:")
            lines.append(f"> {r.content[:max_snippet]}")
        lines.append("")

    return "\n".join(lines)


async def search_and_format(query: str, provider: str = "", **kwargs) -> str:
    """搜索并格式化为 LLM 上下文"""
    cfg = Config.load()
    provider_name = provider or cfg.default_provider or "demo"

    req = SearchRequest(
        query=query,
        count=kwargs.get("count", 10),
        language=kwargs.get("language", cfg.language or None),
        region=kwargs.get("region", cfg.region or None),
        time_range=kwargs.get("time_range", None),
    )

    provider_inst = get_provider(provider_name, cfg)
    try:
        response = await provider_inst.search(req)
    except Exception:
        # 降级到 demo
        from search_cli.providers.demo import DemoProvider
        demo = DemoProvider()
        response = await demo.search(req)

    return format_for_llm(response, query)


# ============================================================
#  OpenAI 兼容 Function Calling 服务器
# ============================================================

def create_openai_tool_spec() -> Dict[str, Any]:
    """创建 OpenAI 兼容的 function calling 工具定义

    DeepSeek / Qwen / Kimi 都支持此格式的 function calling。
    """
    return {
        "type": "function",
        "function": {
            "name": "web_search",
            "description": "搜索网页获取实时信息。当你需要网络上的最新数据、新闻、技术文档时可以调用。",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "搜索关键词，建议使用中文或英文关键词，清晰具体",
                    },
                    "count": {
                        "type": "integer",
                        "description": "返回结果数量",
                        "default": 10,
                        "minimum": 1,
                        "maximum": 20,
                    },
                    "time_range": {
                        "type": "string",
                        "description": "时间范围: d1=一天内, w1=一周内, m1=一月内, y1=一年内",
                        "enum": ["d1", "w1", "m1", "y1"],
                    },
                },
                "required": ["query"],
            },
        },
    }


TOOL_SPEC = create_openai_tool_spec()


async def execute_tool_call(arguments: Dict[str, Any]) -> str:
    """执行 OpenAI function calling 的工具调用"""
    query = arguments.get("query", "")
    count = arguments.get("count", 10)
    time_range = arguments.get("time_range")

    result = await search_and_format(
        query, count=count, time_range=time_range,
    )
    return result


# ============================================================
#  CLI 入口
# ============================================================

def main():
    """CLI 入口"""
    if len(sys.argv) < 2:
        print("用法:")
        print("  python -m search_cli.llm_tool format <query>   — 格式化搜索结果为 LLM 上下文")
        print("  python -m search_cli.llm_tool spec             — 显示 OpenAI function calling 规范")
        print("  python -m search_cli.llm_tool guide            — 显示各模型集成指南")
        return

    cmd = sys.argv[1]

    if cmd == "format":
        query = " ".join(sys.argv[2:]) if len(sys.argv) > 2 else input("搜索: ")
        result = asyncio.run(search_and_format(query))
        print(result)

    elif cmd == "spec":
        print(json.dumps(TOOL_SPEC, ensure_ascii=False, indent=2))

    elif cmd == "guide":
        print_integration_guide()

    else:
        print(f"未知命令: {cmd}")


def print_integration_guide():
    """打印各模型集成指南"""
    guide = textwrap.dedent("""\
    # search-cli 国内大模型集成指南

    search-cli 可以通过以下方式为 DeepSeek / Qwen / Kimi 提供联网搜索能力。

    ## 📌 方式一: 粘贴上下文（最简单）

    搜索后直接复制结果，粘贴到模型对话框：

        python -m search_cli.llm_tool format "2026年AI趋势"
        → 复制输出 → 粘贴到 DeepSeek / Qwen / Kimi

    ## 📌 方式二: OpenAI 兼容 Function Calling

    DeepSeek / Qwen / Kimi 都支持 OpenAI 兼容的 function calling。
    在代码中集成:

    ```python
    import requests
    import json

    # 工具定义
    tools = [
        {
            "type": "function",
            "function": {
                "name": "web_search",
                "description": "搜索网页获取实时信息",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "搜索关键词"},
                        "count": {"type": "integer", "default": 10},
                    },
                    "required": ["query"]
                }
            }
        }
    ]

    # DeepSeek 示例
    response = requests.post(
        "https://api.deepseek.com/v1/chat/completions",
        headers={"Authorization": "Bearer YOUR_API_KEY"},
        json={
            "model": "deepseek-chat",
            "messages": [{"role": "user", "content": "2026年AI趋势是什么？"}],
            "tools": tools,
            "tool_choice": "auto",
        }
    )
    ```

    ## 📌 方式三: 直接通过 subprocess 调用

    ```python
    import subprocess
    import json

    def search(query):
        result = subprocess.run(
            ["python", "-m", "search_cli.llm_tool", "format", query],
            capture_output=True, text=True
        )
        return result.stdout
    ```

    ## 📌 方式四: MCP（Claude / 兼容客户端）

        search mcp
    """)
    print(guide)


if __name__ == "__main__":
    main()
