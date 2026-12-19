"""Seed growth, Leiden split and ring score (B7). Phase 3.

No size parameter anywhere: a 3-account ring and a 100-account ring come out of the same steps.
"""
from __future__ import annotations

from collections import deque
from pathlib import Path

import numpy as np
import pandas as pd

from core.links import MONEY_EDGE_MIN_SHARE, STRONG_LINK, combine_links
from core.score import BANDS, MONITOR_LOW, band_of

RING_SCORE_WEIGHTS = {"member_p": 0.5, "forwarded_share": 0.3, "link_strength": 0.2}
LEIDEN_SEED = 0
STEADY_MIN = 0.5          # steady_history (1 - weekly CV over 12 weeks) >= this = steady (CV <= 0.5)

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
RESULTS_DIR = ROOT / "results"
SPINE_DEMO = RESULTS_DIR / "spine_demo.md"
RING_STATS_COLUMNS = ("ring_id", "size", "banks", "density", "total_volume", "money_reachable", "exit_types",
                      "first_inflow_ts", "mean_p", "forwarded_share", "mean_link_strength", "ring_score", "band")

# `nodes` columns used by growth: account_id, p_mule, band, steady_history, payroll_regular,
# is_passport_merchant. Stop rule: clear band AND (steady_history OR passport OR payroll_regular).


def _flag(col: pd.Series) -> np.ndarray:
    if col.dtype == bool:
        return col.to_numpy()
    return (pd.to_numeric(col, errors="coerce").fillna(0) >= 1).to_numpy()


def stop_mask(nodes: pd.DataFrame) -> np.ndarray:
    """B7.1 stop(b): clear band AND (steady_history OR passport merchant OR payroll_regular)."""
    steady = nodes.steady_history
    steady = steady.to_numpy() if steady.dtype == bool else \
        (pd.to_numeric(steady, errors="coerce").fillna(0) >= STEADY_MIN).to_numpy()
    passport = _flag(nodes.is_passport_merchant) if "is_passport_merchant" in nodes else False
    payroll = _flag(nodes.payroll_regular) if "payroll_regular" in nodes else False
    return (nodes.band.to_numpy() == "clear") & (steady | passport | payroll)


def account_flow(money: pd.DataFrame) -> pd.Series:
    """Each account's total flow: everything it sent plus everything it received."""
    return pd.concat([money.groupby("src").amount.sum(), money.groupby("dst").amount.sum()]).groupby(level=0).sum()


def _pair_amounts(money: pd.DataFrame, ids: set) -> pd.DataFrame:
    """Undirected money between two node accounts: a, b (a < b), amount (both directions)."""
    m = money[money.src.isin(ids) & money.dst.isin(ids) & (money.src != money.dst)]
    s, d = m.src.to_numpy(dtype=object), m.dst.to_numpy(dtype=object)
    lo, hi = np.where(s < d, s, d), np.where(s < d, d, s)
    return (pd.DataFrame({"a": lo, "b": hi, "amount": m.amount.to_numpy()})
            .groupby(["a", "b"], sort=True, as_index=False).amount.sum())


def _strengths(links: pd.DataFrame | None, ids: set) -> pd.DataFrame:
    if links is None or len(links) == 0:
        return pd.DataFrame(columns=["a", "b", "strength"])
    lk = links[links.a.isin(ids) & links.b.isin(ids)]
    if "strength" in lk.columns:
        return lk[["a", "b", "strength"]]
    return combine_links(lk)[["a", "b", "strength"]]


