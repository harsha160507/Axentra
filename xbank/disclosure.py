"""Disclosure budget sweep (B5.2). Phase 4. Never cut."""
from __future__ import annotations

THRESHOLDS = (0.9, 0.8, 0.7, 0.6, 0.5, 0.4, 0.3, 0.2, 0.1)
CURVE_COLUMNS = ("threshold", "pct_customers_disclosed", "ring_detection_rate", "false_positives_added")
CURVE_CSV = "disclosure_curve.csv"
CURVE_PNG = "disclosure_curve.png"


def sweep(tables, features, scores, links, key: bytes, thresholds=THRESHOLDS):
    """DataFrame with CURVE_COLUMNS, one row per threshold."""
    raise NotImplementedError("phase 4: disclosure")


def headline(curve) -> str:
    """'we catch X% of rings while sharing Y% of customers' at the chosen operating point."""
    raise NotImplementedError("phase 4: disclosure")


def plot(curve, out_png) -> None:
    raise NotImplementedError("phase 4: disclosure")
