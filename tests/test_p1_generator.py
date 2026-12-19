"""P1 generator + attacker (B1). Small-world unit tests, then `full` checks on data/."""
import pandas as pd
import pytest

from gen import generator as G

pytestmark = pytest.mark.p1


def test_tables_and_columns(small_world):
    assert set(small_world) == set(G.TABLES)
    for name, cols in [("accounts", G.ACCOUNT_COLUMNS), ("transactions", G.TRANSACTION_COLUMNS),
                       ("rings", G.RING_COLUMNS), ("victims", G.VICTIM_COLUMNS)]:
        missing = set(cols) - set(small_world[name].columns)
        assert not missing, f"{name} missing {missing}"


def test_account_counts_per_bank(small_world, small_cfg):
    counts = small_world["accounts"].bank.value_counts().to_dict()
    assert counts == small_cfg["banks"]
    assert small_world["accounts"].account_id.is_unique


def test_ring_buckets_and_sizes(small_world, small_cfg):
    rings = small_world["rings"]
    for bucket in ("small", "medium", "large"):
        lo, hi = small_cfg["rings"][bucket]["size"]
        n = ((rings["size"] >= lo) & (rings["size"] <= hi)).sum()
        assert n >= small_cfg["rings"][bucket]["count"]
    assert len(rings) == sum(b["count"] for b in small_cfg["rings"].values())


def test_ground_truth_consistent(small_world):
    acc, rings = small_world["accounts"], small_world["rings"]
    assert (acc.is_mule == acc.ring_id.notna()).all()
    sizes = acc[acc.is_mule].groupby("ring_id").size()
    assert (sizes.reindex(rings.ring_id).values == rings["size"].values).all()


def test_split_and_two_bank_only_on_rings_of_4_or_more(small_world, small_cfg):
    rings = small_world["rings"]
    for ev, min_size in small_cfg["evasions"]["min_ring_size"].items():
        has = rings.evasions.apply(lambda e: ev in list(e))
        assert (rings.loc[has, "size"] >= min_size).all(), ev


def test_held_out_only_from_month_5(small_world, small_cfg):
    rings = small_world["rings"]
    ho = rings.archetype.isin(small_cfg["held_out"]["archetypes"]) | rings.evasions.apply(
        lambda e: any(x in list(e) for x in small_cfg["held_out"]["evasions"]))
    assert (rings.loc[ho, "month_introduced"] >= 5).all()
    assert rings.loc[ho, "held_out"].all() and not rings.loc[~ho, "held_out"].any()


def test_spine_scenarios_present_in_small_world(small_world):
    evs = set(e for lst in small_world["rings"].evasions for e in lst)
    assert {"split_shared", "two_banks", "multi_exit", "slow"} <= evs


def test_transaction_volume_and_enums(small_world, small_cfg):
    tx, n_acc = small_world["transactions"], len(small_world["accounts"])
    per = len(tx) / n_acc / small_cfg["months"]
    assert 0.7 * small_cfg["txns_per_account_month"] <= per <= 1.3 * small_cfg["txns_per_account_month"]
    assert set(tx.channel.unique()) <= set(G.CHANNELS)
    exits = tx.exit_type.dropna()
    assert set(exits.unique()) <= set(G.EXIT_TYPES)
    assert tx.loc[tx.exit_type.notna(), "exit_ref"].notna().all()
    assert tx.txn_id.is_unique
    assert ((tx.src_bank != tx.dst_bank) & tx.src_bank.isin(["A", "B"]) & tx.dst_bank.isin(["A", "B"])).any()


def _lookalike_shortfalls(acc, la):
    """B1.3: each lookalike has at least `min_accounts` accounts OR `min_entities` entities.

    Payroll employers and aggregators are one entity per account; households share a home IP and
    device-sharing groups one phone (both first in the list); merchant cliques must meet the account
    rule (their grouping is not in the tables)."""
    grouped = {"household": lambda d: d.ip_prefixes.str[0], "device_sharing": lambda d: d.device_ids.str[0]}
    short = []
    for arch in G.LOOKALIKE_ARCHETYPES:
        d = acc[acc.archetype == arch]
        if arch in grouped:
            entities = grouped[arch](d).nunique()
        elif arch == "merchant_clique":
            entities = 0
        else:
            entities = len(d)
        if not (len(d) >= la["min_accounts"] or entities >= la["min_entities"]):
            short.append((arch, len(d), entities))
    return short