def grow_regions(nodes, money, links, use_links: bool = True) -> list[set[str]]:
    """B7.1: grow from every seed (band >= monitor) along money edges (>= 5% share) and strong links."""
    nodes = nodes.drop_duplicates("account_id")
    ids = nodes.account_id.to_numpy(dtype=object)
    idset = set(ids)
    p = dict(zip(ids, nodes.p_mule.astype(float)))
    stopped = dict(zip(ids, stop_mask(nodes)))
    flow = account_flow(money)

    # directed steps a -> b with the money share of a's flow and the link strength
    pairs = _pair_amounts(money, idset)
    steps = pd.concat([pairs.rename(columns={"a": "x", "b": "y"}), pairs.rename(columns={"a": "y", "b": "x"})],
                      ignore_index=True)
    steps["share"] = steps.amount / steps.x.map(flow).to_numpy()
    steps["strength"] = 0.0
    if use_links:
        st = _strengths(links, idset)
        if len(st):
            ls = pd.concat([st.rename(columns={"a": "x", "b": "y"}), st.rename(columns={"a": "y", "b": "x"})],
                           ignore_index=True).assign(share=0.0, amount=0.0)
            steps = pd.concat([steps, ls[["x", "y", "amount", "share", "strength"]]], ignore_index=True)
            steps = steps.groupby(["x", "y"], sort=False, as_index=False).agg(
                share=("share", "max"), strength=("strength", "max"))
    strong = steps.strength.to_numpy() >= STRONG_LINK
    follow = (steps.share.to_numpy() >= MONEY_EDGE_MIN_SHARE) | strong
    y = steps.y.to_numpy(dtype=object)
    p_y = np.array([p[b] for b in y], dtype=float)
    stop_y = np.array([stopped[b] for b in y], dtype=bool)
    ok = follow & ~stop_y & ((p_y >= MONITOR_LOW) | strong)
    adj: dict[str, list[str]] = {}
    for a, b in zip(steps.x.to_numpy(dtype=object)[ok], y[ok]):
        adj.setdefault(a, []).append(b)

    band_rank = {b: i for i, b in enumerate(BANDS)}
    seeds = sorted(a for a, band in zip(ids, nodes.band) if band_rank.get(band, 0) >= band_rank["monitor"])
    covered: set[str] = set()
    regions: list[set[str]] = []
    for s in seeds:
        if s in covered:
            continue
        ring, frontier = {s}, deque([s])
        while frontier:
            a = frontier.popleft()
            for b in adj.get(a, ()):
                if b not in ring:
                    ring.add(b)
                    frontier.append(b)
        covered |= ring
        regions.append(ring)
    return regions


def _graph_edges(members: set, money, links, use_links: bool) -> pd.DataFrame:
    """Undirected weighted edges among `members`: money weight = amount share (the larger of the two
    ends' shares), link weight = combined link strength.

    Only the edges growth can follow go in: money edges with share >= 5% and strong links. The
    union holds thousands of accounts, and hundreds of thousands of weak links plus everyday small
    payments would otherwise glue separate rings into blobs (modularity's resolution limit)."""
    flow = account_flow(money)
    pairs = _pair_amounts(money, members)
    share = np.maximum(pairs.amount / pairs.a.map(flow).to_numpy(), pairs.amount / pairs.b.map(flow).to_numpy())
    keep = share.to_numpy() >= MONEY_EDGE_MIN_SHARE
    edges = [pd.DataFrame({"a": pairs.a[keep], "b": pairs.b[keep], "w": share.to_numpy()[keep]})]
    if use_links:
        st = _strengths(links, members)
        st = st[st.strength >= STRONG_LINK]
        if len(st):
            edges.append(pd.DataFrame({"a": st.a.to_numpy(), "b": st.b.to_numpy(), "w": st.strength.to_numpy()}))
    e = pd.concat(edges, ignore_index=True)
    return e.groupby(["a", "b"], sort=True, as_index=False).w.sum()


def _leiden(members: list, edges: pd.DataFrame, seed: int) -> list[list[str]]:
    import igraph as ig
    import leidenalg
    index = {a: i for i, a in enumerate(members)}
    g = ig.Graph(n=len(members), edges=list(zip(edges.a.map(index), edges.b.map(index))), directed=False)
    g.es["weight"] = edges.w.astype(float).tolist()
    part = leidenalg.find_partition(g, leidenalg.ModularityVertexPartition, weights="weight", seed=seed)
    return [[members[i] for i in comm] for comm in part]


def _split(regions, money, links, seed: int, use_links: bool) -> pd.DataFrame:
    members = sorted(set().union(*regions)) if regions else []
    rows: list[list[str]] = []
    if members:
        edges = _graph_edges(set(members), money, links, use_links)
        # one ring is at least two accounts: a lone account stays an account alert
        rows = [sorted(c) for c in _leiden(members, edges, seed) if len(c) >= 2]
    rows.sort(key=lambda c: c[0])
    out = [(f"FR{i:04d}", a) for i, comm in enumerate(rows, start=1) for a in comm]
    return pd.DataFrame(out, columns=["ring_id", "account_id"])


def split_regions(regions, money, links, seed: int = LEIDEN_SEED):
    """B7.2: Leiden (ModularityVertexPartition) on the union -> DataFrame ring_id, account_id."""
    return _split(regions, money, links, seed, use_links=links is not None and len(links) > 0)


