"""Metrics with Wilson 95% intervals; cells under 30 units are counts, not rates (B8.1, B8.2). Phase 6."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

MIN_UNITS_FOR_RATE = 30
MINUTES_PER_REVIEW = 12
Z95 = 1.959963984540054    # exact normal 97.5% quantile (what statsmodels uses)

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


def wilson(k: int, n: int, z: float = Z95) -> tuple[float, float]:
    """Wilson score interval for k successes in n trials."""
    if n <= 0:
        return (0.0, 1.0)
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, centre - half), min(1.0, centre + half))


def rate_or_count(k: int, n: int) -> dict:
    """n >= 30: {"kind": "rate", "rate", "lo", "hi", "k", "n"}; else {"kind": "count", "k", "n"}."""
    k, n = int(k), int(n)
    if n < MIN_UNITS_FOR_RATE:
        return {"kind": "count", "k": k, "n": n}
    lo, hi = wilson(k, n)
    return {"kind": "rate", "rate": k / n, "lo": lo, "hi": hi, "k": k, "n": n}


def alerts_at_budget(daily_scores, k: int):
    """Top-k accounts per scoring_date by score (the alert budget K comparison, B8.4).

    `daily_scores`: account_id, scoring_date, score. Ties keep the first row (stable sort)."""
    d = daily_scores.sort_values(["scoring_date", "score"], ascending=[True, False], kind="mergesort")
    return d.groupby("scoring_date", sort=True).head(k).reset_index(drop=True)


def new_alerts_at_budget(daily_scores, k: int):
    """Each day, the top-k accounts not alerted on an earlier day (an analyst queue of K new alerts/day).

    Returns account_id, scoring_date (the day the account was first alerted), score."""
    d = daily_scores.sort_values(["scoring_date", "score"], ascending=[True, False], kind="mergesort")
    seen: set = set()
    rows = []
    for date, g in d.groupby("scoring_date", sort=True):
        g = g[~g.account_id.isin(seen)].head(k)
        seen.update(g.account_id)
        rows.append(g)
    return pd.concat(rows, ignore_index=True) if rows else d.iloc[:0]


def metric_table(tables, scores, rings, baseline_scores):
    """DataFrame metric, value, lo, hi, target, met. Test months only."""
    raise NotImplementedError("phase 6: metrics")
