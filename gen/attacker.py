"""Adaptive attacker: re-generate the planted rings under each evasion scenario (B1.4, B8.3).

Phase 1 (evasions on generated rings) and phase 6 (scenario re-runs for the attacker table).
Same victims and amounts, new structure.
"""
from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pandas as pd

from gen import generator as G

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


MIN_SPLIT_SIZE = 4
SIZE_BUCKETS = {"size_3_5": (3, 5), "size_6_20": (6, 20), "size_50_100": (50, 100)}
# rows that read the planted world as it is (grouped by size, held-out archetype, merchant hubs)
PASSTHROUGH_SCENARIOS = tuple(SIZE_BUCKETS) + ("held_out_trading_wash", "merchant_hub_passports_off",
                                               "merchant_hub_passports_on")


def eligible(rings, scenario: str):
    """Boolean Series over `rings`: which planted rings this scenario may use."""
    if scenario not in SCENARIOS:
        raise KeyError(f"unknown scenario {scenario!r}")
    size = rings["size"]
    if scenario in SIZE_GE_4_SCENARIOS:
        return size >= MIN_SPLIT_SIZE
    if scenario in SIZE_BUCKETS:
        lo, hi = SIZE_BUCKETS[scenario]
        return (size >= lo) & (size <= hi)
    if scenario == "held_out_trading_wash":
        return rings["archetype"] == "trading_wash"
    if scenario.startswith("merchant_hub"):
        return pd.Series(False, index=rings.index)   # these rows use lookalike merchants, not rings
    return pd.Series(True, index=rings.index)       # plain, multi_exit, slow_*


def scenario_evasions(scenario: str, rng: np.random.Generator) -> tuple[list, str | None, list]:
    """(evasions, slow_level, shared_traces) a ring gets when rebuilt under `scenario`."""
    def traces():
        k = int(rng.integers(2, 5))
        return sorted(rng.choice(G.SPLIT_TRACES, size=k, replace=False).tolist(), key=G.SPLIT_TRACES.index)

    if scenario == "plain":
        return [], None, []
    if scenario.startswith("slow_"):
        return ["slow"], scenario.split("_", 1)[1], []
    if scenario == "split_shared":
        return ["split_shared"], None, traces()
    if scenario == "all_evasions":
        return ["split_shared", "two_banks", "multi_exit", "slow"], str(rng.choice(G.SLOW_LEVELS)), traces()
    return [scenario], None, []


def _clock():
    cfg = G.load_config("full")
    start = pd.Timestamp(cfg["start_date"])
    return start, int(G._month_bounds(start, int(cfg["months"]))[-1])