def find_rings(nodes, money, links, use_links: bool = True, seed: int = LEIDEN_SEED):
    """grow_regions + split_regions -> DataFrame ring_id, account_id."""
    regions = grow_regions(nodes, money, links, use_links=use_links)
    return _split(regions, money, links, seed, use_links=use_links)


def ring_score(member_p, forwarded_share: float, link_strengths) -> float:
    """B7.3: 0.5 mean(member p) + 0.3 forwarded share + 0.2 mean(inner link strength). Size-free."""
    p = np.asarray(list(member_p), dtype=float)
    ls = np.asarray(list(link_strengths), dtype=float)
    w = RING_SCORE_WEIGHTS
    return float(w["member_p"] * (p.mean() if len(p) else 0.0)
                 + w["forwarded_share"] * float(np.clip(forwarded_share, 0.0, 1.0))
                 + w["link_strength"] * (ls.mean() if len(ls) else 0.0))


def ring_stats(rings, nodes, money, transactions, links=None):
    """Per ring: size, banks, density, total_volume, money_reachable, exit_types, first_inflow_ts,
    ring_score, band.

    `total_volume` = money that came into the ring from outside, `money_reachable` = what of it has
    not left the ring yet, `forwarded_share` = out / in (capped at 1). `links` (optional) gives the
    inner link strengths; without it the link term is 0."""
    if len(rings) == 0:
        return pd.DataFrame(columns=list(RING_STATS_COLUMNS))
    rmap = dict(zip(rings.account_id, rings.ring_id))
    m = money.assign(rs=money.src.map(rmap), rd=money.dst.map(rmap))
    inflow = m[m.rd.notna() & (m.rs != m.rd)].groupby("rd").amount.sum()
    outflow = m[m.rs.notna() & (m.rs != m.rd)].groupby("rs").amount.sum()
    inner_pairs = m[m.rs.notna() & (m.rs == m.rd) & (m.src != m.dst)]
    s, d = inner_pairs.src.to_numpy(dtype=object), inner_pairs.dst.to_numpy(dtype=object)
    inner_pairs = pd.DataFrame({"ring_id": inner_pairs.rs.to_numpy(), "a": np.where(s < d, s, d),
                                "b": np.where(s < d, d, s)}).drop_duplicates()
    if links is not None and len(links):
        st = links if "strength" in links.columns else combine_links(links)
        st = st.assign(ra=st.a.map(rmap), rb=st.b.map(rmap))
        st = st[st.ra.notna() & (st.ra == st.rb)]
        link_str = st.groupby("ra").strength.apply(list)
        inner_pairs = pd.concat([inner_pairs, pd.DataFrame({"ring_id": st.ra, "a": st.a, "b": st.b})]).drop_duplicates()
    else:
        link_str = pd.Series(dtype=object)
    connected = inner_pairs.drop_duplicates(["ring_id", "a", "b"]).groupby("ring_id").size()

    t = transactions
    ts_, td_ = t.src_account.map(rmap), t.dst_account.map(rmap)
    exits = t[ts_.notna() & (ts_ != td_) & t.exit_type.notna()].assign(r=ts_)
    exit_types = exits.groupby("r").exit_type.agg(lambda x: sorted(set(x)))
    first_in = t[td_.notna() & (ts_ != td_)].assign(r=td_).groupby("r").ts.min()

    nd = nodes.drop_duplicates("account_id").set_index("account_id")
    p = rings.account_id.map(nd.p_mule)
    if "bank" in nd.columns:
        bank = rings.account_id.map(nd.bank)
    else:
        b = pd.concat([t[["src_account", "src_bank"]].set_axis(["account_id", "bank"], axis=1),
                       t[["dst_account", "dst_bank"]].set_axis(["account_id", "bank"], axis=1)])
        b = b[b.bank != "external"].drop_duplicates("account_id").set_index("account_id").bank
        bank = rings.account_id.map(b)
    grp = rings.assign(p=p.to_numpy(), bank=bank.to_numpy()).groupby("ring_id", sort=True)

    rows = []
    for rid, g in grp:
        n = len(g)
        i, o = float(inflow.get(rid, 0.0)), float(outflow.get(rid, 0.0))
        fwd = min(o / i, 1.0) if i > 0 else 0.0
        ls = link_str.get(rid, [])
        score = ring_score(g.p.fillna(0.0), fwd, ls)
        rows.append({"ring_id": rid, "size": n, "banks": sorted(set(g.bank.dropna())),
                     "density": float(connected.get(rid, 0)) / (n * (n - 1) / 2) if n > 1 else 0.0,
                     "total_volume": i, "money_reachable": max(i - o, 0.0),
                     "exit_types": exit_types.get(rid, []), "first_inflow_ts": first_in.get(rid, pd.NaT),
                     "mean_p": float(g.p.mean()), "forwarded_share": fwd,
                     "mean_link_strength": float(np.mean(ls)) if len(ls) else 0.0,
                     "ring_score": score, "band": band_of(score)})
    return pd.DataFrame(rows, columns=list(RING_STATS_COLUMNS))


