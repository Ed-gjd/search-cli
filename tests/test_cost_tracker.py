"""费用追踪测试"""

from pathlib import Path

import pytest

from search_cli.cost_tracker import CostTracker, CostSummary, estimate_cost


class TestEstimateCost:
    def test_brave_free(self):
        assert estimate_cost("brave", 1) == 0.0
        assert estimate_cost("brave", 100) == 0.0

    def test_querit_cost(self):
        cost = estimate_cost("querit", 1)
        assert cost == 0.004  # $4/1000 = $0.004/次

    def test_tavily_cost(self):
        cost = estimate_cost("tavily", 500)
        assert cost == pytest.approx(4.0)  # $8/1000 * 500 = $4.0

    def test_search1api_cost(self):
        cost = estimate_cost("search1api", 1)
        assert cost == 0.0012

    def test_unknown_provider(self):
        cost = estimate_cost("unknown", 10)
        assert cost == 0.01  # 默认 $1/1K


class TestCostTracker:
    def test_record_and_summary(self, tmp_path):
        db = tmp_path / "test_cost.db"
        tracker = CostTracker(db)

        tracker.record("querit", 1, 0.004)
        tracker.record("querit", 1, 0.004)
        tracker.record("tavily", 1, 0.008)

        # 默认本月
        summaries = tracker.summary()
        assert len(summaries) >= 2

        # 找 querit
        qs = [s for s in summaries if s.provider == "querit"]
        assert len(qs) == 1
        assert qs[0].query_count == 2

    def test_free_query_recorded(self, tmp_path):
        """免费调用也要记账 —— 额度有限，不记账就不知道哪家快烧完"""
        db = tmp_path / "test_cost.db"
        tracker = CostTracker(db)

        tracker.record("brave", 1, 0.0)
        summaries = tracker.summary()
        bs = [s for s in summaries if s.provider == "brave"]
        assert len(bs) == 1
        assert bs[0].query_count == 1
        assert bs[0].estimated_cost == 0.0

    def test_clear(self, tmp_path):
        db = tmp_path / "test_cost.db"
        tracker = CostTracker(db)
        tracker.record("querit", 1, 0.004)
        tracker.clear()
        summaries = tracker.summary()
        for s in summaries:
            assert s.query_count == 0

    def test_cost_summary_display(self):
        s = CostSummary(provider="brave", query_count=500, estimated_cost=0.0,
                        free_tier=1000, display_name="Brave")
        assert "免费" in s.display_cost

        s2 = CostSummary(provider="querit", query_count=1500, estimated_cost=6.0,
                         free_tier=1000, display_name="Querit")
        assert "$6" in s2.display_cost or "0" in s2.display_cost
