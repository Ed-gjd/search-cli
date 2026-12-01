"""SQLite 连接助手 —— 供 history / cost_tracker 等模块共用"""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


@contextmanager
def connect(db_path: Path) -> Iterator[sqlite3.Connection]:
    # with sqlite3.connect(...) 只提交事务、不关闭连接，遗留句柄在 Windows 上会锁住 db 文件
    conn = sqlite3.connect(str(db_path))
    try:
        with conn:
            yield conn
    finally:
        conn.close()