# --------------------------------------------------------------------------------------------
# pipeline step


def node_table(acc_scores: pd.DataFrame, accounts: pd.DataFrame, features: pd.DataFrame | None = None,
               passports=None) -> pd.DataFrame:
    """Growth nodes: one row per account at its strongest test-month day (account_id, p_mule, band,
    bank, steady_history, payroll_regular, is_passport_merchant). The counter-evidence flags come from
    the features of that same day; the passport is neutral (False) until P4."""
    nodes = acc_scores[["account_id", "scoring_date", "p_mule", "band"]].merge(
        accounts[["account_id", "bank"]], on="account_id", how="left")
    if features is not None:
        f = features[["account_id", "scoring_date", "steady_history", "payroll_regular"]]
        nodes = nodes.merge(f, on=["account_id", "scoring_date"], how="left")
    for c in ("steady_history", "payroll_regular"):
        if c not in nodes:
            nodes[c] = np.nan
    nodes["steady_history"] = pd.to_numeric(nodes.steady_history, errors="coerce").fillna(0) >= STEADY_MIN
    nodes["payroll_regular"] = pd.to_numeric(nodes.payroll_regular, errors="coerce").fillna(0) >= 1
    nodes["is_passport_merchant"] = False
    if passports is not None and len(passports):
        nodes["is_passport_merchant"] = nodes.account_id.isin(set(passports.merchant_id))
    return nodes


def recovery(found: pd.DataFrame, accounts: pd.DataFrame, rings: pd.DataFrame, min_jaccard: float = 0.5):
    """Evaluation only (ground truth): per planted ring, the best Jaccard overlap with a found ring
    and how many found rings hold its members. Never an input to links or growth."""
    mem = accounts.loc[accounts.ring_id.notna(), ["account_id", "ring_id"]].rename(columns={"ring_id": "planted"})
    j = mem.merge(found, on="account_id", how="left")
    size_p = mem.groupby("planted").size()
    size_f = found.groupby("ring_id").size()
    inter = j.dropna(subset=["ring_id"]).groupby(["planted", "ring_id"]).size().rename("inter").reset_index()
    inter["jaccard"] = inter.inter / (inter.planted.map(size_p) + inter.ring_id.map(size_f) - inter.inter)
    best = inter.sort_values("jaccard", ascending=False).drop_duplicates("planted").set_index("planted")
    out = rings[["ring_id", "size", "evasions", "held_out", "last_active_ts"]].set_index("ring_id")
    out["best_found"] = best.ring_id
    out["jaccard"] = best.jaccard.reindex(out.index).fillna(0.0)
    out["n_found"] = j.dropna(subset=["ring_id"]).groupby("planted").ring_id.nunique().reindex(out.index).fillna(0)
    out["recovered"] = out.jaccard >= min_jaccard
    return out.reset_index()


def _pairs_of(ring_row, accounts):
    from gen.generator import ring_networks
    members = sorted(accounts.account_id[accounts.ring_id == ring_row.ring_id])
    return [list(n) for n in ring_networks(members, list(ring_row.evasions))]


def pick_spine_ring(rec_on, rec_off, found_on, found_off, accounts, rings):
    """Choose the demo ring (ground truth used only to pick it): a split_shared ring whose pairs sit
    in different found rings with links off and all in one found ring with links on, preferring a
    clean match (Jaccard) and more pairs."""
    split = rings[rings.evasions.map(lambda e: "split_shared" in list(e))]
    on_map = dict(zip(found_on.account_id, found_on.ring_id))
    off_map = dict(zip(found_off.account_id, found_off.ring_id))
    best, key = None, None
    for r in split.itertuples():
        members = sorted(accounts.account_id[accounts.ring_id == r.ring_id])
        on = {on_map.get(a) for a in members}
        off = {off_map.get(a) for a in members}
        if len(on) != 1 or None in on:
            continue
        jac = float(rec_on.set_index("ring_id").jaccard.get(r.ring_id, 0.0))
        k = (len(off - {None}) >= 2, round(jac, 2), len(off - {None}), -abs(len(members) - 8))
        if key is None or k > key:
            best, key = r, k
    return best


