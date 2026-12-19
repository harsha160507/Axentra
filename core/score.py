"""LightGBM account score `p_mule` and bands (B4). Phase 2."""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

# Lower bound of each band (default, tune on months 1-4, then frozen).
BAND_CUTOFFS = {"clear": 0.0, "monitor": 0.30, "freeze": 0.60, "escalate": 0.85}
BANDS = tuple(BAND_CUTOFFS)               # clear < monitor < freeze < escalate
ACTION_BANDS = ("freeze", "escalate")     # "actioned" in the metrics (B8.1)
MONITOR_LOW = BAND_CUTOFFS["monitor"]
ALERT_BUDGET_K = 40                        # alerts one analyst can work per day (default)
HELD_OUT_ARCHETYPES = ("trading_wash",)    # B1 held-out archetype (gen.generator)

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
SUMMARY_PATH = ROOT / "results" / "p2_score_summary.md"
SEED = 20261219
LGBM_PARAMS = dict(n_estimators=300, learning_rate=0.05, num_leaves=31, min_child_samples=50,
                   subsample=0.8, subsample_freq=1, colsample_bytree=0.8, reg_lambda=1.0,
                   random_state=SEED, verbose=-1, n_jobs=4,
                   deterministic=True, force_row_wise=True)


def band_of(p: float) -> str:
    """Band for a score: clear < 0.30 <= monitor < 0.60 <= freeze < 0.85 <= escalate."""
    if not 0.0 <= p <= 1.0:
        raise ValueError(f"score out of range: {p}")
    band = "clear"
    for name, lo in BAND_CUTOFFS.items():
        if p >= lo:
            band = name
    return band


def bands_of(p: np.ndarray) -> np.ndarray:
    """Vectorised `band_of` (same cut-offs, same >= rule)."""
    cut = np.array([BAND_CUTOFFS[b] for b in BANDS[1:]])
    return np.array(BANDS, dtype=object)[np.searchsorted(cut, np.asarray(p, dtype=float), side="right")]


@dataclass
class ScoreResult:
    model: object
    scores: "pd.DataFrame"                 # account_id, scoring_date, p_mule, band  # noqa: F821
    cutoffs: dict = field(default_factory=lambda: dict(BAND_CUTOFFS))
    train_max_date: object = None          # last scoring_date used in training (must be < month 5)
    train_rows: int = 0


def _train_labels(features: pd.DataFrame, accounts: pd.DataFrame, rings: pd.DataFrame | None) -> pd.Series:
    """is_mule per row; with `rings`, a mule's rows before its ring's first inflow are dropped
    (NaN): the account was not acting as a mule yet, so it is neither a positive nor a negative.
    Mule rows with no own flows in the 30 days before the date are left out the same way, and so
    are all rows of held-out rings (`rings.held_out`, else the trading_wash archetype)."""
    acc = accounts.set_index("account_id")
    y = features.account_id.map(acc.is_mule).astype(float)
    # a mule with no own flows in the last 30 days is not acting as a mule on that date
    idle = (features.in_30d.fillna(0) + features.out_30d.fillna(0) <= 0).to_numpy()
    y[(y == 1).to_numpy() & idle] = np.nan
    # held-out rings (B1: trading_wash, split_clean) never train, whatever their timing
    held = acc.archetype.isin(HELD_OUT_ARCHETYPES) if "archetype" in acc else pd.Series(False, index=acc.index)
    if rings is not None and "held_out" in rings:
        held = held | acc.ring_id.map(rings.set_index("ring_id").held_out).fillna(False).astype(bool)
    y[(y == 1).to_numpy() & features.account_id.map(held).fillna(False).to_numpy(dtype=bool)] = np.nan
    if rings is not None:
        start = acc.ring_id.map(rings.set_index("ring_id").first_inflow_ts)
        first = features.account_id.map(start)
        y[(y == 1) & ~(first < features.scoring_date)] = np.nan
    return y


