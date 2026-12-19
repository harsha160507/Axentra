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
    import re
    planted = re.search(r"Planted ring \*\*R\d+\*\*.*?: (\d+) accounts", text)
    assert planted, "the planted ring line names the ring and its size"
    n = int(planted.group(1))
    off = re.search(rf"With links off the {n} accounts land in \*\*(\d+) separate rings\*\*", text)
    assert off and int(off.group(1)) >= 2, "links off must leave the planted ring in pieces"
    on = re.search(rf"All {n} accounts are in \*\*one ring, FR\d{{4}}\*\* \((\d+) accounts; (\d+) not in the planted ring\)",
                   text)
    assert on, "links on must put every planted account in one ring"
    assert int(on.group(1)) == n + int(on.group(2))


# ---- hand-built link world: each link type fires on its own trace, within its window ----

def _acc(ids, **kw):
    n = len(ids)
    return pd.DataFrame({"account_id": ids, "bank": "A",
                         "open_date": kw.get("open", [pd.Timestamp("2025-01-01") + pd.Timedelta(days=60 * i) for i in range(n)]),
                         "branch_id": kw.get("branch", [f"BR{i}" for i in range(n)]),
                         "onboarding_agent_id": [f"AG{i}" for i in range(n)],
                         "device_ids": kw.get("dev", [[f"D{i}"] for i in range(n)]),
                         "ip_prefixes": kw.get("ip", [[f"10.0.{i}"] for i in range(n)]),
                         "phone_hash": [f"P{i}" for i in range(n)], "email_pattern": "first_last@x"})


def _tx(rows):
    out = []
    for i, (ts, src, dst, kind, ref) in enumerate(rows):
        ext_src, ext_dst = not src.startswith("a"), not dst.startswith("a")
        out.append({"txn_id": f"T{i:04d}", "ts": pd.Timestamp(ts), "src_account": src, "dst_account": dst,
                    "src_bank": "external" if ext_src else "A", "dst_bank": "external" if ext_dst else "A",
                    "amount": 1000.0, "channel": "UPI", "exit_type": None if ext_src else kind,
                    "exit_ref": None if ext_src else ref, "device_id": None, "ip_prefix": None})
    return pd.DataFrame(out)


def _links_for(acc, tx, cands=None):
    money = L.money_edges(tx)
    return L.link_edges(acc, tx, set(cands or acc.account_id), money)


def _types(links, a, b):
    return set(links.type[(links.a == a) & (links.b == b)])


def test_common_source_needs_7_days():
    acc = _acc(["a1", "a2", "a3"])
    tx = _tx([("2026-05-01 10:00", "V1", "a1", None, None), ("2026-05-05 10:00", "V1", "a2", None, None),
              ("2026-05-20 10:00", "V1", "a3", None, None)])
    lk = _links_for(acc, tx)
    assert "common_source" in _types(lk, "a1", "a2")
    assert not _types(lk, "a1", "a3") and not _types(lk, "a2", "a3"), "15 days apart is not a common source"
    ev = lk.loc[(lk.a == "a1") & (lk.type == "common_source"), "evidence"].iloc[0]
    assert ev[0] == "V1" and set(ev[1:3]) == {"T0000", "T0001"}


def test_common_exit_atm_window_and_exact_crypto_ref():
    acc = _acc(["a1", "a2", "a3"])
    tx = _tx([("2026-05-01 10:00", "a1", "ATM1", "cash", "ATM1"), ("2026-05-01 20:00", "a2", "ATM1", "cash", "ATM1"),
              ("2026-05-04 10:00", "a3", "ATM1", "cash", "ATM1"),
              ("2026-05-01 10:00", "a1", "EX0", "crypto", "EX0-abc"), ("2026-06-20 10:00", "a3", "EX0", "crypto", "EX0-abc")])
    lk = _links_for(acc, tx)
    assert "common_exit" in _types(lk, "a1", "a2")            # same ATM, 10 h apart
    assert "common_exit" not in _types(lk, "a2", "a3")        # same ATM, 2.5 days apart
    assert "common_exit" in _types(lk, "a1", "a3")            # same deposit reference, any time
    ev = lk.loc[(lk.a == "a1") & (lk.b == "a3"), "evidence"].iloc[0]
    assert ev[0] == "EX0-abc"


def test_shared_fingerprint_device_not_ip_alone():
    acc = _acc(["a1", "a2", "a3"], dev=[["D1"], ["D1"], ["D3"]], ip=[["10.0.0"], ["10.0.0"], ["10.0.0"]])
    lk = _links_for(acc, _tx([("2026-05-01", "V9", "a1", None, None)]))
    assert _types(lk, "a1", "a2") == {"shared_fingerprint"}
    assert lk.loc[lk.a == "a1", "evidence"].iloc[0] == ["D1", "10.0.0"]
    assert not _types(lk, "a1", "a3"), "a shared ISP prefix alone is not a fingerprint"


