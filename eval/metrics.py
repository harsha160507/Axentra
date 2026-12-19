"""Metrics with Wilson 95% intervals; cells under 30 units are counts, not rates (B8.1, B8.2). Phase 6."""
from __future__ import annotations

MIN_UNITS_FOR_RATE = 30
MINUTES_PER_REVIEW = 12

METRICS = (
    "precision_freeze", "ring_detection_rate", "account_recall", "false_positive_rate",
    "genuine_touched_per_10k", "time_to_catch_hours", "money_not_recovered_per_1k",
    "victims_still_paying", "analyst_hours_saved", "baseline_gap",
)
TARGETS = {
    "precision_freeze": (">=", 0.85),
    "ring_detection_rate": (">=", 0.70),
    "account_recall": (">=", 0.70),
    "false_positive_rate": ("<=", 0.01),
    "genuine_touched_per_10k": ("<=", 20),
    "baseline_gap": (">", 0.0),
}


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Wilson score interval for k successes in n trials."""
    raise NotImplementedError("phase 6: metrics")


def rate_or_count(k: int, n: int) -> dict:
    """n >= 30: {"kind": "rate", "rate", "lo", "hi", "k", "n"}; else {"kind": "count", "k", "n"}."""
    raise NotImplementedError("phase 6: metrics")


def alerts_at_budget(daily_scores, k: int):
    """Top-k accounts per scoring_date by score (the alert budget K comparison, B8.4)."""
    raise NotImplementedError("phase 6: metrics")


def metric_table(tables, scores, rings, baseline_scores):
    """DataFrame metric, value, lo, hi, target, met. Test months only."""
    raise NotImplementedError("phase 6: metrics")
