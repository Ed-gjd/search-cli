"""费用追踪 —— 按 Provider 和月份统计搜索费用

功能：
  - 每次搜索自动记录费用（基于 Provider 的 cost_per_1k）
  - search cost              → 本月费用汇总
  - search cost --month 6    → 指定月份
  - search cost --provider   → 按 Provider 拆分
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

from platformdirs import user_data_dir

from search_cli.db import connect
from search_cli.providers import get_provider_info

# 优先当前目录 .search-cli/，其次 XDG 目录
_LOCAL_DIR = Path.cwd() / ".search-cli"
_XDG_DIR = Path(user_data_dir("search-cli", ensure_exists=True))
if _LOCAL_DIR.exists():
    DATA_DIR = _LOCAL_DIR
else:
    _LOCAL_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR = _LOCAL_DIR
DB_PATH = DATA_DIR / "cost.db"

# 各 Provider 的每千次费用（作为 fallback）
PROVIDER_COST_MAP: Dict[str, float] = {
    "brave": 0.0,  # 免费额度内不收费
    "exa": 12.0,   # $7/1k 搜索 + 摘要 ≈ $0.012/次
    "querit": 4.0,
    "tavily": 8.0,
    "serper": 1.0,
    "search1api": 1.2,
}

# 免费额度（每月）—— 单一事实源在 quota.py，这里只做再导出
from search_cli.quota import FREE_TIER  # noqa: E402


def estimate_cost(provider: str, query_count: int) -> float:
    """估算一次搜索的费用"""
    info = get_provider_info(provider)
    if info:
        cost_per_1k = info["cost_per_1k"]
    else:
        cost_per_1k = PROVIDER_COST_MAP.get(provider, 1.0)

    # Brave 有免费额度
    if provider == "brave":
        return 0.0  # 在免费额度内不计费

    return (query_count / 1000) * cost_per_1k


@dataclass
class CostSummary:
    """费用汇总"""

    provider: str
    query_count: int
    estimated_cost: float
    free_tier: int
    display_name: str = ""

    @property
    def display_cost(self) -> str:
        if self.free_tier > 0 and self.query_count <= self.free_tier:
            return f"免费 (剩余 {self.free_tier - self.query_count} 次)"
        if self.estimated_cost == 0:
            return "免费"
        return f"${self.estimated_cost:.4f}"

    def to_dict(self) -> dict:
        return {
            "provider": self.provider,
            "display_name": self.display_name,
            "queries": self.query_count,
            "cost": round(self.estimated_cost, 6),
            "free_tier": self.free_tier,
        }


class CostTracker:
    """费用追踪器"""

    def __init__(self, db_path: Optional[Path] = None):
        self._db_path = db_path or DB_PATH
        self._init_db()

    def _init_db(self):
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        with connect(self._db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS cost_records (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    provider TEXT NOT NULL,
                    query_count INTEGER DEFAULT 1,
                    estimated_cost REAL DEFAULT 0.0,
                    timestamp REAL NOT NULL
                )
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_cost_provider
                ON cost_records(provider)
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_cost_time
                ON cost_records(timestamp)
            """)

    def record(self, provider: str, query_count: int = 1, cost: float = 0.0):
        """记录一次调用。

        免费调用也要记 —— 额度是有限的，不记账就没法知道哪家快烧完了。
        """
        with connect(self._db_path) as conn:
            conn.execute(
                "INSERT INTO cost_records (provider, query_count, estimated_cost, timestamp) "
                "VALUES (?, ?, ?, ?)",
                (provider, query_count, cost, time.time()),
            )

    def summary(self, year: Optional[int] = None, month: Optional[int] = None,
                group_by_provider: bool = True) -> List[CostSummary]:
        """获取费用汇总"""
        now = time.localtime()
        year = year or now.tm_year
        month = month or now.tm_mon

        # 计算时间范围
        start = time.mktime((year, month, 1, 0, 0, 0, 0, 0, 0))
        if month == 12:
            end = time.mktime((year + 1, 1, 1, 0, 0, 0, 0, 0, 0))
        else:
            end = time.mktime((year, month + 1, 1, 0, 0, 0, 0, 0, 0))

        with connect(self._db_path) as conn:
            if group_by_provider:
                rows = conn.execute(
                    "SELECT provider, SUM(query_count), SUM(estimated_cost) "
                    "FROM cost_records WHERE timestamp >= ? AND timestamp < ? "
                    "GROUP BY provider ORDER BY SUM(estimated_cost) DESC",
                    (start, end),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT '总计' as provider, SUM(query_count), SUM(estimated_cost) "
                    "FROM cost_records WHERE timestamp >= ? AND timestamp < ?",
                    (start, end),
                ).fetchall()

        results: List[CostSummary] = []
        for provider, qcount, cost in rows:
            results.append(CostSummary(
                provider=provider,
                query_count=qcount or 0,
                estimated_cost=cost or 0.0,
                free_tier=FREE_TIER.get(provider, 0),
                display_name=provider.capitalize(),
            ))

        if not results:
            # 显示各 Provider 的报告（即使没有记录）
            for prov, cost_per_1k in PROVIDER_COST_MAP.items():
                results.append(CostSummary(
                    provider=prov,
                    query_count=0,
                    estimated_cost=0.0,
                    free_tier=FREE_TIER.get(prov, 0),
                    display_name=prov.capitalize(),
                ))

        return results

    def clear(self):
        """清除所有费用记录"""
        with connect(self._db_path) as conn:
            conn.execute("DELETE FROM cost_records")


GLOBAL_COST_TRACKER = CostTracker()