def fit_and_score(features, accounts, rings=None) -> ScoreResult:
    """Train on months 1-4 rows only (labels from `accounts.is_mule`), score every row.

    `rings` (optional) only cleans labels: mule rows dated before the ring's first inflow are
    left out of training.
    """
    import lightgbm as lgb
    from core.features import feature_columns
    from eval.split import TEST_MONTHS, month_start

    cols = feature_columns()
    test_start = pd.Timestamp(month_start(TEST_MONTHS[0]))
    train = (features.scoring_date < test_start).to_numpy()
    y = _train_labels(features, accounts, rings).to_numpy()
    use = train & ~np.isnan(y)
    X = features[cols]
    model = lgb.LGBMClassifier(**LGBM_PARAMS)
    model.fit(X[use], y[use].astype(int))
    p = np.empty(len(features))
    step = 500_000
    for i in range(0, len(features), step):
        p[i:i + step] = model.predict_proba(X.iloc[i:i + step])[:, 1]
    p = np.clip(p, 0.0, 1.0)
    scores = pd.DataFrame({"account_id": features.account_id.to_numpy(),
                           "scoring_date": features.scoring_date.to_numpy(),
                           "p_mule": p, "band": bands_of(p)})
    return ScoreResult(model=model, scores=scores,
                       train_max_date=features.scoring_date[use].max(), train_rows=int(use.sum()))


def account_scores(scores):
    """Collapse daily scores to one row per account (strongest day): account_id, p_mule, band.

    Also keeps `scoring_date` (the strongest day) for the reason codes.
    """
    top = scores.loc[scores.groupby("account_id", sort=False).p_mule.idxmax()]
    return top[["account_id", "scoring_date", "p_mule", "band"]].reset_index(drop=True)


# --------------------------------------------------------------------------------------------
# summary


def _auc(acc_scores: pd.DataFrame, accounts: pd.DataFrame, rings: pd.DataFrame, end) -> float:
    """Account-level AUC; mules of rings that had not started by `end` are left out."""
    from sklearn.metrics import roc_auc_score
    acc = accounts.set_index("account_id")
    m = acc_scores.set_index("account_id").join(acc[["is_mule", "ring_id"]], how="inner")
    first = m.ring_id.map(rings.set_index("ring_id").first_inflow_ts)
    m = m[~m.is_mule | (first < end)]
    if m.is_mule.nunique() < 2:
        return float("nan")
    return float(roc_auc_score(m.is_mule, m.p_mule))


