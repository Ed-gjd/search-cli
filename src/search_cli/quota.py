"""免费额度单一事实源 —— 路由和记账都从这里读，别在别处再抄一份"""

from __future__ import annotations

from typing import Dict, Optional

# 每月免费额度（单位：次，2026-11-07 官方价目快照）
FREE_TIER: Dict[str, int] = {
    "brave": 5000,     # Free AI 计划 5,000 次/月，1 QPS
    "exa": 833,        # $10/月信用 ÷ 约 $0.012/次（5 条结果 + 摘要）
    "tavily": 1000,    # 1,000 credits/月，basic 搜索 1 credit/次
    "querit": 1000,    # 1,000 次/月，仅搜索；正文抽取需另订套餐
    "serper": 2500,
    "search1api": 0,
}

# 以美元计的免费信用（这些 provider 按金额而不是次数结算）
FREE_CREDIT_USD: Dict[str, float] = {"exa": 10.0}


def has_quota(provider: str, spent: Optional[Dict[str, int]] = None,
              spent_usd: Optional[Dict[str, float]] = None,
              warn_at: float = 0.9) -> bool:
    """本月还有没有免费额度。留 10% 余量，别把最后一格烧在无关搜索上。"""
    spent = spent or {}
    spent_usd = spent_usd or {}

    credit = FREE_CREDIT_USD.get(provider)
    if credit:
        return spent_usd.get(provider, 0.0) < credit * warn_at

    limit = FREE_TIER.get(provider, 0)
    if limit <= 0:
        return False
    return spent.get(provider, 0) < limit * warn_at


def remaining_text(provider: str, spent: Optional[Dict[str, int]] = None,
                   spent_usd: Optional[Dict[str, float]] = None) -> str:
    """人话版的剩余额度"""
    spent = spent or {}
    spent_usd = spent_usd or {}
    credit = FREE_CREDIT_USD.get(provider)
    if credit:
        used = spent_usd.get(provider, 0.0)
        return f"${credit - used:.2f}/${credit:.0f}"
    limit = FREE_TIER.get(provider, 0)
    if limit <= 0:
        return "无免费额度"
    return f"{limit - spent.get(provider, 0)}/{limit}"
