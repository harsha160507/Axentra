"""LightGBM account score `p_mule` and bands (B4). Phase 2."""
from __future__ import annotations

from dataclasses import dataclass, field

# Lower bound of each band (default, tune on months 1-4, then frozen).
BAND_CUTOFFS = {"clear": 0.0, "monitor": 0.30, "freeze": 0.60, "escalate": 0.85}
BANDS = tuple(BAND_CUTOFFS)               # clear < monitor < freeze < escalate
ACTION_BANDS = ("freeze", "escalate")     # "actioned" in the metrics (B8.1)
MONITOR_LOW = BAND_CUTOFFS["monitor"]
ALERT_BUDGET_K = 40                        # alerts one analyst can work per day (default)


def band_of(p: float) -> str:
    """Band for a score: clear < 0.30 <= monitor < 0.60 <= freeze < 0.85 <= escalate."""
    if not 0.0 <= p <= 1.0:
        raise ValueError(f"score out of range: {p}")
    band = "clear"
    for name, lo in BAND_CUTOFFS.items():
        if p >= lo:
            band = name
    return band


@dataclass
class ScoreResult:
    model: object
    scores: "pd.DataFrame"                 # account_id, scoring_date, p_mule, band  # noqa: F821
    cutoffs: dict = field(default_factory=lambda: dict(BAND_CUTOFFS))
    train_max_date: object = None          # last scoring_date used in training (must be < month 5)


def fit_and_score(features, accounts) -> ScoreResult:
    """Train on months 1-4 rows only (labels from `accounts.is_mule`), score every row."""
    raise NotImplementedError("phase 2: score")


def account_scores(scores):
    """Collapse daily scores to one row per account (strongest day): account_id, p_mule, band."""
    raise NotImplementedError("phase 2: score")


def main() -> None:
    print("[score] not built yet (phase 2)")