def summary_text(result: ScoreResult, tables: dict, acc_scores: pd.DataFrame, reasons: pd.DataFrame,
                 counter: pd.DataFrame, runtime: float) -> str:
    from core.features import feature_columns
    from eval.split import TEST_MONTHS, month_start
    test_start = pd.Timestamp(month_start(TEST_MONTHS[0]))
    test_end = pd.Timestamp(month_start(TEST_MONTHS[-1] + 1))
    s = result.scores
    accounts, rings = tables["accounts"], tables["rings"]
    train_acc = account_scores(s[s.scoring_date < test_start])
    test_rows = s[s.scoring_date >= test_start]
    test_acc = account_scores(test_rows)
    train_auc = _auc(train_acc, accounts, rings, test_start)
    test_auc = _auc(test_acc, accounts, rings, test_end)

    lines = ["# P2 score summary", "",
             f"- Feature rows: {len(s):,} ({s.scoring_date.nunique()} scoring dates: weekly in months 1-4, "
             f"daily in months 5-6), {len(feature_columns())} model features",
             f"- Trained on {result.train_rows:,} rows dated up to {pd.Timestamp(result.train_max_date).date()} "
             f"(months 1-4 only; test starts {test_start.date()})",
             f"- **Train AUC (months 1-4, account level): {train_auc:.3f}** (in-sample)",
             f"- Test-month AUC (months 5-6, account level, info only, nothing tuned on it): {test_auc:.3f}",
             f"- Runtime (score + reasons): {runtime:.0f}s", "",
             "## Bands (one row per account, strongest day)", "",
             "| Band | All dates | Test months 5-6 |", "|---|---|---|"]
    for b in BANDS:
        lines.append(f"| {b} | {(acc_scores.band == b).sum():,} | {(test_acc.band == b).sum():,} |")
    per_day = test_rows[test_rows.band.isin(ACTION_BANDS)].groupby("scoring_date").size()
    new_per_day = (test_rows[test_rows.band.isin(ACTION_BANDS)].sort_values("scoring_date")
                   .drop_duplicates("account_id").groupby("scoring_date").size())
    lines += ["", f"Alert budget K = {ALERT_BUDGET_K}/day. Test months: freeze+ accounts per day "
              f"median {per_day.median() if len(per_day) else 0:.0f}; newly flagged accounts per day median "
              f"{new_per_day.reindex(per_day.index, fill_value=0).median() if len(per_day) else 0:.0f}.", ""]

    imp = pd.Series(result.model.feature_importances_, index=feature_columns()).sort_values(ascending=False)
    lines += ["## Top features (split importance)", "",
              ", ".join(f"`{k}` {v}" for k, v in imp.head(10).items()), ""]

    flagged = acc_scores[acc_scores.band.isin(ACTION_BANDS)]
    n_codes = reasons.groupby("account_id").size().reindex(flagged.account_id, fill_value=0)
    lines += ["## Reason codes", "",
              f"- Accounts at freeze or above: {len(flagged):,}; with 3-6 codes: "
              f"{int(n_codes.between(3, 6).sum()):,}",
              "- Codes listed / fired at the B4.1 threshold (accounts): " + ", ".join(
                  f"`{c}` {n} / {int(reasons.fired[reasons.code == c].sum())}"
                  for c, n in reasons.code.value_counts().items()),
              f"- Flagged accounts with >= 3 codes fired at threshold: "
              f"{int((reasons[reasons.fired].groupby('account_id').size() >= 3).sum()):,}; the rest are "
              "filled to 3 with the strongest rules below threshold (marked)", ""]
    if len(flagged):
        # highest score; among ties, the one with the most codes fired at threshold
        n_fired = reasons[reasons.fired].groupby("account_id").size()
        cand = flagged.assign(n_fired=flagged.account_id.map(n_fired).fillna(0).to_numpy())
        cand = cand[cand.p_mule >= cand.p_mule.max() - 1e-3]
        top = cand.sort_values(["n_fired", "p_mule"], ascending=False).iloc[0]
        acc = top.account_id
        lines += [f"## Top flag: {acc} (bank {accounts.set_index('account_id').bank[acc]}, "
                  f"p_mule {top.p_mule:.3f}, {top.band}, strongest day {pd.Timestamp(top.scoring_date).date()})", "",
                  "| Code | Strength | Evidence | Transactions |", "|---|---|---|---|"]
        for r in reasons[reasons.account_id == acc].itertuples():
            ids = list(r.txn_ids)
            more = f" (+{len(ids) - 6})" if len(ids) > 6 else ""
            lines.append(f"| `{r.code}` | {r.strength:.2f} | {r.text} | {', '.join(ids[:6])}{more} |")
        lines += ["", "Counter-evidence checked (`COUNTER_EVIDENCE_CHECKED`):", ""]
        for r in counter[counter.account_id == acc].itertuples():
            lines.append(f"- {r.check}: {'fired' if r.fired else 'not fired'} ({r.detail})")
    return "\n".join(lines) + "\n"


def main() -> None:
    from core import reasons as R
    from gen.generator import read_tables
    t0 = time.perf_counter()
    tables = read_tables(DATA_DIR)
    features = pd.read_parquet(DATA_DIR / "features.parquet")
    result = fit_and_score(features, tables["accounts"], tables["rings"])
    s = result.scores.copy()
    s["score_alone"] = s.p_mule                  # P4 adds score_joined next to it
    s.to_parquet(DATA_DIR / "scores.parquet", index=False)
    acc = account_scores(result.scores)
    acc.assign(score_alone=acc.p_mule).to_parquet(DATA_DIR / "account_scores.parquet", index=False)
    reasons = R.reasons_for_all(features, result.scores, tables)
    counter = R.counter_evidence_for_all(features, result.scores, tables)
    reasons.to_parquet(DATA_DIR / "reasons.parquet", index=False)
    counter.to_parquet(DATA_DIR / "counter_evidence.parquet", index=False)
    result.model.booster_.save_model(str(DATA_DIR / "model_lgbm.txt"))
    runtime = time.perf_counter() - t0
    SUMMARY_PATH.parent.mkdir(parents=True, exist_ok=True)
    SUMMARY_PATH.write_text(summary_text(result, tables, acc, reasons, counter, runtime), encoding="utf-8")
    print(f"[score] {len(s):,} rows scored, {acc.band.isin(ACTION_BANDS).sum():,} accounts at freeze+, "
          f"{reasons.account_id.nunique():,} with reasons in {runtime:.0f}s -> {SUMMARY_PATH.relative_to(ROOT)}")
