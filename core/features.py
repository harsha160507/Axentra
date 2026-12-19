"""Per-account behavioural features at four windows, counts as peer percentiles (B2). Phase 2."""
from __future__ import annotations

WINDOWS = ("1h", "1d", "7d", "30d")
PASS_THROUGH_EXTRA_WINDOW = "90d"        # uses the synthetic pre-period
PASS_THROUGH_CAP = 1.5

# Windowed features: one column per window, named f"{base}_{window}".
WINDOWED = ("pass_through", "forwarded_share", "velocity_pct", "inflow_sources_pct")
# Single-value features.
SINGLE = (
    "retained_ratio", "dormancy_idle_days", "dormancy_burst_ratio", "sync_score",
    "exit_diversity_pct", "cash_crypto_share", "nonretail_merchant_share",
    "account_age_days", "cohort_size_pct", "history_change", "shared_fp_undeclared_pct",
    "xbank_ring_neighbours",
    # counter-evidence (lower the score)
    "steady_history", "repeat_counterparty_share", "business_like_flows", "payroll_regular",
    "passport_weight",
)
AGE_BUCKETS = ("<90d", "90d-1y", "1-3y", "3y+")
PEER_KEYS = ("bank", "type", "income_band", "age_bucket")

# Ground truth must never become a feature.
FORBIDDEN_COLUMNS = ("is_mule", "ring_id", "archetype")


def feature_columns() -> list[str]:
    cols = [f"{b}_{w}" for b in WINDOWED for w in WINDOWS]
    cols.append(f"pass_through_{PASS_THROUGH_EXTRA_WINDOW}")
    return cols + list(SINGLE)


def age_bucket(age_days: int) -> str:
    """<90 days, 90 days-1 year, 1-3 years, 3 years+."""
    raise NotImplementedError("phase 2: features")


def build_features(tables: dict, scoring_dates) -> "pd.DataFrame":  # noqa: F821
    """One row per (account_id, scoring_date) with `feature_columns()`.

    Uses only transactions at or before each scoring date. `xbank_ring_neighbours` is 0 here and
    filled by the join (phase 4).
    """
    raise NotImplementedError("phase 2: features")


def main() -> None:
    print("[features] not built yet (phase 2)")