def test_opening_cohort_within_14_days_same_branch():
    acc = _acc(["a1", "a2", "a3"], branch=["BR1", "BR1", "BR1"],
               open=[pd.Timestamp("2026-01-01"), pd.Timestamp("2026-01-10"), pd.Timestamp("2026-02-01")])
    lk = _links_for(acc, _tx([("2026-05-01", "V9", "a1", None, None)]))
    assert _types(lk, "a1", "a2") == {"opening_cohort"}
    assert not _types(lk, "a1", "a3") and not _types(lk, "a2", "a3")


def test_no_link_parallel_to_money_and_links_need_a_candidate():
    acc = _acc(["a1", "a2", "a3", "a4"], dev=[["D1"], ["D1"], ["D2"], ["D2"]])
    tx = _tx([("2026-05-01 10:00", "a1", "a2", "bank_transfer", "a2"),
              ("2026-05-02 10:00", "a1", "a4", "bank_transfer", "a4")])   # a4: 1-hop money neighbour of a1
    lk = _links_for(acc, tx, cands={"a1", "a3"})
    assert not _types(lk, "a1", "a2"), "a1 pays a2: a money edge, never a link"
    assert _types(lk, "a3", "a4") == {"shared_fingerprint"}
    lk2 = _links_for(acc, tx, cands={"a1"})
    assert not _types(lk2, "a3", "a4"), "neither end a candidate"
    lk3 = _links_for(acc, tx[tx.dst_account != "a4"], cands={"a1", "a3"})
    assert not _types(lk3, "a3", "a4"), "a4 outside the scope (candidates + 1-hop money neighbours)"


def test_sync_timing_on_lockstep_hours():
    acc = _acc(["a1", "a2", "a3"])
    rows = []
    for d in range(10):
        for h in (3, 9, 15):
            ts = pd.Timestamp("2026-05-01") + pd.Timedelta(days=d, hours=h)
            rows += [(ts, "V1", "a1", None, None), (ts + pd.Timedelta(minutes=5), "V2", "a2", None, None)]
        rows.append((pd.Timestamp("2026-05-01") + pd.Timedelta(days=d, hours=d % 24), "V3", "a3", None, None))
    tx = _tx(rows)
    money = L.money_edges(tx)
    lk, sync = L.link_edges(acc, tx, {"a1", "a2", "a3"}, money, with_sync_score=True)
    assert "sync_timing" in _types(lk, "a1", "a2")
    assert sync["a1"] >= L.SYNC_MIN_CORR and sync["a3"] < L.SYNC_MIN_CORR
    ev = lk.loc[(lk.a == "a1") & (lk.b == "a2") & (lk.type == "sync_timing"), "evidence"].iloc[0]
    assert ev[0].startswith("corr=") and ev[1] == "coactive_days=10"


def test_ring_stats_on_split_ring():
    nodes, money, links, r_ids, q_ids = _split_ring_graph()
    nodes = nodes.assign(bank="A")
    found = RG.find_rings(nodes, money, links)
    victims = pd.DataFrame([{"src": "V1", "dst": a, "amount": 2000.0, "count": 1, "first_ts": pd.Timestamp("2026-05-01"),
                             "last_ts": pd.Timestamp("2026-05-01"), "median_delay_s": float("nan")} for a in r_ids])
    tx = pd.DataFrame([{"txn_id": "T1", "ts": pd.Timestamp("2026-05-01"), "src_account": "r0", "dst_account": "ATM1",
                        "exit_type": "cash"}])
    st = RG.ring_stats(found, nodes, pd.concat([money, victims], ignore_index=True), tx, links).set_index("ring_id")
    r = st.loc[_ring_of(found, "r0")]
    assert r["size"] == 8 and r.banks == ["A"] and r.exit_types == ["cash"]
    assert r.total_volume == pytest.approx(8 * 2000.0)
    assert r.forwarded_share == pytest.approx(40.0 / 16000.0)     # only the two shop purchases left the ring
    assert r.money_reachable == pytest.approx(16000.0 - 40.0)
    assert r.ring_score == pytest.approx(RG.ring_score([0.7] * 8, r.forwarded_share, [r.mean_link_strength] * 24))
    assert r.band in ("clear", "monitor", "freeze", "escalate")


# ---- hand-built growth rules: stop rule, strong-link join, 5% money share, Leiden split ----

def _money(rows):
    return pd.DataFrame([{"src": s, "dst": d, "amount": float(a), "count": 1, "first_ts": pd.Timestamp("2026-05-01"),
                          "last_ts": pd.Timestamp("2026-05-01"), "median_delay_s": 60.0} for s, d, a in rows],
                        columns=list(L.MONEY_EDGE_COLUMNS))


