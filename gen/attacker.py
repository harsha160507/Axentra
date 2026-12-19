"""Adaptive attacker: re-generate the planted rings under each evasion scenario (B1.4, B8.3).

Phase 1 (evasions on generated rings) and phase 6 (scenario re-runs for the attacker table).
Same victims and amounts, new structure.
"""
from __future__ import annotations

EVASIONS = ("split_shared", "split_clean", "two_banks", "multi_exit", "slow")

# B8.3 rows, in table order. The 50-100 row is reported as a count only.
SCENARIOS = (
    "plain",
    "split_shared",
    "split_clean",
    "two_banks",
    "multi_exit",
    "slow_days",
    "slow_weeks",
    "slow_months",
    "size_3_5",
    "size_6_20",
    "size_50_100",
    "held_out_trading_wash",
    "merchant_hub_passports_off",
    "merchant_hub_passports_on",
    "all_evasions",
)
SIZE_GE_4_SCENARIOS = ("split_shared", "split_clean", "two_banks", "all_evasions")
COUNT_ONLY_SCENARIOS = ("size_50_100",)


def eligible(rings, scenario: str):
    """Boolean Series over `rings`: which planted rings this scenario may use."""
    raise NotImplementedError("phase 1: attacker")


def apply_scenario(tables: dict, scenario: str, seed: int) -> dict:
    """Return new tables with every eligible ring rebuilt under `scenario`.

    Victims and their payment amounts are unchanged; only ring structure, exits and timing move.
    """
    raise NotImplementedError("phase 1: attacker")
