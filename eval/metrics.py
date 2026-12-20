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

# Hold rule (added 20 Dec 2026 after the first evaluation, see README Limitations): a band counts on a
# day only if the account held it on HOLD_DAYS consecutive daily scoring dates ("a hold needs evidence
# that lasts"), and freeze/escalate count only for members of a found ring with ring score >= RING_GATE
# (the freeze cut); other freeze+ accounts stay single-account monitor alerts ("a hold needs a ring").
HOLD_DAYS = 3
RING_GATE = 0.60
_RANK = {"clear": 0, "monitor": 1, "freeze": 2, "escalate": 3}
_BAND = {v: k for k, v in _RANK.items()}


def held_bands(scores, ring_score=None, days: int = HOLD_DAYS, gate: float = RING_GATE):
    """Daily scores with `band` replaced by the held band: the lowest band over the last `days`
    scoring dates of that account (first days-1 dates: clear), then freeze+ demoted to monitor
    unless `ring_score` (account_id -> best found-ring score) is >= gate. ring_score None = no gate."""
    s = scores.sort_values(["account_id", "scoring_date"]).copy()
    r = s.band.map(_RANK)
    if days > 1:
        r = r.groupby(s.account_id).transform(lambda x: x.rolling(days, min_periods=days).min()).fillna(0)
    r = r.astype(int)
    if ring_score is not None:
        ok = s.account_id.map(ring_score).fillna(0).to_numpy() >= gate
        r = r.where(~((r >= 2) & ~ok), 1)
    s["band"] = r.map(_BAND)
    return s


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


ALERT_BUDGET_K = 40


def _met(metric: str, value) -> object:
    if metric not in TARGETS or value is None or value != value:
        return ""
    op, t = TARGETS[metric]
    return bool(value >= t) if op == ">=" else bool(value <= t) if op == "<=" else bool(value > t)


def _ring_catch(scores, accounts, ring_ids):
    """ring_id -> first scoring date with a member at freeze+ (NaT if never)."""
    from core.score import ACTION_BANDS
    first = scores[scores.band.isin(ACTION_BANDS)].groupby("account_id").scoring_date.min()
    m = accounts.loc[accounts.ring_id.isin(ring_ids), ["account_id", "ring_id"]]
    return m.assign(t=m.account_id.map(first)).groupby("ring_id").t.min().reindex(ring_ids)


def _budget_ring_rate(alerts, accounts, ring_ids) -> tuple[int, int]:
    hit = accounts.loc[accounts.ring_id.isin(ring_ids) & accounts.account_id.isin(alerts.account_id), "ring_id"]
    return int(hit.nunique()), len(ring_ids)