def apply_scenario(tables: dict, scenario: str, seed: int) -> dict:
    """Return new tables with every eligible ring rebuilt under `scenario`.

    Victims and their payment amounts are unchanged; only ring structure, exits and timing move.
    """
    if scenario not in SCENARIOS:
        raise KeyError(f"unknown scenario {scenario!r}")
    out = {k: v.copy() for k, v in tables.items()}
    if scenario in PASSTHROUGH_SCENARIOS:
        return out
    rng = np.random.default_rng(seed)
    start, T = _clock()
    acc, tx, rings, victims = out["accounts"], out["transactions"], out["rings"], out["victims"]
    acc = acc.reset_index(drop=True)
    elig = eligible(rings, scenario).to_numpy()

    def seen(channel, pred=None):
        sel = tx[tx.channel == channel]
        vals = sel.dst_account if pred is None else sel.dst_account[pred(sel)]
        return np.array(sorted(vals.dropna().unique()), dtype=object)

    env = SimpleNamespace(
        T=T, atms=seen("ATM"), exchanges=seen("CRYPTO"), wallets=seen("WALLET"),
        colluding=seen("QR", lambda d: d.dst_bank == "external"))

    drop = set(t for ids in rings.loc[elig, "txn_ids"] for t in ids)
    tx = tx[~tx.txn_id.isin(drop)]
    # each account's first remaining (background) transaction, in seconds from month 1
    t_s = ((tx.ts - start).dt.total_seconds()).round().astype(np.int64)
    first_seen = pd.concat([t_s.groupby(tx.src_account).min(), t_s.groupby(tx.dst_account).min()]).groupby(level=0).min()
    ip_pool = np.array(sorted({x for row in acc.ip_prefixes for x in row}), dtype=object)

    def day_floor(sec: int) -> np.datetime64:
        return np.datetime64(start + pd.Timedelta(seconds=sec // G.DAY * G.DAY), "ns")

    ids = acc.account_id.to_numpy(dtype=object)
    pos = pd.Series(np.arange(len(acc)), index=ids)
    bank = acc.bank.to_numpy(dtype=object).copy()
    devices = [list(d) for d in acc.device_ids]
    ips = [list(x) for x in acc.ip_prefixes]
    open_date = acc.open_date.to_numpy().copy()
    branch = acc.branch_id.to_numpy(dtype=object).copy()
    agent = acc.onboarding_agent_id.to_numpy(dtype=object).copy()
    email = acc.email_pattern.to_numpy(dtype=object).copy()
    # rented / fresh is kept: a rented member is never reopened young, never joins a cohort
    kind = (acc.mule_kind.to_numpy(dtype=object) if "mule_kind" in acc
            else np.full(len(acc), None, dtype=object))
    # the branches each bank really has (the generator's numbering), so a redrawn branch is a real one
    branch_nos = {bk: np.array(sorted({int(x.split("-BR")[1]) for x in branch if x.startswith(f"{bk}-")}), dtype=np.int64)
                  for bk in ("A", "B")}

    def new_branch(bk: str, agent_no: int | None = None) -> tuple[str, str]:
        br = int(branch_nos[bk][int(rng.integers(0, len(branch_nos[bk])))])
        a = int(rng.integers(0, 3)) if agent_no is None else agent_no
        return f"{bk}-BR{br:03d}", f"{bk}-AG{br:03d}{a}"
    changed_dev: list[int] = []

    v = victims.copy()
    v["first_s"] = ((v.first_payment_ts - start).dt.total_seconds()).round().astype(np.int64)
    v["interval_s"] = (v.interval_days * G.DAY).round().astype(np.int64)
    by_ring = {rid: g for rid, g in v.groupby("ring_id", sort=False)}
    members_of = {rid: g.index.to_numpy() for rid, g in acc[acc.ring_id.notna()].groupby("ring_id", sort=False)}

    buf = G._Tx()
    new_ev, new_slow, new_tr, new_held = [], [], [], []
    for i, r in enumerate(rings.itertuples(index=False)):
        if not elig[i]:
            new_ev.append(list(r.evasions)); new_slow.append(r.slow_level)
            new_tr.append(list(r.shared_traces)); new_held.append(bool(r.held_out))
            continue
        evs, level, traces = scenario_evasions(scenario, rng)
        m = members_of[r.ring_id]
        first_s = int((r.first_inflow_ts - start).total_seconds())
        # where members bank
        was = bank[m].copy()
        if "two_banks" in evs:
            a = "A" if rng.random() < 0.5 else "B"
            b = "B" if a == "A" else "A"
            bank[m] = [a if j % 2 == 0 else b for j in range(len(m))]
        else:
            bank[m] = bank[m[0]]
        # a member that moved bank opens at a branch of its new bank; members that shared a branch
        # and agent (an opening cohort) move together, so cohorts stay cohorts
        moved_to: dict = {}
        for j in m[bank[m] != was]:
            key = (bank[j], branch[j], agent[j])
            if key not in moved_to:
                moved_to[key] = new_branch(bank[j])
            branch[j], agent[j] = moved_to[key]
        nets = G.ring_networks(m, evs)
        if "split_clean" in evs:                       # no trace shared across pairs
            for j in m:
                rented = kind[j] == "rented"
                devices[j] = [f"D{G._hex(rng, 1)[0]}"]
                ips[j] = [ip_pool[int(rng.integers(0, len(ip_pool)))]]
                email[j] = (G.common_email(rng) if rented or rng.random() >= 0.01
                            else str(rng.choice(G.RARE_EMAIL_PATTERNS)))
                # opened before the ring's first inflow and before anything the account already did
                anchor = min(first_s, int(first_seen.get(ids[j], first_s)))
                if rented and open_date[j] <= day_floor(anchor):
                    continue                           # a rented account keeps its own (old) opening
                lo = G.RENTED_MIN_AGE_DAYS if rented else 30
                days = int(rng.integers(lo, 5 * 365))
                open_date[j] = day_floor(anchor - days * G.DAY)
                branch[j], agent[j] = new_branch(bank[j])
            G.separate_pairs(nets, devices, ips, email, ip_pool, rng)
            changed_dev.extend(m.tolist())
        if "devices" in traces:
            d = f"D{G._hex(rng, 1)[0]}"
            ip = ip_pool[int(rng.integers(0, len(ip_pool)))]
            for net in nets:
                j = G.operator_member(net, kind)
                devices[j] = [d] + [x for x in devices[j] if x != d]
                ips[j] = [ip] + [x for x in ips[j] if x != ip]
                changed_dev.append(int(j))
        if "onboarding" in traces:
            when = first_s - int(rng.integers(21, 70)) * G.DAY
            for bk in ("A", "B"):
                sel = m[(bank[m] == bk) & (kind[m] != "rented")]
                if len(sel) == 0:
                    continue
                branch[sel], agent[sel] = new_branch(bk, agent_no=0)
                for j in sel:
                    open_date[j] = day_floor(when + int(rng.integers(0, 14 * G.DAY)))
        spec = {"index": i, "archetype": r.archetype, "evasions": evs, "slow_level": level, "shared_traces": traces}
        G.ring_flow(env, spec, ids[m], by_ring[r.ring_id], rng, buf)
        new_ev.append(evs); new_slow.append(level); new_tr.append(traces)
        new_held.append(r.archetype in G.HELD_OUT_ARCHETYPES or "split_clean" in evs)

    acc["bank"] = bank
    acc["device_ids"] = pd.Series(devices, dtype=object)
    acc["ip_prefixes"] = pd.Series(ips, dtype=object)
    acc["open_date"] = open_date
    acc["branch_id"] = branch
    acc["onboarding_agent_id"] = agent
    acc["email_pattern"] = email

    # as in the generator, no money moves through an account before it was opened: a cohort
    # member's background rows from before its (new) opening day are dropped
    opened = pd.Series(open_date, index=ids)
    for col in ("src_account", "dst_account"):
        od = tx[col].map(opened)
        tx = tx[od.isna() | (tx.ts >= od)]

    new = buf.frame().sort_values(["ts", "src", "dst", "amount"], kind="mergesort").reset_index(drop=True)
    offset = int(tables["transactions"].txn_id.str[1:].astype(np.int64).max()) + 1 if len(tables["transactions"]) else 0
    new = G._finish_transactions(new, ids, bank, devices, ips, rng, start, id_offset=offset)
    ring_txns = new.groupby("ring").txn_id.apply(list)
    new = new.drop(columns="ring")

    # banks and paying devices follow the (possibly) moved accounts
    bank_of = pd.Series(bank, index=ids)
    tx = tx.copy()
    tx["src_bank"] = tx.src_account.map(bank_of).fillna("external").to_numpy()
    tx["dst_bank"] = tx.dst_account.map(bank_of).fillna("external").to_numpy()
    if changed_dev:
        moved = tx.src_account.isin(set(ids[changed_dev]))
        si = tx.loc[moved, "src_account"].map(pos).to_numpy()
        tx.loc[moved, "device_id"] = [devices[j][0] for j in si]
        tx.loc[moved, "ip_prefix"] = [ips[j][0] for j in si]

    allt = pd.concat([tx, new], ignore_index=True)
    allt = allt.sort_values(["ts", "txn_id"], kind="mergesort").reset_index(drop=True)

    rings = rings.copy()
    rings["evasions"] = new_ev
    rings["slow_level"] = new_slow
    rings["shared_traces"] = new_tr
    rings["held_out"] = new_held
    rings["txn_ids"] = [list(ring_txns.get(i, [])) if elig[i] else list(t) for i, t in enumerate(rings.txn_ids)]
    out.update(accounts=acc, transactions=allt, rings=rings)
    return out
