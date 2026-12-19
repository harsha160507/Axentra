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


# ---- rented vs fresh mules (B1.3 matching rule, DETAILS line 13) ----

def _age_only_auc(world) -> float:
    """ROC AUC of account age alone (younger = more suspicious) at the end of month 4, with the
    baseline's months 1-4 labels (mules of rings not started yet left out)."""
    import numpy as np
    from sklearn.metrics import roc_auc_score
    from eval.baseline import _labels
    acc = world["accounts"]
    y = _labels(world, (1, 2, 3, 4)).reindex(acc.account_id).to_numpy()
    age = (pd.Timestamp("2026-05-01") - acc.open_date).dt.days.to_numpy()
    keep = ~np.isnan(y) & (age >= 0)
    return float(roc_auc_score(y[keep], -age[keep]))


def _ages_at_start(world) -> dict:
    acc = world["accounts"]
    age = (pd.Timestamp("2026-01-01") - acc.open_date).dt.days
    return {"honest": age[~acc.is_mule], "rented": age[acc.mule_kind == "rented"],
            "fresh": age[acc.mule_kind == "fresh"]}


def _check_rented_vs_fresh(world) -> None:
    acc = world["accounts"]
    assert set(acc.loc[acc.is_mule, "mule_kind"]) == set(G.MULE_KINDS)
    assert acc.loc[~acc.is_mule, "mule_kind"].isna().all()
    ages = _ages_at_start(world)
    honest = ages["honest"].median()
    # rented accounts are ordinary customers' accounts: open 1-5 years, honest-like median age
    assert ages["rented"].min() >= G.RENTED_MIN_AGE_DAYS
    assert 0.75 <= ages["rented"].median() / honest <= 1.35, (ages["rented"].median(), honest)
    # fresh accounts are opened for the ring and stay young
    assert ages["fresh"].median() < 0.25 * honest, (ages["fresh"].median(), honest)
    rented = acc[acc.mule_kind == "rented"]
    assert rented.email_pattern.isin(G.RARE_EMAIL_PATTERNS).mean() < 0.05


def _rented_vs_honest_pre_period(world) -> tuple[float, float]:
    """(median pre_period_in ratio rented / honest regular individuals, ROC AUC of pre_period_in
    alone for rented vs those honest accounts). Rented accounts keep the honest income-source mix."""
    from sklearn.metrics import roc_auc_score
    acc = world["accounts"]
    honest = acc[~acc.is_mule & (acc.type == "individual") & (acc.archetype == "regular")]
    rented = acc[acc.mule_kind == "rented"]
    ratio = rented.pre_period_in.median() / honest.pre_period_in.median()
    y = [0] * len(honest) + [1] * len(rented)
    auc = roc_auc_score(y, pd.concat([honest.pre_period_in, rented.pre_period_in]))
    return float(ratio), float(max(auc, 1 - auc))


def test_rented_mules_have_honest_income(small_world):
    ratio, auc = _rented_vs_honest_pre_period(small_world)
    # small world (118 rented): tighter on the AUC than it looks; the old generator gave 0.93 / 0.549
    assert 0.95 <= ratio <= 1.25 and auc <= 0.535, (ratio, auc)


def test_mule_kind_is_ground_truth_only(small_world):
    from core import features as F
    assert "mule_kind" in G.GROUND_TRUTH_COLUMNS and "mule_kind" in F.FORBIDDEN_COLUMNS
    for path in [*(G.ROOT / "core").glob("*.py"), *(G.ROOT / "eval").glob("*.py")]:
        text = path.read_text(encoding="utf-8")
        allowed = 1 if path.parent.name == "core" and path.name == "features.py" else 0
        assert text.count("mule_kind") == allowed, path.name


def test_rented_mules_look_like_honest_accounts_fresh_stay_young(small_world):
    _check_rented_vs_fresh(small_world)


def test_account_age_alone_is_weak(small_world):
    # small world: one large ring of 50-60 members dominates, so a looser bound than full data
    assert _age_only_auc(small_world) <= 0.70


def test_split_shared_pairs_each_keep_a_fresh_member(small_world):
    acc, rings = small_world["accounts"], small_world["rings"]
    kind = acc.set_index("account_id").mule_kind
    ss = rings[rings.evasions.apply(lambda e: "split_shared" in list(e))]
    assert len(ss)
    for r in ss.itertuples():
        mem = sorted(acc.loc[acc.ring_id == r.ring_id, "account_id"])
        for net in G.ring_networks(mem, ["split_shared"]):
            assert (kind[list(net)] == "fresh").any(), (r.ring_id, net)


@pytest.mark.parametrize("scenario", ["split_shared", "split_clean", "two_banks", "all_evasions"])
@pytest.mark.parametrize("seed", [3, 7])
def test_attacker_keeps_mule_kind_and_never_makes_rented_young(small_world, scenario, seed):
    from gen.attacker import apply_scenario
    out = apply_scenario(small_world, scenario, seed=seed)
    before = small_world["accounts"].set_index("account_id")
    after = out["accounts"].set_index("account_id")
    pd.testing.assert_series_equal(after.mule_kind, before.mule_kind)
    rented = before.index[before.mule_kind == "rented"]
    # a rented account already predates the ring, so it keeps its own opening date and branch
    pd.testing.assert_series_equal(after.open_date[rented], before.open_date[rented])
    moved = after.bank[rented] != before.bank[rented]
    same = rented[~moved.to_numpy()]
    pd.testing.assert_series_equal(after.branch_id[same], before.branch_id[same])
    # and never picks up the throwaway email template
    rare_after = after.email_pattern[rented].isin(G.RARE_EMAIL_PATTERNS).sum()
    assert rare_after <= before.email_pattern[rented].isin(G.RARE_EMAIL_PATTERNS).sum()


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


@pytest.mark.full
def test_full_rented_mules_look_like_honest_accounts_fresh_stay_young(full_world):
    _check_rented_vs_fresh(full_world)
    kinds = full_world["accounts"].mule_kind.value_counts()
    assert 0.35 <= kinds["rented"] / kinds.sum() <= 0.6


@pytest.mark.full
def test_full_account_age_alone_is_weak(full_world):
    auc = _age_only_auc(full_world)
    assert auc <= 0.65, f"account age alone separates mules (AUC {auc:.3f}): fix the generator"


@pytest.mark.full
def test_full_rented_mules_have_honest_income(full_world):
    ratio, auc = _rented_vs_honest_pre_period(full_world)
    assert 0.85 <= ratio <= 1.15 and auc <= 0.55, (ratio, auc)
