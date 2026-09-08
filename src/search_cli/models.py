"""搜索相关的数据模型"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class SearchRequest:
    """搜索请求参数

    Attributes:
        query: 搜索关键词
        count: 返回结果数量 (1-50)
        offset: 分页偏移
        language: 语言过滤, 如 zh-CN, en, ja
        region: 地区过滤, 如 cn, us, jp
        time_range: 时间范围, d1/w1/m1/y1 或 None(不限)
        sites_include: 仅搜索这些站点
        sites_exclude: 排除这些站点
        raw_content: 是否获取完整页面文本
        safe_search: 安全搜索级别
    """

    query: str
    count: int = 10
    offset: int = 0
    language: Optional[str] = None
    region: Optional[str] = None
    time_range: Optional[str] = None
    sites_include: Optional[List[str]] = None
    sites_exclude: Optional[List[str]] = None
    raw_content: bool = False
    safe_search: bool = True


@dataclass
class SearchResult:
    """单条搜索结果"""

    title: str
    url: str
    snippet: str
    content: Optional[str] = None  # 完整页面文本
    score: float = 0.0  # 相关性评分 (0-1)
    published: Optional[str] = None  # 发布日期
    source: str = "web"  # 来源类型
    language: Optional[str] = None  # 内容语言
    provider: str = ""  # 来自哪个 provider

    def to_markdown(self) -> str:
        """转为 Markdown 格式"""
        lines = [f"### {self.title}", f"来源: {self.url}"]
        if self.published:
            lines.append(f"日期: {self.published}")
        lines.append("")
        lines.append(self.snippet)
        return "\n".join(lines)

    def to_dict(self) -> dict:
        return {
            "title": self.title,
            "url": self.url,
            "snippet": self.snippet,
            "content": self.content,
            "score": self.score,
            "published": self.published,
            "source": self.source,
            "language": self.language,
            "provider": self.provider,
        }


@dataclass
class SearchResponse:
    """搜索响应"""

    results: List[SearchResult]
    total: int = 0
    query_id: str = ""
    elapsed_ms: int = 0
    provider: str = ""

    def to_json(self) -> str:
        """转为 JSON 字符串"""
        import json

        return json.dumps(
            {
                "query_id": self.query_id,
                "total": self.total,
                "elapsed_ms": self.elapsed_ms,
                "provider": self.provider,
                "results": [r.to_dict() for r in self.results],
            },
            ensure_ascii=False,
            indent=2,
        )

    def to_markdown(self) -> str:
        """转为完整 Markdown"""
        sections = []
        for i, r in enumerate(self.results, 1):
            sections.append(
                f"### {i}. {r.title}\n\n"
                f"📎 {r.url}\n\n"
                f"{r.snippet}\n"
            )
        return "\n---\n".join(sections)

    @property
    def empty(self) -> bool:
        return len(self.results) == 0

    def __len__(self) -> int:
        return len(self.results)


@dataclass
class ProviderStatus:
    """Provider 连通性检查结果"""

    name: str
    available: bool
    latency_ms: float = 0.0
    error: Optional[str] = None
    configured: bool = False


@dataclass
class SearchCost:
    """单次搜索的费用估算"""

    provider: str
    queries: int = 1
    cost_per_1k: float = 0.0
    estimated_cost: float = 0.0

    def __str__(self) -> str:
        if self.estimated_cost == 0:
            return f"{self.provider}: 免费"
        return f"{self.provider}: ~${self.estimated_cost:.5f}"