def _strong_link(a, b):
    """common_source + common_exit: 1 - 0.65 * 0.65 = 0.5775 >= STRONG_LINK."""
    return [{"a": a, "b": b, "type": t, "weight": L.LINK_WEIGHTS[t], "evidence": ["K1"]}
            for t in ("common_source", "common_exit")]


def _region_of(regions, acc):
    return next(r for r in regions if acc in r)


def test_stop_rule_keeps_out_a_node_growth_would_otherwise_add():
    """x has a strong link to a member and 25% of s0's flow: growth adds it unless the stop rule
    fires (clear band AND steady). Fails if stop_mask is ignored."""
    money = _money([("s0", "s1", 1500), ("s1", "s0", 1500), ("s0", "x", 1000)])
    links = pd.DataFrame(_strong_link("s0", "x"))
    assert L.is_strong(links.weight)
    for steady, expect_in in ((True, False), (False, True)):
        nodes = pd.concat([_nodes(["s0", "s1"]), _nodes(["x"], p=0.10, band="clear", steady=steady)],
                          ignore_index=True)
        assert RG.stop_mask(nodes).tolist() == [False, False, steady]
        regions = RG.grow_regions(nodes, money, links)
        assert ("x" in _region_of(regions, "s0")) is expect_in, f"steady={steady}"
        found = RG.find_rings(nodes, money, links)
        assert ("x" in set(found.account_id)) is expect_in, f"steady={steady}"


def test_low_p_account_joins_only_on_a_strong_link():
    """p = 0.10 (< 0.30) with no money edge: one strong link brings it in, one weak link does not."""
    money = _money([("s0", "s1", 1000), ("s1", "s0", 1000)])
    nodes = pd.concat([_nodes(["s0", "s1"]), _nodes(["y"], p=0.10, band="clear")], ignore_index=True)
    strong = pd.DataFrame(_strong_link("s0", "y"))
    assert "y" in _region_of(RG.grow_regions(nodes, money, strong), "s0")
    weak = strong.iloc[:1]
    assert not L.is_strong(weak.weight)
    assert "y" not in _region_of(RG.grow_regions(nodes, money, weak), "s0")
    assert "y" not in _region_of(RG.grow_regions(nodes, money, strong, use_links=False), "s0")
    # The p gate itself: a followable money edge (~26% of s0's flow) and no link keep y out at
    # p 0.10, and let the same account in at p 0.35. Fails if the p >= 0.30 test is dropped.
    empty = pd.DataFrame(columns=list(L.LINK_EDGE_COLUMNS))
    money_y = _money([("s0", "s1", 1000), ("s1", "s0", 1000), ("s0", "y", 700)])
    assert RG.account_flow(money_y)["s0"] and 700 / RG.account_flow(money_y)["s0"] >= L.MONEY_EDGE_MIN_SHARE
    for p_y, expect_in in ((0.10, False), (0.35, True)):
        nodes_y = pd.concat([_nodes(["s0", "s1"]), _nodes(["y"], p=p_y, band="clear", steady=False)],
                            ignore_index=True)
        assert ("y" in _region_of(RG.grow_regions(nodes_y, money_y, empty), "s0")) is expect_in, p_y


def test_money_edge_below_5pct_share_not_followed():
    """z (p 0.35, so the p gate passes) gets 1% of s0's flow: not followed. At ~9% it is.
    z's own flow is dominated by an outside payer, so its edge back to s0 is < 5% too."""
    nodes = pd.concat([_nodes(["s0", "s1"]), _nodes(["z"], p=0.35, band="monitor")], ignore_index=True)
    empty = pd.DataFrame(columns=list(L.LINK_EDGE_COLUMNS))
    for amount, expect_in in ((20, False), (200, True)):
        money = _money([("s0", "s1", 1000), ("s1", "s0", 1000), ("s0", "z", amount), ("V9", "z", 100_000)])
        share = amount / RG.account_flow(money)["s0"]
        assert bool(share >= L.MONEY_EDGE_MIN_SHARE) is expect_in
        regions = RG.grow_regions(nodes, money, empty)
        assert ("z" in _region_of(regions, "s0")) is expect_in, amount


def _two_cliques_touching():
    a = [f"a{i}" for i in range(5)]
    b = [f"b{i}" for i in range(5)]
    rows = [(x, y, 1000) for grp in (a, b) for i, x in enumerate(grp) for y in grp[i + 1:]]
    rows += [("a0", "h", 1000), ("h", "b0", 1000)]        # h touches both rings
    nodes = _nodes(a + b + ["h"])
    return nodes, _money(rows), a, b