def metric_table(tables, scores, rings, baseline_scores, rings_found=None, k: int = ALERT_BUDGET_K,
                 ring_stats=None, hold: bool = True):
    """DataFrame metric, value, lo, hi, target, met. Test months only.

    `scores`: daily account scores (account_id, scoring_date, p_mule, band); `baseline_scores`:
    account_id, scoring_date, p_baseline; `rings_found` (optional): the P3 rings, for analyst hours.
    The frame's attrs carry `detail` (counts and the budget comparison) for the summary.
    `hold` applies `held_bands` (ring gate only when `rings_found` and `ring_stats` are given); the
    first-evaluation numbers (any single day, no gate) go to detail["any_day"] for the side by side.
    The baseline gap uses the raw daily score queue either way."""
    from core.links import TEST_START
    from core.score import ACTION_BANDS
    from xbank.disclosure import active_rings
    acc, tx = tables["accounts"], tables["transactions"]
    end = pd.Timestamp("2026-07-01")
    s = scores[scores.scoring_date >= TEST_START]
    raw = s
    if hold:
        rscore = None
        if rings_found is not None and ring_stats is not None and len(rings_found):
            rscore = rings_found.merge(ring_stats[["ring_id", "ring_score"]], on="ring_id") \
                .groupby("account_id").ring_score.max()
        s = held_bands(s, rscore)
    mule = acc.set_index("account_id").is_mule.astype(bool)
    if hold:   # strongest held band on any day (the held band need not peak on the top-score day)
        top = s.band.map(_RANK).groupby(s.account_id).max().map(_BAND)
    else:
        top = s.loc[s.groupby("account_id").p_mule.idxmax()].set_index("account_id").band
    actioned = top.index[top.isin(ACTION_BANDS)]
    act = active_rings(rings)
    members = acc.loc[acc.ring_id.isin(act), "account_id"]
    legit = mule.index[~mule]
    rows, detail = [], {}

    def add(metric, value, lo=np.nan, hi=np.nan):
        tgt = TARGETS.get(metric)
        rows.append({"metric": metric, "value": value, "lo": lo, "hi": hi,
                     "target": f"{tgt[0]} {tgt[1]}" if tgt else "reported", "met": _met(metric, value)})

    kp = int(mule.reindex(actioned).sum()); n = len(actioned)
    add("precision_freeze", kp / n if n else np.nan, *wilson(kp, n))
    catch = _ring_catch(s, acc, act)
    kr = int(catch.notna().sum())
    add("ring_detection_rate", kr / len(act), *wilson(kr, len(act)))
    ka = int(members.isin(actioned).sum())
    add("account_recall", ka / len(members), *wilson(ka, len(members)))
    kf = int(top.reindex(legit).isin(("monitor",) + tuple(ACTION_BANDS)).sum())
    add("false_positive_rate", kf / len(legit), *wilson(kf, len(legit)))
    kg = int(top.reindex(legit).isin(ACTION_BANDS).sum())
    honest_act = top.reindex(legit)[top.reindex(legit).isin(ACTION_BANDS)].index
    arch = acc.set_index("account_id").archetype.reindex(honest_act).value_counts()
    detail.update(honest_actioned=int(len(honest_act)), honest_actioned_by_archetype={k: int(n) for k, n in arch.items()})
    add("genuine_touched_per_10k", 1e4 * kg / len(legit))

    # time to catch + money still reachable then, rings that started in the test months
    r = rings.set_index("ring_id")
    first_in = pd.to_datetime(r.first_inflow_ts.reindex(act))
    new = catch.notna() & (first_in >= TEST_START)
    h_all = (catch[new] - first_in[new]).dt.total_seconds() / 3600
    hours = h_all[h_all >= 0]                       # flagged before the first inflow: counted apart
    detail["rings_caught_before_inflow"] = int((h_all < 0).sum())
    add("time_to_catch_hours", float(hours.median()) if len(hours) else np.nan)
    ring_of = acc.set_index("account_id").ring_id
    # ring flow only (rings.txn_ids): members' everyday income and spending are not mule money
    flow_ids = set().union(*[set(x) for x in r.txn_ids.reindex(act).dropna()]) if "txn_ids" in r else None
    if flow_ids is None:
        import warnings
        warnings.warn("rings has no txn_ids: money figures fall back to all member flows (overstated)")
    rtx = tx if flow_ids is None else tx[tx.txn_id.isin(flow_ids)]
    t_in = rtx[rtx.dst_account.isin(members)].assign(ring=lambda d: d.dst_account.map(ring_of))
    t_out = rtx[rtx.src_account.isin(members)].assign(ring=lambda d: d.src_account.map(ring_of))
    t_out = t_out[t_out.dst_account.map(ring_of) != t_out.ring]          # leaves the ring
    t_in = t_in[t_in.src_account.map(ring_of) != t_in.ring]              # enters the ring
    stop = catch.fillna(end)
    reach = []
    for rid in hours.index:
        c = catch[rid]
        reach.append(t_in.loc[(t_in.ring == rid) & (t_in.ts < c), "amount"].sum()
                     - t_out.loc[(t_out.ring == rid) & (t_out.ts < c), "amount"].sum())
    detail["money_reachable_at_catch_median"] = float(np.median(np.maximum(reach, 0))) if reach else np.nan
    detail["rings_timed"] = int(len(hours))

    # money not recovered: outflow from missed or late rings, first inflow -> catch (or window end)
    lost = t_out.assign(stop=t_out.ring.map(stop), start=t_out.ring.map(first_in))
    lost = lost[(lost.ts >= lost.start) & (lost.ts < lost.stop)]
    add("money_not_recovered_per_1k", float(lost.amount.sum()) / (len(acc) / 1000.0))
    v = tables.get("victims")
    still = int(v.loc[v.ring_id.isin(catch.index[catch.isna()]) & v.still_paying.astype(bool)].shape[0]) if v is not None else np.nan
    add("victims_still_paying", still)

    # analyst hours: one alert per actioned account before, one case per found ring after
    before = len(actioned)
    if rings_found is not None and len(rings_found):
        # one case per found ring with a member actioned in the test months, plus actioned accounts in no ring
        in_ring = set(rings_found.account_id)
        live = rings_found.loc[rings_found.account_id.isin(actioned), "ring_id"].nunique()
        after = int(live) + int((~pd.Index(actioned).isin(in_ring)).sum())
    else:
        after = before
    add("analyst_hours_saved", (before - after) * MINUTES_PER_REVIEW / 60.0)
    detail.update(alerts_before=before, cases_after=after)

    # baseline gap at the same alert budget: K new alerts per day, ring detection over active rings
    ours = new_alerts_at_budget(raw.rename(columns={"p_mule": "score"})[["account_id", "scoring_date", "score"]], k)
    b = baseline_scores[baseline_scores.scoring_date >= TEST_START].rename(columns={"p_baseline": "score"})
    theirs = new_alerts_at_budget(b[["account_id", "scoring_date", "score"]], k)
    ko, n_r = _budget_ring_rate(ours, acc, act)
    kb, _ = _budget_ring_rate(theirs, acc, act)
    add("baseline_gap", (ko - kb) / n_r)
    po = float(mule.reindex(ours.account_id).mean()); pb = float(mule.reindex(theirs.account_id).mean())
    detail.update(budget_k=k, ours_rings=ko, baseline_rings=kb, n_rings=n_r, ours_alert_precision=po,
                  baseline_alert_precision=pb, ours_alerts=len(ours), baseline_alerts=len(theirs))
    # secondary: same freeze threshold
    bt = b.groupby("account_id").score.max()
    kb2 = int(acc.loc[acc.ring_id.isin(act) & acc.account_id.map(bt).ge(0.60), "ring_id"].nunique())
    detail.update(baseline_rings_at_freeze=kb2, ours_rings_at_freeze=kr,
                  baseline_flagged_at_freeze=int((bt >= 0.60).sum()), ours_flagged_at_freeze=n)
    if hold:
        old = metric_table(tables, scores, rings, baseline_scores, rings_found, k, hold=False)
        detail["any_day"] = {m: float(v) for m, v in old.set_index("metric").value.items()}
        detail.update(hold_days=HOLD_DAYS, ring_gate=RING_GATE if rscore is not None else None)
    out = pd.DataFrame(rows)
    out.attrs["detail"] = detail
    return out
