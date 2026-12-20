"""Baseline: logistic regression on degree, volume and channel mix only (B8.4).

Needed early: phase 1 uses `baseline_auc` to prove the generator is not too easy (AUC must stay
below about 0.95 on months 1-4). Phase 6 compares it with ours at the same alert budget K.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

TOO_EASY_AUC = 0.95
BASELINE_FEATURES = ("in_degree", "out_degree", "total_in", "total_out") + tuple(
    f"share_{c}" for c in ("UPI", "IMPS", "NEFT", "QR", "ATM", "CRYPTO", "WALLET", "CARD")
)


CHANNELS = ("UPI", "IMPS", "NEFT", "QR", "ATM", "CRYPTO", "WALLET", "CARD")


def _month_numbers(ts: pd.Series) -> np.ndarray:
    from eval.split import START
    return ((ts.dt.year - START.year) * 12 + (ts.dt.month - START.month) + 1).to_numpy()


def baseline_features(tables, months):
    """One row per account from transactions in `months`: account_id + BASELINE_FEATURES."""
    acc = tables["accounts"].account_id
    tx = tables["transactions"]
    tx = tx[np.isin(_month_numbers(tx.ts), list(months))]
    out = pd.DataFrame({"account_id": acc.to_numpy()}).set_index("account_id")
    out["in_degree"] = tx.groupby("dst_account").src_account.nunique()
    out["out_degree"] = tx.groupby("src_account").dst_account.nunique()
    out["total_in"] = tx.groupby("dst_account").amount.sum()
    out["total_out"] = tx.groupby("src_account").amount.sum()
    # channel mix over every transaction the account is on (either side)
    sides = pd.concat([tx[["src_account", "channel"]].rename(columns={"src_account": "a"}),
                       tx[["dst_account", "channel"]].rename(columns={"dst_account": "a"})], ignore_index=True)
    sides = sides[sides.a.isin(out.index)]
    mix = pd.crosstab(sides.a, sides.channel)
    mix = mix.reindex(columns=list(CHANNELS), fill_value=0)
    share = mix.div(mix.sum(axis=1).replace(0, np.nan), axis=0)
    for c in CHANNELS:
        out[f"share_{c}"] = share[c]
    return out.fillna(0.0).reset_index()[["account_id", *BASELINE_FEATURES]]


def _design(feats: pd.DataFrame) -> np.ndarray:
    X = feats[list(BASELINE_FEATURES)].to_numpy(dtype=float).copy()
    X[:, :4] = np.log1p(X[:, :4])                    # degrees and volumes are heavy-tailed
    return X


def _labels(tables, months) -> pd.Series:
    """is_mule, with mules of rings that had not started by the end of `months` left out (NaN):
    nobody can detect a ring before its first inflow, so counting them would flatter the check."""
    from eval.split import month_start
    acc = tables["accounts"]
    rings = tables["rings"].set_index("ring_id")
    end = pd.Timestamp(month_start(max(months) + 1))
    started = acc.ring_id.map(rings.first_inflow_ts) < end
    y = acc.is_mule.astype(float)
    y[acc.is_mule & ~started.fillna(False)] = np.nan
    return pd.Series(y.to_numpy(), index=acc.account_id.to_numpy())


def baseline_auc(tables, months=(1, 2, 3, 4), seed: int = 0) -> float:
    """Cross-validated ROC AUC of the baseline on `months` (generator realism check)."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import roc_auc_score
    from sklearn.model_selection import StratifiedKFold, cross_val_predict
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    feats = baseline_features(tables, months)
    y = _labels(tables, months).reindex(feats.account_id).to_numpy()
    keep = ~np.isnan(y)
    X, y = _design(feats)[keep], y[keep].astype(int)
    model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000))
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=seed)
    p = cross_val_predict(model, X, y, cv=cv, method="predict_proba")[:, 1]
    return float(roc_auc_score(y, p))


def _month_frames(tables, months) -> tuple[pd.DataFrame, np.ndarray]:
    """Stack one-month feature windows (one row per account and month) with their labels."""
    X, y = [], []
    for m in months:
        f = baseline_features(tables, (m,))
        X.append(f)
        y.append(_labels(tables, (m,)).reindex(f.account_id).to_numpy())
    return pd.concat(X, ignore_index=True), np.concatenate(y)


def baseline_scores(tables, train_months=(1, 2, 3, 4), test_months=(5, 6)):
    """Fit on train months, score test months: account_id, scoring_date, p_baseline.

    Trained on one-month windows (each account x month of `train_months`), so a test month is scored
    on the same scale. A test date gets the score of its **whole** month (some lookahead inside the
    month): this favours the baseline, so a positive gap is conservative. Scoring dates match
    `core.features.scoring_dates()` in the test months (daily)."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from eval.split import month_start

    feats, y = _month_frames(tables, train_months)
    keep = ~np.isnan(y)
    model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000))
    model.fit(_design(feats)[keep], y[keep].astype(int))
    out = []
    for m in test_months:
        f = baseline_features(tables, (m,))
        p = model.predict_proba(_design(f))[:, 1]
        days = pd.date_range(month_start(m), month_start(m + 1), freq="D", inclusive="left")
        for d in days:
            out.append(pd.DataFrame({"account_id": f.account_id.to_numpy(), "scoring_date": d, "p_baseline": p}))
    return pd.concat(out, ignore_index=True)
