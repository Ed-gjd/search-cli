"""搜索历史测试"""

import time
from pathlib import Path

import pytest

from search_cli.history import SearchHistory, HistoryEntry
from search_cli.models import SearchResponse, SearchResult


class TestSearchHistory:
    def test_history_record_and_recent(self, tmp_path):
        db = tmp_path / "test_history.db"
        hist = SearchHistory(db)

        hist.record("test query", "brave", None, 100, 0.0)
        entries = hist.recent(10)
        assert len(entries) == 1
        assert entries[0].query == "test query"
        assert entries[0].provider == "brave"
        assert entries[0].elapsed_ms == 100

    def test_history_multiple_entries(self, tmp_path):
        db = tmp_path / "test_history.db"
        hist = SearchHistory(db)

        for i in range(5):
            resp = SearchResponse(
                results=[SearchResult(title=f"R{i}", url=f"https://x{i}.com", snippet="s")],
                total=i,
            )
            hist.record(f"query {i}", "brave", resp, i * 100)

        entries = hist.recent(10)
        assert len(entries) == 5
        # 按时间降序: 最新的在第一个
        assert entries[0].query == "query 4"

    def test_history_limit(self, tmp_path):
        db = tmp_path / "test_history.db"
        hist = SearchHistory(db)

        for i in range(10):
            hist.record(f"q{i}", "brave", elapsed_ms=i)

        entries = hist.recent(3)
        assert len(entries) == 3

    def test_get_by_id(self, tmp_path):
        db = tmp_path / "test_history.db"
        hist = SearchHistory(db)

        hist.record("find me", "querit", elapsed_ms=200)
        entries = hist.recent(1)
        eid = entries[0].id

        found = hist.get(eid)
        assert found is not None
        assert found.query == "find me"
        assert found.provider == "querit"

        assert hist.get(99999) is None

    def test_search_keyword(self, tmp_path):
        db = tmp_path / "test_history.db"
        hist = SearchHistory(db)

        hist.record("Rust programming", "brave")
        hist.record("Python async", "brave")
        hist.record("Rust vs Go", "tavily")

        results = hist.search("Rust")
        assert len(results) == 2
        assert all("Rust" in r.query for r in results)

    def test_delete(self, tmp_path):
        db = tmp_path / "test_history.db"
        hist = SearchHistory(db)
        hist.record("to delete", "brave")
        eid = hist.recent(1)[0].id

        hist.delete(eid)
        assert hist.get(eid) is None

    def test_clear(self, tmp_path):
        db = tmp_path / "test_history.db"
        hist = SearchHistory(db)
        hist.record("a", "brave")
        hist.record("b", "brave")
        assert hist.count == 2

        hist.clear()
        assert hist.count == 0

    def test_count(self, tmp_path):
        db = tmp_path / "test_history.db"
        hist = SearchHistory(db)
        assert hist.count == 0

        for i in range(3):
            hist.record(f"q{i}", "brave")
        assert hist.count == 3
