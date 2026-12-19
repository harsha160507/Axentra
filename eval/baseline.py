"""Baseline: logistic regression on degree, volume and channel mix only (B8.4).

Needed early: phase 1 uses `baseline_auc` to prove the generator is not too easy (AUC must stay
below about 0.95 on months 1-4). Phase 6 compares it with ours at the same alert budget K.
"""
from __future__ import annotations

TOO_EASY_AUC = 0.95
BASELINE_FEATURES = ("in_degree", "out_degree", "total_in", "total_out") + tuple(
    f"share_{c}" for c in ("UPI", "IMPS", "NEFT", "QR", "ATM", "CRYPTO", "WALLET", "CARD")
)


def baseline_features(tables, months):
    """One row per account from transactions in `months`: account_id + BASELINE_FEATURES."""
    raise NotImplementedError("phase 1: baseline")


def baseline_auc(tables, months=(1, 2, 3, 4), seed: int = 0) -> float:
    """Cross-validated ROC AUC of the baseline on `months` (generator realism check)."""
    raise NotImplementedError("phase 1: baseline")


def baseline_scores(tables, train_months=(1, 2, 3, 4), test_months=(5, 6)):
    """Fit on train months, score test months: account_id, scoring_date, p_baseline."""
    raise NotImplementedError("phase 6: baseline")