_NUMBER_WORDS = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five"}


def _networks_phrase(pairs) -> str:
    """'6 networks of two accounts and 1 network of one account' from the networks' sizes."""
    sizes = sorted({len(p) for p in pairs}, reverse=True)
    parts = []
    for k in sizes:
        n = sum(len(p) == k for p in pairs)
        parts.append(f"{n} network{'s' * (n != 1)} of {_NUMBER_WORDS.get(k, k)} account{'s' * (k != 1)}")
    return " and ".join(parts) if len(parts) <= 2 else ", ".join(parts[:-1]) + " and " + parts[-1]


def spine_demo_text(ring, found_on, found_off, links, money, stats_on, rec_on, rec_off, link_counts,
                    accounts, n_on: int, n_off: int) -> str:
    pairs = _pairs_of(ring, accounts)
    members = sorted(a for p in pairs for a in p)
    on_map = dict(zip(found_on.account_id, found_on.ring_id))
    off_map = dict(zip(found_off.account_id, found_off.ring_id))
    rid_on = on_map[members[0]]
    st = stats_on.set_index("ring_id").loc[rid_on]
    on_members = sorted(found_on.account_id[found_on.ring_id == rid_on])
    pair_of = {a: i for i, p in enumerate(pairs) for a in p}
    mset = set(members)
    L = ["# Spine demo: a split ring rejoined by link edges", "",
         f"Planted ring **{ring.ring_id}** (ground truth, used only to pick this example and to score the "
         f"result): {len(members)} accounts, evasions {', '.join(ring.evasions)}, shared traces "
         f"{', '.join(ring.shared_traces) or 'none'}. The operator cut it into {_networks_phrase(pairs)} "
         "that never pay each other.", "",
         "## Links off (money edges only)", "",
         "| pair | accounts | money between them | found ring (links off) |", "|---|---|---|---|"]
    for i, p in enumerate(pairs, start=1):
        mm = money[money.src.isin(p) & money.dst.isin(p)]
        flows = ", ".join(f"{s}→{d} Rs {a:,.0f} ({c}×)" for s, d, a, c in zip(mm.src, mm.dst, mm.amount, mm["count"]))
        found = sorted({str(off_map.get(a, "none")) for a in p})
        L.append(f"| {i} | {', '.join(p)} | {flows or 'none'} | {', '.join(found)} |")
    n_off_rings = len({off_map.get(a) for a in members} - {None})
    L += ["", f"With links off the {len(members)} accounts land in **{n_off_rings} separate rings** "
          f"(plus {sum(a not in off_map for a in members)} account(s) in no ring): no money edge crosses a pair.", "",
          "## Links on", "",
          f"All {len(members)} accounts are in **one ring, {rid_on}** ({len(on_members)} accounts; "
          f"{len(set(on_members) - mset)} not in the planted ring). Ring score {st.ring_score:.3f} "
          f"({st.band}): mean p {st.mean_p:.3f}, forwarded share {st.forwarded_share:.3f}, mean inner link "
          f"strength {st.mean_link_strength:.3f}. Banks {', '.join(st.banks)}; exits "
          f"{', '.join(st.exit_types)}; money still reachable Rs {st.money_reachable:,.0f}.", "",
          "### The links that rejoin the pairs (each with its type and evidence)", "",
          "| a | b | type | weight | evidence |", "|---|---|---|---|---|"]
    lk = links[links.a.isin(mset) & links.b.isin(mset)]
    lk = lk[[pair_of[a] != pair_of[b] for a, b in zip(lk.a, lk.b)]]
    for r in lk.itertuples():
        L.append(f"| {r.a} | {r.b} | {r.type} | {r.weight:.2f} | {', '.join(map(str, r.evidence))} |")
    comb = combine_links(lk)
    strong = comb[comb.strength >= STRONG_LINK]
    L += ["", f"{len(lk)} links between accounts of different pairs; combined per account pair "
          f"(1 − Π(1 − w)): {len(comb)} pairs, **{len(strong)} strong** (≥ {STRONG_LINK}), the ones growth follows.", "",
          "| a | b | strength | types |", "|---|---|---|---|"]
    for r in comb.sort_values("strength", ascending=False).itertuples():
        L.append(f"| {r.a} | {r.b} | {r.strength:.3f} | {', '.join(r.types)} |")

    def share(rec, mask):
        sub = rec[mask(rec)]
        return f"{int(sub.recovered.sum())} / {len(sub)}"
    is_split = lambda r: r.evasions.map(lambda e: "split_shared" in list(e))  # noqa: E731
    active = lambda r: r.last_active_ts >= pd.Timestamp("2026-05-01")      # noqa: E731
    L += ["", "## Whole world (links off vs on)", "",
          "| | links off | links on |", "|---|---|---|",
          f"| rings found | {n_off} | {n_on} |",
          f"| planted rings recovered (Jaccard ≥ 0.5), all | {share(rec_off, lambda r: r.ring_id.notna())} | "
          f"{share(rec_on, lambda r: r.ring_id.notna())} |",
          f"| planted rings recovered, active in test months | {share(rec_off, active)} | {share(rec_on, active)} |",
          f"| split_shared rings recovered | {share(rec_off, is_split)} | {share(rec_on, is_split)} |", "",
          "Link edges by type: " + ", ".join(f"{k} {v:,}" for k, v in link_counts.items()) + ".", ""]
    return "\n".join(L)


