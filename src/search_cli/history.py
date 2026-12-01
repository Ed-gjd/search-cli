"""搜索历史 —— SQLite 持久化存储

功能：
  - 记录每次搜索的 query / provider / 结果数 / 耗时 / 时间
  - search history           → 查看最近历史
  - search history <N>       → 重复第 N 条搜索
  - search history --clear   → 清除历史
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

from platformdirs import user_data_dir

from search_cli.db import connect
from search_cli.models import SearchResponse

# 优先当前目录 .search-cli/，其次 XDG 目录
_LOCAL_DIR = Path.cwd() / ".search-cli"
_XDG_DIR = Path(user_data_dir("search-cli", ensure_exists=True))
if _LOCAL_DIR.exists():
    DATA_DIR = _LOCAL_DIR
else:
    _LOCAL_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR = _LOCAL_DIR  # 也存当前目录
DB_PATH = DATA_DIR / "history.db"


@dataclass
class HistoryEntry:
    """单条搜索历史"""

    id: int
    query: str
    provider: str
    result_count: int
    elapsed_ms: int
    timestamp: float
    estimated_cost: float = 0.0

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "query": self.query,
            "provider": self.provider,
            "results": self.result_count,
            "elapsed_ms": self.elapsed_ms,
            "cost": self.estimated_cost,
            "time": time.strftime("%Y-%m-%d %H:%M", time.localtime(self.timestamp)),
        }


class SearchHistory:
    """搜索历史管理器"""

    def __init__(self, db_path: Optional[Path] = None):
        self._db_path = db_path or DB_PATH
        self._init_db()

    def _init_db(self):
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        with connect(self._db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS search_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    query TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    result_count INTEGER DEFAULT 0,
                    elapsed_ms INTEGER DEFAULT 0,
                    timestamp REAL NOT NULL,
                    estimated_cost REAL DEFAULT 0.0
                )
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_timestamp
                ON search_history(timestamp DESC)
            """)

    def record(self, query: str, provider: str, response: Optional[SearchResponse] = None,
               elapsed_ms: int = 0, cost: float = 0.0):
        """记录一次搜索"""
        with connect(self._db_path) as conn:
            conn.execute(
                "INSERT INTO search_history (query, provider, result_count, elapsed_ms, timestamp, estimated_cost) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (
                    query,
                    provider,
                    len(response) if response else 0,
                    response.elapsed_ms if response else elapsed_ms,
                    time.time(),
                    cost,
                ),
            )

    def recent(self, limit: int = 20) -> List[HistoryEntry]:
        """获取最近的历史"""
        with connect(self._db_path) as conn:
            rows = conn.execute(
                "SELECT id, query, provider, result_count, elapsed_ms, timestamp, estimated_cost "
                "FROM search_history ORDER BY timestamp DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [HistoryEntry(*row) for row in rows]

    def get(self, history_id: int) -> Optional[HistoryEntry]:
        """按 ID 获取历史条目"""
        with connect(self._db_path) as conn:
            row = conn.execute(
                "SELECT id, query, provider, result_count, elapsed_ms, timestamp, estimated_cost "
                "FROM search_history WHERE id = ?",
                (history_id,),
            ).fetchone()
            return HistoryEntry(*row) if row else None

    def clear(self):
        """清除所有历史"""
        with connect(self._db_path) as conn:
            conn.execute("DELETE FROM search_history")

    def delete(self, history_id: int):
        """删除单条历史"""
        with connect(self._db_path) as conn:
            conn.execute("DELETE FROM search_history WHERE id = ?", (history_id,))

    def search(self, keyword: str, limit: int = 20) -> List[HistoryEntry]:
        """按关键词搜索历史"""
        with connect(self._db_path) as conn:
            rows = conn.execute(
                "SELECT id, query, provider, result_count, elapsed_ms, timestamp, estimated_cost "
                "FROM search_history WHERE query LIKE ? ORDER BY timestamp DESC LIMIT ?",
                (f"%{keyword}%", limit),
            ).fetchall()
            return [HistoryEntry(*row) for row in rows]

    @property
    def count(self) -> int:
        with connect(self._db_path) as conn:
            return conn.execute("SELECT COUNT(*) FROM search_history").fetchone()[0]


# 全局实例
GLOBAL_HISTORY = SearchHistory()
