"""Money edges and link edges, the spine (B3). Phase 3."""
from __future__ import annotations

import math
from collections.abc import Iterable

# Default weights (default, tune). B3.2.
LINK_WEIGHTS = {
    "common_source": 0.35,
    "common_exit": 0.35,
    "shared_fingerprint": 0.30,
    "opening_cohort": 0.15,
    "sync_timing": 0.25,
}
LINK_TYPES = tuple(LINK_WEIGHTS)
STRONG_LINK = 0.55                     # two independent mid links; one weak link never merges
COMMON_SOURCE_WINDOW_DAYS = 7
COMMON_EXIT_ATM_WINDOW_HOURS = 24
COHORT_WINDOW_DAYS = 14
SYNC_MIN_CORR, SYNC_MIN_ACTIVE_DAYS = 0.8, 7
MONEY_EDGE_MIN_SHARE = 0.05            # seed growth follows money edges >= 5% of a's flow

MONEY_EDGE_COLUMNS = ("src", "dst", "amount", "count", "first_ts", "last_ts", "median_delay_s")
LINK_EDGE_COLUMNS = ("a", "b", "type", "weight", "evidence")   # a < b, one row per type


def combined_strength(weights: Iterable[float]) -> float:
    """1 - prod(1 - w_i) over the link types present between two accounts."""
    return 1.0 - math.prod(1.0 - w for w in weights)


def is_strong(weights: Iterable[float]) -> bool:
    return combined_strength(weights) >= STRONG_LINK


def money_edges(transactions):
    """Aggregate payments per (src, dst): MONEY_EDGE_COLUMNS."""
    raise NotImplementedError("phase 3: links")


def link_edges(accounts, transactions, candidates, money, passports=None):
    """LINK_EDGE_COLUMNS among `candidates` (+ 1-hop money neighbours), via inverted indexes.

    Never between two accounts that share a money edge. `evidence` is a non-empty list of IDs.
    Weights through passport merchants are multiplied by xbank.passport.PASSPORT_MULTIPLIER.
    """
    raise NotImplementedError("phase 3: links")


def combine_links(links):
    """One row per (a, b): a, b, strength, types (list), evidence (list)."""
    raise NotImplementedError("phase 3: links")


def main() -> None:
    print("[links] not built yet (phase 3)")