def main() -> None:
    import time
    import pyarrow.dataset as ds
    from core.links import TEST_START, test_month_account_scores
    t0 = time.perf_counter()
    accounts = pd.read_parquet(DATA_DIR / "accounts.parquet")
    tx = pd.read_parquet(DATA_DIR / "transactions.parquet")
    planted = pd.read_parquet(DATA_DIR / "rings.parquet")
    scores = pd.read_parquet(DATA_DIR / "scores.parquet", columns=["account_id", "scoring_date", "p_mule", "band"])
    acc_scores = test_month_account_scores(scores)
    feats = ds.dataset(DATA_DIR / "features.parquet").to_table(
        columns=["account_id", "scoring_date", "steady_history", "payroll_regular"],
        filter=ds.field("scoring_date") >= TEST_START).to_pandas()
    feats["scoring_date"] = feats.scoring_date.astype(acc_scores.scoring_date.dtype)
    nodes = node_table(acc_scores, accounts, feats)
    money = pd.read_parquet(DATA_DIR / "money_edges.parquet")
    links = pd.read_parquet(DATA_DIR / "link_edges.parquet")
    links["evidence"] = links.evidence.map(list)
    combined = combine_links(links)
    found_on = find_rings(nodes, money, combined, use_links=True)
    found_off = find_rings(nodes, money, combined, use_links=False)
    stats_on = ring_stats(found_on, nodes, money, tx, combined)
    found_on.to_parquet(DATA_DIR / "rings_found.parquet", index=False)
    found_off.to_parquet(DATA_DIR / "rings_found_links_off.parquet", index=False)
    stats_on.to_parquet(DATA_DIR / "ring_stats.parquet", index=False)
    print(f"[rings] {found_on.ring_id.nunique():,} rings with links on, {found_off.ring_id.nunique():,} with "
          f"links off ({time.perf_counter() - t0:.0f}s)")
    rec_on, rec_off = recovery(found_on, accounts, planted), recovery(found_off, accounts, planted)
    ring = pick_spine_ring(rec_on, rec_off, found_on, found_off, accounts, planted)
    if ring is None:
        raise RuntimeError("no split_shared ring rejoined with links on: the spine demo has nothing to show")
    text = spine_demo_text(ring, found_on, found_off, links, money, stats_on, rec_on, rec_off,
                           links.type.value_counts().to_dict(), accounts,
                           found_on.ring_id.nunique(), found_off.ring_id.nunique())
    RESULTS_DIR.mkdir(exist_ok=True)
    SPINE_DEMO.write_text(text, encoding="utf-8")
    print(f"[rings] recovered {int(rec_on.recovered.sum())} / {len(rec_on)} planted rings with links on, "
          f"{int(rec_off.recovered.sum())} with links off; spine demo {ring.ring_id} -> {SPINE_DEMO.name} "
          f"({time.perf_counter() - t0:.0f}s)")
