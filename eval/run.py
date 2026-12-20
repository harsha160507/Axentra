"""P6 step: cross-bank table, attacker table, metric table, summary (`python tasks.py eval`)."""
from __future__ import annotations

import time
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR, RESULTS_DIR = ROOT / "data", ROOT / "results"
SUMMARY = "p6_eval_summary.md"


def _fmt(v, pct=False):
    if v is None or (isinstance(v, float) and v != v):
        return ""
    if pct:
        return f"{100 * v:.1f}%"
    return f"{v:,.4g}" if isinstance(v, float) else f"{v:,}"


def summary_text(metrics: pd.DataFrame, cross: pd.DataFrame, attacker_md: str) -> str:
    d = metrics.attrs.get("detail", {})
    L = ["# P6: evaluation (B8), test months (1 May-30 Jun)", "", "## Metric table", "",
         "| metric | value | 95% interval | target | met |", "|---|---|---|---|---|"]
    rate = {"precision_freeze", "ring_detection_rate", "account_recall", "false_positive_rate", "baseline_gap"}
    for r in metrics.to_dict("records"):
        p = r["metric"] in rate
        iv = f"{_fmt(r['lo'], p)}-{_fmt(r['hi'], p)}" if r["lo"] == r["lo"] else ""
        L.append(f"| {r['metric']} | {_fmt(r['value'], p)} | {iv} | {r['target']} | {r['met']} |")
    if d:
        L += ["", f"- Baseline at the same alert budget (K = {d['budget_k']} new alerts/day, 61 days): ours reaches "
              f"{d['ours_rings']}/{d['n_rings']} active rings, the baseline {d['baseline_rings']}/{d['n_rings']}; "
              f"alert precision ours {d['ours_alert_precision']:.3f} vs baseline {d['baseline_alert_precision']:.3f}.",
              f"- Same freeze threshold (0.60, secondary): ours {d['ours_rings_at_freeze']} rings with "
              f"{d['ours_flagged_at_freeze']:,} accounts flagged; baseline {d['baseline_rings_at_freeze']} rings with "
              f"{d['baseline_flagged_at_freeze']:,} accounts flagged.",
              f"- Time to catch over {d['rings_timed']} rings that started in May-Jun; median money still reachable "
              f"at catch (inflow - outflow of the ring) Rs {d['money_reachable_at_catch_median']:,.0f}.",
              f"- Analyst load: {d['alerts_before']:,} account alerts -> {d['cases_after']:,} cases "
              "(one per found ring + accounts outside rings), 12 min per review."]
    L += ["", "## Cross-bank table (B8.5)", "", "| row | ring detection | 95% interval | precision | "
          "honest accounts added | % customers disclosed |", "|---|---|---|---|---|---|"]
    cnt = cross.attrs.get("counts", {})
    for r in cross.to_dict("records"):
        k, n = cnt.get(r["row"], ("", ""))
        L.append(f"| {r['row']} | {_fmt(r['ring_detection_rate'], True)} ({k}/{n}) | "
                 f"{_fmt(r['lo'], True)}-{_fmt(r['hi'], True)} | {r['precision']:.3f} | "
                 f"{r['false_positives_added']} | {r['pct_customers_disclosed']:.1f} |")
    L += ["", "A bank alone: denominator = active rings with a member in that bank; detected when one of its own "
          "members is at freeze+ on its own scores.", "", attacker_md.replace("# P6: attacker table", "## Attacker table")]
    return "\n".join(L) + "\n"


def main() -> None:
    from eval import attacker_table as AT
    from eval import crossbank_table as CT
    from eval import metrics as M
    from eval.baseline import baseline_scores
    from gen.generator import read_tables
    from xbank.join import _key
    t0 = time.perf_counter()
    tables = read_tables(DATA_DIR)
    scores = pd.read_parquet(DATA_DIR / "scores.parquet", columns=["account_id", "scoring_date", "p_mule", "band"])
    links = pd.read_parquet(DATA_DIR / "link_edges.parquet")
    links["evidence"] = links.evidence.map(list)
    jt = {**tables, "reasons": pd.read_parquet(DATA_DIR / "reasons.parquet"),
          "money_edges": pd.read_parquet(DATA_DIR / "money_edges.parquet")}
    pp = DATA_DIR / "passports.parquet"
    passports = pd.read_parquet(pp) if pp.exists() else None
    js_off, js_on = CT.joined_pair(jt, scores, links, _key(), passports)
    cross = CT.table_from_joined(js_off, js_on, tables["accounts"], tables["rings"])
    RESULTS_DIR.mkdir(exist_ok=True)
    cross.to_csv(RESULTS_DIR / CT.CSV, index=False)
    print(f"[eval] cross-bank table ({time.perf_counter() - t0:.0f}s)")

    base = baseline_scores(tables)
    rf = DATA_DIR / "rings_found.parquet"
    metrics = M.metric_table(tables, scores, tables["rings"], base, pd.read_parquet(rf) if rf.exists() else None)
    metrics.to_csv(RESULTS_DIR / "metrics.csv", index=False)
    print(f"[eval] metric table ({time.perf_counter() - t0:.0f}s)")

    hub = (js_off.set_index("account_id").band_joined, js_on.set_index("account_id").band_joined)
    table = AT.attacker_table(tables, hub_bands=hub)
    AT.write(table)
    (RESULTS_DIR / SUMMARY).write_text(summary_text(metrics, cross, AT.summary_text(table)), encoding="utf-8")
    print(f"[eval] done ({time.perf_counter() - t0:.0f}s) -> results/{SUMMARY}")


if __name__ == "__main__":
    main()