def test_leiden_deterministic_and_splits_rings_touching_through_one_node():
    nodes, money, a, b = _two_cliques_touching()
    empty = pd.DataFrame(columns=list(L.LINK_EDGE_COLUMNS))
    regions = RG.grow_regions(nodes, money, empty)
    assert len(regions) == 1, "growth reaches both cliques through h"
    first = RG.split_regions(regions, money, None)
    second = RG.split_regions(regions, money, None)
    pd.testing.assert_frame_equal(first, second)
    pd.testing.assert_frame_equal(RG.find_rings(nodes, money, empty), RG.find_rings(nodes, money, empty))
    ring = dict(zip(first.account_id, first.ring_id))
    assert len({ring[x] for x in a}) == 1 and len({ring[x] for x in b}) == 1
    assert ring["a1"] != ring["b1"], "two rings touching through one node must split"


def test_month_account_scores_ignores_train_months():
    t = L.TEST_START
    scores = pd.DataFrame([
        {"account_id": "A", "scoring_date": t - pd.Timedelta(days=1), "p_mule": 0.99, "band": "escalate"},
        {"account_id": "A", "scoring_date": t + pd.Timedelta(days=3), "p_mule": 0.40, "band": "monitor"},
        {"account_id": "A", "scoring_date": t + pd.Timedelta(days=9), "p_mule": 0.20, "band": "clear"},
        {"account_id": "B", "scoring_date": t - pd.Timedelta(days=30), "p_mule": 0.95, "band": "escalate"},
        {"account_id": "C", "scoring_date": t, "p_mule": 0.70, "band": "freeze"},
    ])
    out = L.test_month_account_scores(scores).set_index("account_id")
    assert set(out.index) == {"A", "C"}, "an account scored only in train months is not a candidate"
    assert out.loc["A", "p_mule"] == pytest.approx(0.40)
    assert out.loc["A", "scoring_date"] == t + pd.Timedelta(days=3)
    assert out.loc["C", "band"] == "freeze"


def test_spine_demo_names_each_network_size():
    """R172 was cut into six pairs and one lone account: the text must not call them all pairs."""
    assert RG._networks_phrase([("a", "b")] * 6 + [("c",)]) == "6 networks of two accounts and 1 network of one account"
    assert RG._networks_phrase([("a", "b")] * 4) == "4 networks of two accounts"


def test_opening_cohort_evidence_is_labelled_and_keeps_both_dates():
    """Same-day openings at one branch through one agent: each key labelled, both dates kept."""
    acc = _acc(["a1", "a2"], branch=["BR1", "BR1"], open=[pd.Timestamp("2026-01-11")] * 2)
    acc["onboarding_agent_id"] = "AG7"
    lk = _links_for(acc, _tx([("2026-05-01", "V9", "a1", None, None)]))
    ev = lk.loc[lk.type == "opening_cohort", "evidence"].iloc[0]
    assert ev == ["agent=AG7", "branch=BR1", "opened=2026-01-11/2026-01-11"]
    acc2 = _acc(["a1", "a2"], branch=["BR1", "BR1"], open=[pd.Timestamp("2026-01-14"), pd.Timestamp("2026-01-08")])
    ev2 = _links_for(acc2, _tx([("2026-05-01", "V9", "a1", None, None)])).evidence.iloc[0]
    assert ev2 == ["branch=BR1", "opened=2026-01-14/2026-01-08"], "dates in a, b order; agent not shared"


def test_sync_pairs_row_blocks_give_the_same_result(monkeypatch):
    """sync_pairs computes its n x n products in row blocks (bounded memory): any block size, one answer."""
    rows = []
    for d in range(10):
        for h in (3, 9, 15):
            ts = pd.Timestamp("2026-05-01") + pd.Timedelta(days=d, hours=h)
            rows += [(ts, "V1", "a1", None, None), (ts + pd.Timedelta(minutes=5), "V2", "a2", None, None),
                     (ts + pd.Timedelta(minutes=9), "V4", "a4", None, None)]
        rows.append((pd.Timestamp("2026-05-01") + pd.Timedelta(days=d, hours=d % 24), "V3", "a3", None, None))
        rows.append((pd.Timestamp("2026-05-01") + pd.Timedelta(days=d, hours=(5 * d) % 24), "V5", "a5", None, None))
    tx = _tx(rows)
    accs = ["a1", "a2", "a3", "a4", "a5"]
    ref_pairs, ref_score = L.sync_pairs(tx, accs)
    assert len(ref_pairs) == 3                                # a1, a2, a4 in lockstep
    for block in (1, 2, 3, 4, 5):
        monkeypatch.setattr(L, "SYNC_BLOCK_ROWS", block)
        pairs, score = L.sync_pairs(tx, accs)
        pd.testing.assert_series_equal(score, ref_score)
        pd.testing.assert_frame_equal(pairs, ref_pairs)
