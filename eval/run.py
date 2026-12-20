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


def _lakh(rs: float) -> str:
    return f"Rs {rs / 1e5:,.1f} lakh"


def targets_not_met(metrics: pd.DataFrame) -> list[str]:
    """Plain sentences for every metric that misses its target, with the cause in one line."""
    d = metrics.attrs.get("detail", {})
    v = metrics.set_index("metric")
    miss = v.index[v.met.astype(str) == "False"]
    if len(miss) == 0:
        return ["All metric targets are met."]
    hb = d.get("honest_actioned_by_archetype", {})
    mix = ", ".join(f"{k} {n:,}" for k, n in list(hb.items())[:4])
    cause = {
        "precision_freeze": "an account counts as actioned if it reaches freeze+ on **any one** of 61 daily scoring "
                            f"dates; {d.get('honest_actioned', 0):,} honest accounts do so at least once ({mix})",
        "false_positive_rate": "the monitor cut (0.30) is a watchlist: honest accounts holding >= 0.30 for 3 days in a row (the hold rule stops the freeze side, not the watchlist; only a ~14-day monitor hold reached 1%, which would be fitting)",
        "genuine_touched_per_10k": "same cause as precision: honest lookalikes reaching freeze+ on a single day",
        "ring_detection_rate": "rings with no member at freeze+ on any test day",
        "account_recall": "mule accounts never at freeze+ in the test months",
        "baseline_gap": "the baseline reaches as many rings at the same alert budget",
    }
    out = ["**Targets not met** (stated plainly; the hold rule below was added after the first evaluation):", ""]
    for k in miss:
        r = v.loc[k]
        val = (f"{r.value:,.0f} per 10k" if k == "genuine_touched_per_10k"
               else f"{100 * r.value:.1f}%" if k != "baseline_gap" else f"{100 * r.value:+.1f} points")
        out.append(f"- `{k}` = {val} vs target {r.target}: {cause.get(k, '')}.")
    out += ["", "Ring detection, account recall and the baseline gap are where the system is meant to win; "
            "the hold rule (3 consecutive days, freeze only inside a found ring) bought precision and genuine-touched "
            "at the cost of some recall; see the side by side below."]
    return out


