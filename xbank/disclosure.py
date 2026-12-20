"""Disclosure budget sweep (B5.2). Phase 4. Never cut.

For each share threshold: % of all customers whose band crossed the boundary (counterparty tokens
carry no fields and are not counted), ring detection rate after the join (B8.1: share of planted
rings active in the test months with at least one member at freeze or escalate), and false
positives added (honest accounts the join lifts into freeze/escalate). Ground truth is read only here.
"""
from __future__ import annotations

import pandas as pd

from core.score import ACTION_BANDS

THRESHOLDS = (0.9, 0.8, 0.7, 0.6, 0.5, 0.4, 0.3, 0.2, 0.1)
CURVE_COLUMNS = ("threshold", "pct_customers_disclosed", "ring_detection_rate", "false_positives_added")
CURVE_CSV = "disclosure_curve.csv"
CURVE_PNG = "disclosure_curve.png"


def active_rings(rings) -> list:
    """Planted rings still active in the test months (a ring that ended before 1 May cannot be caught there)."""
    from core.links import TEST_START
    return sorted(rings.loc[rings.last_active_ts >= TEST_START, "ring_id"])


def _detection(js: pd.DataFrame, accounts, rings, col: str) -> float:
    act = active_rings(rings)
    m = accounts.loc[accounts.ring_id.isin(act), ["account_id", "ring_id"]]
    band = js.set_index("account_id")[col]
    hit = m.assign(a=m.account_id.map(band).isin(ACTION_BANDS)).groupby("ring_id").a.any()
    return float(hit.reindex(act, fill_value=False).mean()) if act else 0.0


def curve_row(js: pd.DataFrame, accounts, rings, threshold: float) -> dict:
    honest = ~js.account_id.map(accounts.set_index("account_id").is_mule).fillna(False).astype(bool)
    added = js.band_joined.isin(ACTION_BANDS) & ~js.band_alone.isin(ACTION_BANDS) & honest
    return {"threshold": threshold, "pct_customers_disclosed": round(100.0 * float(js.disclosed.mean()), 4),
            "ring_detection_rate": round(_detection(js, accounts, rings, "band_joined"), 4),
            "false_positives_added": int(added.sum())}


def sweep_with_context(ctx, accounts, rings, thresholds=THRESHOLDS, passports=None, min_strength=None) -> pd.DataFrame:
    from xbank.join import XBANK_LINK_MIN, score_with_context
    ms = XBANK_LINK_MIN if min_strength is None else min_strength
    rows = [curve_row(score_with_context(ctx, t, passports, ms), accounts, rings, t) for t in thresholds]
    return pd.DataFrame(rows, columns=list(CURVE_COLUMNS))


def sweep(tables, features, scores, links, key: bytes, thresholds=THRESHOLDS, passports=None):
    """DataFrame with CURVE_COLUMNS, one row per threshold."""
    from xbank.join import build_context
    ctx = build_context(tables, scores, links, key)
    return sweep_with_context(ctx, tables["accounts"], tables["rings"], thresholds, passports)


def alone_rate(ctx, accounts, rings) -> float:
    """Ring detection rate with no join (each bank on its own scores)."""
    js = ctx.own.rename(columns={"band": "band_alone"})
    return _detection(js, accounts, rings, "band_alone")


def operating_point(curve) -> pd.Series:
    """The least disclosure that reaches the curve's best ring detection rate (ties: fewer false positives)."""
    best = curve.ring_detection_rate.max()
    top = curve[curve.ring_detection_rate >= best - 1e-9]
    return top.sort_values(["pct_customers_disclosed", "false_positives_added"]).iloc[0]


def headline(curve, alone: float | None = None) -> str:
    """'we catch X% of rings while sharing Y% of customers' at the chosen operating point.

    With `alone` (ring detection with no join) the sentence says whether the join beats each bank alone,
    so a flat curve is never read as a gain from sharing.
    """
    op = operating_point(curve)
    text = (f"we catch {100 * op.ring_detection_rate:.1f}% of rings while sharing "
            f"{op.pct_customers_disclosed:.1f}% of customers (share threshold {op.threshold:g}, "
            f"{int(op.false_positives_added)} honest accounts added to freeze+ by the join)")
    if alone is not None:
        gain = 100 * (op.ring_detection_rate - alone)
        text += (" - the same as each bank alone" if abs(gain) < 0.05
                 else f" - {gain:+.1f} points over each bank alone ({100 * alone:.1f}%)")
    return text


def plot(curve, out_png, alone: float | None = None, loose=None) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    op = operating_point(curve)
    fig, ax = plt.subplots(figsize=(7, 4.5), dpi=130)
    ax.plot(curve.pct_customers_disclosed, 100 * curve.ring_detection_rate, marker="o", color="#2a6fdb",
            label="joined (share threshold per point)")
    for r in curve.itertuples(index=False):
        fp = f" (+{r.false_positives_added})" if r.false_positives_added else ""
        ax.annotate(f"{r.threshold:g}{fp}", (r.pct_customers_disclosed, 100 * r.ring_detection_rate),
                    textcoords="offset points", xytext=(0, -13), ha="center", fontsize=7, color="#2a6fdb",
                    annotation_clip=False)
    if loose is not None:
        ax.plot(loose.pct_customers_disclosed, 100 * loose.ring_detection_rate, marker="s", color="#c92a2a",
                alpha=0.7, linestyle=":", label="loose evidence (labels: honest accounts frozen)")
        for r in loose.itertuples(index=False):
            ax.annotate(f"+{r.false_positives_added}", (r.pct_customers_disclosed, 100 * r.ring_detection_rate),
                        textcoords="offset points", xytext=(0, 6), ha="center", fontsize=7, color="#c92a2a",
                        annotation_clip=False)
    if alone is not None:
        ax.axhline(100 * alone, color="#999", linestyle="--", linewidth=1, label=f"each bank alone ({100 * alone:.1f}%)")
    ax.scatter([op.pct_customers_disclosed], [100 * op.ring_detection_rate], s=120, facecolors="none",
               edgecolors="#d9480f", linewidths=2, zorder=5, label="operating point")
    ax.set_xlabel("% of customers disclosed (band crosses the boundary)")
    ax.set_ylabel("ring detection rate (%)")
    ax.set_title("Disclosure budget: rings caught vs customers shared\n"
                 "labels: share threshold (+honest accounts frozen by the join)", fontsize=10)
    ax.margins(x=0.08, y=0.35)
    ax.grid(alpha=0.3)
    ax.legend(loc="center right", fontsize=8)
    fig.tight_layout()
    fig.savefig(out_png)
    plt.close(fig)