def test_lookalikes_exist(small_world, small_cfg):
    assert not _lookalike_shortfalls(small_world["accounts"], small_cfg["lookalikes"])


def test_deterministic(small_cfg):
    a, b = G.generate(small_cfg), G.generate(small_cfg)
    for t in G.TABLES:
        pd.testing.assert_frame_equal(a[t], b[t])


def test_attacker_eligibility(small_world):
    from gen.attacker import SIZE_GE_4_SCENARIOS, eligible
    rings = small_world["rings"]
    for sc in SIZE_GE_4_SCENARIOS:
        assert (rings.loc[eligible(rings, sc), "size"] >= 4).all(), sc
    assert eligible(rings, "plain").all()


def test_attacker_keeps_victims_and_amounts(small_world):
    from gen.attacker import apply_scenario
    out = apply_scenario(small_world, "split_shared", seed=1)
    pd.testing.assert_frame_equal(
        out["victims"].sort_values("victim_id").reset_index(drop=True)[["victim_id", "total_amount"]],
        small_world["victims"].sort_values("victim_id").reset_index(drop=True)[["victim_id", "total_amount"]])


def test_split_shared_pairs_never_pay_each_other(small_world):
    from gen.attacker import apply_scenario
    out = apply_scenario(small_world, "split_shared", seed=1)
    acc, tx = out["accounts"], out["transactions"]
    ring = out["rings"][out["rings"].evasions.apply(lambda e: "split_shared" in list(e))].iloc[0]
    members = set(acc.loc[acc.ring_id == ring.ring_id, "account_id"])
    inner = tx[tx.src_account.isin(members) & tx.dst_account.isin(members)]
    # pay graph inside the ring must split into components of at most 2 accounts
    import networkx as nx
    g = nx.Graph()
    g.add_nodes_from(members)
    g.add_edges_from(zip(inner.src_account, inner.dst_account))
    assert max(len(c) for c in nx.connected_components(g)) <= 2


def _txns_before_open(world) -> int:
    opened = world["accounts"].set_index("account_id").open_date
    tx = world["transactions"]
    n = 0
    for col in ("src_account", "dst_account"):
        od = tx[col].map(opened)
        n += int((od.notna() & (tx.ts < od)).sum())
    return n


def _split_clean_crossings(world) -> list:
    """(ring, trace, value) for every device, IP prefix, rare email pattern, exit_ref or victim that
    members of two different pairs of a split_clean ring have in common. Pairs are consecutive
    members in account-id order (`ring_networks`), as both the generator and the attacker cut them."""
    acc, tx, rings = world["accounts"], world["transactions"], world["rings"]
    by_id = tx.set_index("txn_id")
    out = []
    for r in rings[rings.evasions.apply(lambda e: "split_clean" in list(e))].itertuples():
        mem = acc[acc.ring_id == r.ring_id].sort_values("account_id")
        ids = set(mem.account_id)
        pair = {a: i for i, net in enumerate(G.ring_networks(list(mem.account_id), ["split_clean"])) for a in net}
        seen: dict = {}
        for a, devs, ips, mail in zip(mem.account_id, mem.device_ids, mem.ip_prefixes, mem.email_pattern):
            for d in devs:
                seen.setdefault(("device", d), set()).add(pair[a])
            for ip in ips:
                seen.setdefault(("ip", ip), set()).add(pair[a])
            if mail in G.RARE_EMAIL_PATTERNS:
                seen.setdefault(("email", mail), set()).add(pair[a])
        flow = by_id.loc[list(r.txn_ids)]
        for s, d, ref in zip(flow.src_account, flow.dst_account, flow.exit_ref):
            if s in ids and pd.notna(ref):
                seen.setdefault(("exit", ref), set()).add(pair[s])
            elif d in ids:
                seen.setdefault(("victim", s), set()).add(pair[d])
        out += [(r.ring_id, kind, val) for (kind, val), ps in seen.items() if len(ps) > 1]
    return out