def summary_text(metrics: pd.DataFrame, cross: pd.DataFrame, attacker_md: str) -> str:
    d = metrics.attrs.get("detail", {})
    L = ["# P6: evaluation (B8), test months (1 May-30 Jun)", "", *targets_not_met(metrics), "", "## Metric table", "",
         "| metric | value | 95% interval | target | met |", "|---|---|---|---|---|"]
    rate = {"precision_freeze", "ring_detection_rate", "account_recall", "false_positive_rate", "baseline_gap"}
    for r in metrics.to_dict("records"):
        p = r["metric"] in rate
        iv = f"{_fmt(r['lo'], p)}-{_fmt(r['hi'], p)}" if r["lo"] == r["lo"] else ""
        val = _fmt(r["value"], p)
        if r["metric"] == "money_not_recovered_per_1k":
            val = f"{_lakh(r['value'])} per 1,000 accounts"
        elif r["metric"] == "time_to_catch_hours":
            val = f"{r['value']:.1f} h (n = {d.get('rings_timed', '?')} rings)"
        elif r["metric"] == "analyst_hours_saved":
            val = f"{r['value']:,.1f} h"
        elif r["metric"] == "genuine_touched_per_10k":
            val = f"{r['value']:,.0f}"
        L.append(f"| {r['metric']} | {val} | {iv} | {r['target']} | {r['met']} |")
    if d:
        L += ["", f"- Baseline at the same alert budget (K = {d['budget_k']} new alerts/day, 61 days): ours reaches "
              f"{d['ours_rings']}/{d['n_rings']} active rings, the baseline {d['baseline_rings']}/{d['n_rings']}; "
              f"alert precision ours {d['ours_alert_precision']:.3f} vs baseline {d['baseline_alert_precision']:.3f}.",
              f"- Same freeze threshold (0.60, secondary): ours {d['ours_rings_at_freeze']} rings with "
              f"{d['ours_flagged_at_freeze']:,} accounts flagged; baseline {d['baseline_rings_at_freeze']} rings with "
              f"{d['baseline_flagged_at_freeze']:,} accounts flagged.",
              f"- Time to catch over {d['rings_timed']} rings that started in May-Jun and were caught after their "
              f"first inflow (daily scores; {d.get('rings_caught_before_inflow', 0)} more were already at freeze+ "
              f"before it, counted apart); median money still reachable at catch (inflow - outflow of the ring) "
              f"Rs {d['money_reachable_at_catch_median']:,.0f}.",
              f"- Analyst load: {d['alerts_before']:,} account alerts -> {d['cases_after']:,} cases "
              "(one per found ring with an actioned member + actioned accounts outside rings), 12 min per review."]
    if d.get("any_day"):
        old = d["any_day"]
        gate = f" and freeze+ only inside a found ring with ring score >= {d['ring_gate']:.2f}" if d.get("ring_gate") else ""
        L += ["", "## Hold rule: first evaluation vs now", "",
              f"**Added on 20 Dec after the first evaluation had been seen** (not chosen in months 1-4): a band counts "
              f"only after {d['hold_days']} consecutive daily scoring dates at it{gate}; other freeze+ accounts stay "
              "monitor alerts. Chosen on principle (a hold needs evidence that lasts and a ring), not by sweeping "
              "N or cut-offs to the targets. False positive rate is still missed.", "",
              "| metric | first evaluation (any single day) | with hold rule | target |", "|---|---|---|---|"]
        for r in metrics.to_dict("records"):
            if r["metric"] in old and r["metric"] != "baseline_gap":
                p = r["metric"] in rate
                L.append(f"| {r['metric']} | {_fmt(old[r['metric']], p)} | {_fmt(r['value'], p)} | {r['target']} |")
    L += ["", "## Cross-bank table (B8.5)", "", "| row | ring detection | 95% interval | precision | "
          "honest accounts added | % customers disclosed |", "|---|---|---|---|---|---|"]
    cnt = cross.attrs.get("counts", {})
    for r in cross.to_dict("records"):
        k, n = cnt.get(r["row"], ("", ""))
        L.append(f"| {r['row']} | {_fmt(r['ring_detection_rate'], True)} ({k}/{n}) | "
                 f"{_fmt(r['lo'], True)}-{_fmt(r['hi'], True)} | {r['precision']:.3f} | "
                 f"{r['false_positives_added']} | {r['pct_customers_disclosed']:.1f} |")
    L += ["", "- A bank alone: denominator = active rings with a member in that bank; detected when one of its own "
          "members is at freeze+ on its own scores. It shares nothing, so 0 honest accounts added and 0% disclosed "
          "by definition.",
          "- **Passports changed no outcome on this data**: the links they down-weight (x0.4) are not the ones that "
          "lift any account across the 0.55 strong-link rule, so off and on are identical (also on the P4 curve).",
          "- The joined row reaches the same rings as the two banks' own scores combined: the join adds the "
          "cross-bank evidence and the whole-ring view, not extra rings under the B8.1 metric.", "", attacker_md.replace("# P6: attacker table", "## Attacker table")]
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
    rs = DATA_DIR / "ring_stats.parquet"
    metrics = M.metric_table(tables, scores, tables["rings"], base, pd.read_parquet(rf) if rf.exists() else None,
                             ring_stats=pd.read_parquet(rs) if rs.exists() else None)
    metrics.to_csv(RESULTS_DIR / "metrics.csv", index=False)
    print(f"[eval] metric table ({time.perf_counter() - t0:.0f}s)")

    hub = (js_off.set_index("account_id").band_joined, js_on.set_index("account_id").band_joined)
    table = AT.attacker_table(tables, hub_bands=hub)
    AT.write(table)
    (RESULTS_DIR / SUMMARY).write_text(summary_text(metrics, cross, AT.summary_text(table)), encoding="utf-8")
    print(f"[eval] done ({time.perf_counter() - t0:.0f}s) -> results/{SUMMARY}")


if __name__ == "__main__":
    main()
