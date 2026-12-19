"""P3 edges, seed growth, Leiden (B3, B7). Spine: link edges rejoin split rings."""
import inspect

import pandas as pd
import pytest

from core import links as L
from core import rings as RG

pytestmark = pytest.mark.p3


def test_link_weights_match_b3_2():
    assert L.LINK_WEIGHTS == {"common_source": 0.35, "common_exit": 0.35, "shared_fingerprint": 0.30,
                              "opening_cohort": 0.15, "sync_timing": 0.25}
    assert L.STRONG_LINK == 0.55


def test_one_weak_link_never_strong():
    for t, w in L.LINK_WEIGHTS.items():
        assert not L.is_strong([w]), t


# ---- hand-built graph: deterministic spine test ----

def _nodes(ids, p=0.7, band="freeze", **flags):
    return pd.DataFrame({"account_id": ids, "p_mule": p, "band": band,
                         "steady_history": flags.get("steady", False),
                         "payroll_regular": False, "is_passport_merchant": flags.get("passport", False)})


def _split_ring_graph():
    """Ring R: 4 pairs (8 accounts) that only pay inside their pair, all sharing victims and exits.
    Ring Q: a separate 3-chain, touching R through one weak opening_cohort link."""
    pairs = [(f"r{2*i}", f"r{2*i+1}") for i in range(4)]
    r_ids = [a for p in pairs for a in p]
    q_ids = ["q0", "q1", "q2"]
    nodes = pd.concat([_nodes(r_ids), _nodes(q_ids, p=0.8, band="freeze"),
                       _nodes(["shop"], p=0.05, band="clear", steady=True, passport=True)], ignore_index=True)
    money_rows = [(a, b, 1000.0) for a, b in pairs] + [("q0", "q1", 900.0), ("q1", "q2", 880.0)]
    money_rows += [(r, "shop", 20.0) for r in r_ids[:2]]   # innocent purchases at a passport shop
    money = pd.DataFrame([{"src": s, "dst": d, "amount": a, "count": 3, "first_ts": pd.Timestamp("2026-05-01"),
                           "last_ts": pd.Timestamp("2026-05-02"), "median_delay_s": 600} for s, d, a in money_rows])
    link_rows = []
    for i, a in enumerate(r_ids):
        for b in r_ids[i + 1:]:
            if (a, b) in pairs:
                continue
            link_rows.append({"a": a, "b": b, "type": "common_source", "weight": 0.35, "evidence": ["V1", "T1"]})
            link_rows.append({"a": a, "b": b, "type": "common_exit", "weight": 0.35, "evidence": ["ATM7", "T2"]})
    link_rows.append({"a": "q0", "b": "r0", "type": "opening_cohort", "weight": 0.15, "evidence": ["BR3"]})
    return nodes, money, pd.DataFrame(link_rows), r_ids, q_ids


def _ring_of(found, acc):
    return found.loc[found.account_id == acc, "ring_id"].iloc[0]


def test_spine_links_off_leaves_pairs_apart():
    nodes, money, links, r_ids, _ = _split_ring_graph()
    found = RG.find_rings(nodes, money, links, use_links=False)
    rid = {_ring_of(found, a) for a in r_ids if a in set(found.account_id)}
    assert len(rid) >= 4, "with links off the four pairs must stay separate"


def test_spine_links_on_rejoins_split_ring():
    nodes, money, links, r_ids, q_ids = _split_ring_graph()
    found = RG.find_rings(nodes, money, links, use_links=True)
    assert len({_ring_of(found, a) for a in r_ids}) == 1, "split ring must rejoin on link edges"
    assert _ring_of(found, q_ids[0]) != _ring_of(found, r_ids[0]), "one weak link must not merge rings"
    assert "shop" not in set(found.account_id), "stop rule: clear + steady passport shop is not a member"


def test_size_free_growth():
    for n in (3, 60):
        ids = [f"c{i}" for i in range(n)]
        nodes = _nodes(ids, p=0.65)
        money = pd.DataFrame([{"src": ids[i], "dst": ids[i + 1], "amount": 500.0, "count": 1,
                               "first_ts": pd.Timestamp("2026-05-01"), "last_ts": pd.Timestamp("2026-05-01"),
                               "median_delay_s": 60} for i in range(n - 1)])
        empty = pd.DataFrame(columns=list(L.LINK_EDGE_COLUMNS))
        regions = RG.grow_regions(nodes, money, empty)
        assert any(set(ids) <= r for r in regions), n


def test_no_size_parameter_in_ring_code():
    for fn in (RG.grow_regions, RG.split_regions, RG.find_rings):
        assert not [p for p in inspect.signature(fn).parameters if "size" in p.lower()]


def test_ring_score_does_not_grow_with_size():
    small = RG.ring_score([0.9] * 3, 0.95, [0.6] * 2)
    big = RG.ring_score([0.9] * 60, 0.95, [0.6] * 59)
    assert small == pytest.approx(big) == pytest.approx(0.5 * 0.9 + 0.3 * 0.95 + 0.2 * 0.6)


# ---- small world ----

def test_money_edge_columns(small_money):
    assert set(L.MONEY_EDGE_COLUMNS) <= set(small_money.columns)
    assert not small_money.duplicated(["src", "dst"]).any()


def test_link_edges_never_parallel_money_and_carry_evidence(small_money, small_links):
    assert set(L.LINK_EDGE_COLUMNS) <= set(small_links.columns)
    assert set(small_links.type) <= set(L.LINK_TYPES)
    assert small_links.evidence.map(len).gt(0).all()
    pairs = set(map(frozenset, zip(small_money.src, small_money.dst)))
    assert not any(frozenset((a, b)) in pairs for a, b in zip(small_links.a, small_links.b))


@pytest.mark.full
def test_full_spine_demo_written():
    from conftest import RESULTS, require
    text = require(RESULTS / "spine_demo.md").read_text(encoding="utf-8")
    assert "links off" in text.lower() and "links on" in text.lower()
    assert any(t in text for t in L.LINK_TYPES), "each link must print its reason"
