"""Seed growth, Leiden split and ring score (B7). Phase 3.

No size parameter anywhere: a 3-account ring and a 100-account ring come out of the same steps.
"""
from __future__ import annotations

RING_SCORE_WEIGHTS = {"member_p": 0.5, "forwarded_share": 0.3, "link_strength": 0.2}
LEIDEN_SEED = 0

# `nodes` columns used by growth: account_id, p_mule, band, steady_history, payroll_regular,
# is_passport_merchant. Stop rule: clear band AND (steady_history OR passport OR payroll_regular).


def grow_regions(nodes, money, links, use_links: bool = True) -> list[set[str]]:
    """B7.1: grow from every seed (band >= monitor) along money edges (>= 5% share) and strong links."""
    raise NotImplementedError("phase 3: rings")


def split_regions(regions, money, links, seed: int = LEIDEN_SEED):
    """B7.2: Leiden (ModularityVertexPartition) on the union -> DataFrame ring_id, account_id."""
    raise NotImplementedError("phase 3: rings")


def find_rings(nodes, money, links, use_links: bool = True, seed: int = LEIDEN_SEED):
    """grow_regions + split_regions -> DataFrame ring_id, account_id."""
    raise NotImplementedError("phase 3: rings")


def ring_score(member_p, forwarded_share: float, link_strengths) -> float:
    """B7.3: 0.5 mean(member p) + 0.3 forwarded share + 0.2 mean(inner link strength). Size-free."""
    raise NotImplementedError("phase 3: rings")


def ring_stats(rings, nodes, money, transactions):
    """Per ring: size, banks, density, total_volume, money_reachable, exit_types, first_inflow_ts,
    ring_score, band."""
    raise NotImplementedError("phase 3: rings")


def main() -> None:
    print("[rings] not built yet (phase 3)")
