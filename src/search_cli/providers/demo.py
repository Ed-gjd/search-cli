"""Demo Provider —— 零配置，无需 API Key

使用内置数据集模拟搜索，展示 search-cli 的完整工作流。
在任何网络环境下都可以使用，无需注册任何服务。

配置真实 API Key 后自动切换为在线搜索。
"""

from __future__ import annotations

from typing import List, Optional

from search_cli.models import SearchRequest, SearchResult, SearchResponse
from search_cli.providers.base import BaseSearchProvider

# 内置演示数据 —— 涵盖主流技术话题
DEMO_RESULTS = {
    "python": [
        SearchResult(title="Python 官方文档", url="https://docs.python.org/3/",
                     snippet="Python 官方文档，包含教程、库参考、语言参考等。适合各层次 Python 开发者。",
                     score=0.98, published="2026-07", source="python.org", provider="demo"),
        SearchResult(title="Python 3.13 新特性详解", url="https://realpython.com/python313-new-features/",
                     snippet="Python 3.13 引入了 JIT 编译器、改进的交互式解释器、更快的异常处理等重大特性。",
                     score=0.95, published="2026-06", source="realpython.com", provider="demo"),
        SearchResult(title="Python 异步编程实战指南", url="https://fastapi.tiangolo.com/async/",
                     snippet="深入理解 Python async/await 机制，掌握 asyncio 库的使用方法和最佳实践。",
                     score=0.90, published="2026-05", source="fastapi.tiangolo.com", provider="demo"),
    ],
    "rust": [
        SearchResult(title="Rust 程序设计语言（中文版）", url="https://rustwiki.org/zh-CN/book/",
                     snippet="Rust 官方教程中文翻译，从入门到精通系统学习 Rust 语言。",
                     score=0.97, published="2026-07", source="rustwiki.org", provider="demo"),
        SearchResult(title="Rust 2026 Edition 新特性", url="https://blog.rust-lang.org/2026/edition/",
                     snippet="Rust 2026 Edition 发布：异步闭包、更安全的 Pin、改进的 trait 系统。",
                     score=0.94, published="2026-06", source="blog.rust-lang.org", provider="demo"),
    ],
    "ai": [
        SearchResult(title="AI Agent 框架对比 2026", url="https://example.com/ai-agent-comparison",
                     snippet="LangChain、CrewAI、AutoGPT、Claude Agent 等主流 AI Agent 框架的详细对比评测。",
                     score=0.96, published="2026-07", source="example.com", provider="demo"),
        SearchResult(title="大模型 RAG 技术最佳实践", url="https://example.com/rag-best-practices",
                     snippet="深入探讨 RAG（检索增强生成）的技术选型、架构设计和性能优化策略。",
                     score=0.92, published="2026-06", source="example.com", provider="demo"),
    ],
    "search": [
        SearchResult(title="search-cli 统一搜索工具", url="https://github.com/user/search-cli",
                     snippet="终端 + Agent 统一的搜索入口，支持多搜索引擎切换，零配置即可使用。",
                     score=1.0, published="2026-07", source="github.com", provider="demo"),
        SearchResult(title="2026 年 AI 搜索 API 对比", url="https://example.com/search-api-comparison",
                     snippet="Querit AI、Tavily、Brave Search、Serper.dev、Search1API 等主流搜索 API 的性价比评测。",
                     score=0.93, published="2026-06", source="example.com", provider="demo"),
    ],
}

# 通用后备结果
FALLBACK_RESULTS = [
    SearchResult(title="维基百科 - 相关条目", url="https://www.wikipedia.org",
                 snippet="维基百科是一个多语言、内容开放的百科全书项目。",
                 score=0.8, published="2026", source="wikipedia", provider="demo"),
    SearchResult(title="Stack Overflow - 技术问答", url="https://stackoverflow.com",
                 snippet="Stack Overflow 是全球最大的技术问答社区。",
                 score=0.75, published="2026", source="stackoverflow.com", provider="demo"),
]


class DemoProvider(BaseSearchProvider):
    """演示用 Provider —— 零配置，内置数据"""

    name = "demo"
    display_name = "Demo (离线演示)"
    cost_per_1k = 0.0  # 完全免费

    def __init__(self, api_key: Optional[str] = None, **kwargs):
        super().__init__(api_key="demo", **kwargs)

    async def search(self, req: SearchRequest) -> SearchResponse:
        query_lower = req.query.lower()

        # 尝试关键词匹配
        matched_keywords = [kw for kw in DEMO_RESULTS if kw in query_lower]

        if matched_keywords:
            # 按匹配度排序：匹配词越靠前越好
            matched_keywords.sort(key=lambda kw: query_lower.index(kw))
            best_keyword = matched_keywords[0]
            results = DEMO_RESULTS[best_keyword]
        else:
            # 无匹配关键词：在所有演示数据中搜索
            all_results = []
            for kw_list in DEMO_RESULTS.values():
                all_results.extend(kw_list)
            # 按 query 中的词匹配
            results = []
            query_words = set(query_lower.split())
            for r in all_results:
                title_lower = r.title.lower()
                snippet_lower = r.snippet.lower()
                matches = sum(1 for w in query_words if w in title_lower or w in snippet_lower)
                if matches > 0:
                    r.score = min(1.0, r.score + matches * 0.05)
                    results.append(r)
            # 排序
            results.sort(key=lambda r: r.score, reverse=True)
            if not results:
                results = FALLBACK_RESULTS

        return SearchResponse(
            results=results[: req.count],
            total=len(results),
            query_id="demo",
            elapsed_ms=42,  # 模拟 42ms
            provider="demo",
        )

    @property
    def is_configured(self) -> bool:
        return True  # Demo Provider 始终可用
