"""Attacker table: detection per evasion scenario (B8.3). Phase 6. Never cut.

Every scenario world (gen.attacker.apply_scenario: same victims and amounts, new structure) goes
through the same procedure: features on EVAL_DATES (every 4 days of the test months) and the P2
model as trained (data/model_lgbm.txt, not retrained: the attacker moves at test time). The plain
world goes through the same procedure, so rows compare like for like. Passthrough rows (size
buckets, held-out archetype) read the plain world's scores.

Units: rings eligible for the scenario and active in the test months (last_active_ts >= 1 May).
A ring is detected when any member is at freeze/escalate on any eval date. Merchant-hub rows count
lookalike merchant-hub accounts (archetype merchant_clique) put at freeze+ instead (lower is
better), on the joined bands at the P4 operating point with passports off / on.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

COLUMNS = ("scenario", "n_rings", "kind", "ring_detection_rate", "lo", "hi", "detected",
           "precision", "time_to_catch_hours", "n_timed", "caught_before_inflow", "unit")
RING_UNIT = "rings"
HUB_UNIT = "hub accounts at freeze+ (lower is better)"
CSV = "attacker_table.csv"
FRAMES_JSON = "attacker_frames.json"     # precomputed slider frames for the UI
EXTRA_CSV = "attacker_table_extra.csv"
SUMMARY = "p6_attacker_summary.md"

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR, RESULTS_DIR = ROOT / "data", ROOT / "results"
EVAL_DATES = pd.date_range("2026-05-01", "2026-06-30", freq="4D")
SEED = 20261219
HUB_ARCHETYPE = "merchant_clique"
SPEED_FRAMES = ("plain", "slow_days", "slow_weeks", "slow_months")
SIZE_FRAMES = ("size_3_5", "size_6_20", "size_50_100")
# the extra row decided for P6: the plain world scored without identity features
NO_IDENTITY_ROW = "plain_without_identity_features"
IDENTITY_FEATURES = ("account_age_days", "shared_fp_undeclared_pct", "cohort_size_pct")


def load_model():
    import lightgbm as lgb
    return lgb.Booster(model_file=str(DATA_DIR / "model_lgbm.txt"))


def rescore(world: dict, model, dates=EVAL_DATES, neutral: tuple = ()) -> pd.DataFrame:
    """account_id, scoring_date, p_mule, band for `world` on `dates` with the trained model.

    `neutral`: feature columns replaced by their median (an ablation, not a retrain)."""
    from core.features import build_features, feature_columns
    from core.score import bands_of
    f = build_features(world, dates)
    X = f[feature_columns()].copy()
    for c in neutral:
        X[c] = X[c].median()
    p = np.clip(model.predict(X), 0.0, 1.0)
    return pd.DataFrame({"account_id": f.account_id.to_numpy(), "scoring_date": f.scoring_date.to_numpy(),
                         "p_mule": p, "band": bands_of(p)})


def ring_outcomes(world: dict, scores: pd.DataFrame, ring_ids) -> pd.DataFrame:
    """Per ring: detected, first_catch (first eval date with a member at freeze+), first_inflow_ts."""
    from core.score import ACTION_BANDS
    acc, rings = world["accounts"], world["rings"].set_index("ring_id")
    act = scores[scores.band.isin(ACTION_BANDS)]
    first = act.groupby("account_id").scoring_date.min()
    m = acc.loc[acc.ring_id.isin(list(ring_ids)), ["account_id", "ring_id"]]
    catch = m.assign(t=m.account_id.map(first)).groupby("ring_id").t.min()
    out = pd.DataFrame({"ring_id": list(ring_ids)})
    out["first_catch"] = pd.to_datetime(out.ring_id.map(catch))
    out["detected"] = out.first_catch.notna()
    out["first_inflow_ts"] = pd.to_datetime(out.ring_id.map(rings.first_inflow_ts))
    return out


def precision(world: dict, scores: pd.DataFrame) -> float:
    """Actioned accounts (freeze+ on any eval date) that are mules / actioned accounts."""
    from core.score import ACTION_BANDS
    flagged = scores.loc[scores.band.isin(ACTION_BANDS), "account_id"].unique()
    if len(flagged) == 0:
        return float("nan")
    mule = world["accounts"].set_index("account_id").is_mule
    return float(mule.reindex(flagged).fillna(False).astype(bool).mean())


def catch_timing(outcomes: pd.DataFrame) -> tuple[float, int, int]:
    """(median hours first inflow -> first catch, rings timed, rings caught before their first inflow).

    Over detected rings that started in the test months. A catch on scoring date d uses transactions
    before d (midnight). Rings already at freeze+ before their first inflow (fresh members flagged on
    identity traces) are counted apart, not clamped to 0 hours. Resolution = the eval-date spacing."""
    from core.links import TEST_START
    d = outcomes[outcomes.detected & (outcomes.first_inflow_ts >= TEST_START)]
    if d.empty:
        return float("nan"), 0, 0
    h = (d.first_catch - d.first_inflow_ts).dt.total_seconds() / 3600.0
    after = h[h >= 0]
    med = round(float(np.median(after)), 1) if len(after) else float("nan")
    return med, int(len(after)), int((h < 0).sum())


def time_to_catch_hours(outcomes: pd.DataFrame) -> float:
    """Median hours from first inflow to first catch (rings caught after their first inflow)."""
    return catch_timing(outcomes)[0]


def _row(scenario: str, outcomes: pd.DataFrame, prec: float, count_only: bool = False) -> dict:
    from eval.metrics import rate_or_count
    k, n = int(outcomes.detected.sum()), len(outcomes)
    r = {"kind": "count", "k": k, "n": n} if count_only else rate_or_count(k, n)
    med, n_timed, before = catch_timing(outcomes)
    return {"scenario": scenario, "n_rings": n, "kind": r["kind"], "ring_detection_rate": r.get("rate", np.nan),
            "lo": r.get("lo", np.nan), "hi": r.get("hi", np.nan), "detected": k,
            "precision": round(prec, 4) if prec == prec else np.nan,
            "time_to_catch_hours": med, "n_timed": n_timed, "caught_before_inflow": before, "unit": RING_UNIT}


def active_eligible(world: dict, scenario: str) -> list:
    from core.links import TEST_START
    from gen.attacker import eligible
    r = world["rings"]
    keep = eligible(r, scenario).to_numpy() & (pd.to_datetime(r.last_active_ts) >= TEST_START).to_numpy()
    return sorted(r.loc[keep, "ring_id"])


def hub_row(scenario: str, tables: dict, bands: pd.Series) -> dict:
    """Merchant-hub lookalikes put at freeze+ (`bands`: account_id -> band). Lower is better."""
    from core.score import ACTION_BANDS
    from eval.metrics import rate_or_count
    hubs = tables["accounts"].loc[tables["accounts"].archetype == HUB_ARCHETYPE, "account_id"]
    k = int(bands.reindex(hubs).isin(ACTION_BANDS).sum())
    r = rate_or_count(k, len(hubs))
    return {"scenario": scenario, "n_rings": len(hubs), "kind": r["kind"], "ring_detection_rate": r.get("rate", np.nan),
            "lo": r.get("lo", np.nan), "hi": r.get("hi", np.nan), "detected": k, "precision": np.nan,
            "time_to_catch_hours": np.nan, "n_timed": 0, "caught_before_inflow": 0, "unit": HUB_UNIT}


def _strongest_bands(scores: pd.DataFrame) -> pd.Series:
    return scores.loc[scores.groupby("account_id").p_mule.idxmax()].set_index("account_id").band


def frames(rows: dict, outcomes: dict) -> dict:
    """Slider frames: per scenario its row plus the number of rings caught by each eval date."""
    def clean(r):
        return {k: (None if isinstance(v, float) and v != v else (v.item() if hasattr(v, "item") else v))
                for k, v in r.items()}

    def frame(sc):
        o = outcomes[sc]
        tl = [{"date": str(d.date()), "caught": int((o.detected & (o.first_catch <= d)).sum())} for d in EVAL_DATES]
        return {**clean(rows[sc]), "timeline": tl}
    return {"eval_dates": [str(d.date()) for d in EVAL_DATES],
            "speed": [frame(s) for s in SPEED_FRAMES], "size": [frame(s) for s in SIZE_FRAMES]}


def attacker_table(tables, seed: int = SEED, model=None, hub_bands=None, log=print):
    """Run gen.attacker.apply_scenario per SCENARIO, rescore, return a DataFrame with COLUMNS.

    `hub_bands` = (bands passports off, bands passports on), account_id -> band; default: the plain
    world's strongest-day bands for both. The frame's attrs carry `extra_rows` (no-identity
    ablation) and `frames` (slider data)."""
    from gen.attacker import COUNT_ONLY_SCENARIOS, PASSTHROUGH_SCENARIOS, SCENARIOS, apply_scenario
    model = model or load_model()
    t0 = time.perf_counter()
    plain = apply_scenario(tables, "plain", seed)
    plain_scores = rescore(plain, model)
    log(f"[attacker] plain world scored ({time.perf_counter() - t0:.0f}s)")
    if hub_bands is None:
        b = _strongest_bands(plain_scores)
        hub_bands = (b, b)
    rows, outs = {}, {}
    for sc in SCENARIOS:
        if sc.startswith("merchant_hub"):
            rows[sc] = hub_row(sc, tables, hub_bands[1] if sc.endswith("_on") else hub_bands[0])
            continue
        if sc == "plain" or sc in PASSTHROUGH_SCENARIOS:
            world, sc_scores = plain, plain_scores
        else:
            world = apply_scenario(tables, sc, seed)
            sc_scores = rescore(world, model)
        outs[sc] = ring_outcomes(world, sc_scores, active_eligible(world, sc))
        rows[sc] = _row(sc, outs[sc], precision(world, sc_scores), count_only=sc in COUNT_ONLY_SCENARIOS)
        log(f"[attacker] {sc}: {rows[sc]['detected']}/{rows[sc]['n_rings']} ({time.perf_counter() - t0:.0f}s)")
    table = pd.DataFrame([rows[s] for s in SCENARIOS], columns=list(COLUMNS))
    ni_scores = rescore(plain, model, neutral=IDENTITY_FEATURES)
    ni = _row(NO_IDENTITY_ROW, ring_outcomes(plain, ni_scores, active_eligible(plain, "plain")),
              precision(plain, ni_scores))
    table.attrs["extra_rows"] = [ni]
    table.attrs["frames"] = frames(rows, outs)
    return table


def summary_text(table: pd.DataFrame) -> str:
    def cell(r):
        if r["kind"] == "count":
            return f"{int(r['detected'])} of {int(r['n_rings'])} (count)"
        return (f"{100 * r['ring_detection_rate']:.1f}% [{100 * r['lo']:.1f}-{100 * r['hi']:.1f}] "
                f"({int(r['detected'])}/{int(r['n_rings'])})")
    step = int((EVAL_DATES[1] - EVAL_DATES[0]).days) if len(EVAL_DATES) > 1 else 0
    L = ["# P6: attacker table (B8.3)", "",
         f"Every world scored the same way: P2 model as trained, features on {len(EVAL_DATES)} dates "
         f"(every {step} days, 1 May-30 Jun). Units: rings eligible for the scenario and active in the test months.", "",
         "**The `plain` row is the reference for the other attacker rows, not the headline.** It is every planted "
         "ring rebuilt with no evasion and scored on the eval dates above; the headline numbers (real data with its "
         "mixed evasions, daily scores) are in the metric table: that is why plain shows a higher detection rate.", "",
         "| scenario | unit | detection [95% Wilson] | precision | median hours to catch (n) | caught before first inflow |",
         "|---|---|---|---|---|---|"]
    for r in table.to_dict("records") + list(table.attrs.get("extra_rows", [])):
        p = "" if r["precision"] != r["precision"] else f"{r['precision']:.3f}"
        h = "" if r["time_to_catch_hours"] != r["time_to_catch_hours"] else f"{r['time_to_catch_hours']:.0f} ({r['n_timed']})"
        b = "" if r["unit"] != RING_UNIT else str(r["caught_before_inflow"])
        L.append(f"| {r['scenario']} | {r['unit']} | {cell(r)} | {p} | {h} | {b} |")
    L += ["", f"- Time to catch: rings that started in May-Jun and were caught after their first inflow, in hours "
          f"from the first inflow to the first eval date with a member at freeze+ (resolution {step} days, so "
          f"values below ~{24 * step} h mean 'by the next eval date'). Rings already flagged before their first "
          "inflow (fresh members flagged on identity traces) are counted in the last column, not as 0 hours.",
          "- The ring set per row uses the planted activity dates (`last_active_ts >= 1 May`, not recomputed "
          "after the rebuild), so every row is measured on the same rings. Side effect: a slowed ring whose "
          "rebuilt flow first reaches May-Jun is not counted (12 in slow_months), and a few counted rings have "
          "no rebuilt flow in May-Jun.",
          "- `size_50_100` = 3 rings, not the 4 large ones: one of them ended before 1 May (count only).",
          "- Merchant-hub rows count the 300 lookalike merchant-hub accounts put at freeze+ on the joined bands "
          "(P4 operating point), passports off / on; lower is better. Passports change no band on this data (P4).",
          f"- `{NO_IDENTITY_ROW}`: plain world with {', '.join(IDENTITY_FEATURES)} set to their median "
          "(ablation on the same model, not a retrain): how much detection rests on identity traces."]
    return "\n".join(L) + "\n"


def write(table: pd.DataFrame) -> None:
    RESULTS_DIR.mkdir(exist_ok=True)
    table.to_csv(RESULTS_DIR / CSV, index=False)
    pd.DataFrame(table.attrs["extra_rows"], columns=list(COLUMNS)).to_csv(RESULTS_DIR / EXTRA_CSV, index=False)
    (RESULTS_DIR / FRAMES_JSON).write_text(json.dumps(table.attrs["frames"], indent=1), encoding="utf-8")
    (RESULTS_DIR / SUMMARY).write_text(summary_text(table), encoding="utf-8")


def main(hub_bands=None) -> None:
    from gen.generator import read_tables
    t0 = time.perf_counter()
    table = attacker_table(read_tables(DATA_DIR), hub_bands=hub_bands)
    write(table)
    print(f"[attacker] table written ({time.perf_counter() - t0:.0f}s)")