def test_no_txn_before_open_date(small_world):
    assert _txns_before_open(small_world) == 0


def test_amounts_positive(small_world):
    assert (small_world["transactions"].amount >= 1).all()


def test_split_clean_pairs_share_nothing(small_world):
    assert (small_world["rings"].evasions.apply(lambda e: "split_clean" in list(e))).any()
    assert _split_clean_crossings(small_world) == []


@pytest.mark.parametrize("scenario", ["plain", "split_shared", "split_clean", "two_banks", "multi_exit",
                                      "slow_days", "slow_weeks", "slow_months", "all_evasions"])
def test_attacker_no_txn_before_open_and_amounts_positive(small_world, scenario):
    from gen.attacker import apply_scenario
    out = apply_scenario(small_world, scenario, seed=3)
    assert _txns_before_open(out) == 0
    assert (out["transactions"].amount >= 1).all()
    assert out["transactions"].txn_id.is_unique
    kept = set(out["transactions"].txn_id)
    assert all(t in kept for ids in out["rings"].txn_ids for t in ids)


def _branch_bank_mismatches(world) -> int:
    acc = world["accounts"]
    return int(((acc.branch_id.str[0] != acc.bank) | (acc.onboarding_agent_id.str[0] != acc.bank)).sum())


def test_branch_matches_bank(small_world):
    assert _branch_bank_mismatches(small_world) == 0


@pytest.mark.parametrize("seed", [3, 7])
def test_attacker_branch_matches_bank(small_world, seed):
    """A member moved to the other bank opens at a branch and with an agent of its new bank."""
    from gen.attacker import SCENARIOS, apply_scenario
    branches = {b: set(small_world["accounts"].loc[small_world["accounts"].bank == b, "branch_id"]) for b in "AB"}
    for sc in SCENARIOS:
        acc = apply_scenario(small_world, sc, seed=seed)["accounts"]
        assert _branch_bank_mismatches({"accounts": acc}) == 0, sc
        assert all(br in branches[b] for b, br in zip(acc.bank, acc.branch_id)), sc
        assert (acc.onboarding_agent_id.str[4:7] == acc.branch_id.str[-3:]).all(), sc


def test_attacker_split_clean_pairs_share_nothing(small_world):
    from gen.attacker import apply_scenario
    for seed in (3, 7):
        assert _split_clean_crossings(apply_scenario(small_world, "split_clean", seed=seed)) == []


# ---- full data (gate) ----

@pytest.mark.full
def test_full_counts_match_b1_1(full_world):
    acc, rings, tx = full_world["accounts"], full_world["rings"], full_world["transactions"]
    assert len(acc) == 40000 and acc.bank.value_counts().to_dict() == {"A": 24000, "B": 16000}
    assert len(rings) == 264
    assert 2_000_000 <= len(tx) <= 2_800_000
    assert 2000 <= acc.is_mule.sum() <= 2800


@pytest.mark.full
def test_full_every_attacker_cell_has_30_rings(full_world):
    from gen.attacker import COUNT_ONLY_SCENARIOS, SCENARIOS, eligible
    rings = full_world["rings"]
    for sc in SCENARIOS:
        if sc in COUNT_ONLY_SCENARIOS or sc.startswith(("merchant_hub", "held_out")):
            continue
        assert eligible(rings, sc).sum() >= 30, sc


@pytest.mark.full
def test_full_lookalikes_meet_minimum(full_world, full_cfg):
    assert not _lookalike_shortfalls(full_world["accounts"], full_cfg["lookalikes"])


@pytest.mark.full
def test_full_baseline_not_near_perfect(full_world):
    from eval.baseline import TOO_EASY_AUC, baseline_auc
    auc = baseline_auc(full_world, months=(1, 2, 3, 4))
    assert auc < TOO_EASY_AUC, f"baseline AUC {auc:.3f}: generator too easy, fix the generator"


@pytest.mark.full
def test_full_planted_world_is_consistent(full_world):
    assert _txns_before_open(full_world) == 0
    assert (full_world["transactions"].amount >= 1).all()
    assert _branch_bank_mismatches(full_world) == 0
    assert _split_clean_crossings(full_world) == []
