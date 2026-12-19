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
    ends' shares), link weight = combined link strength."""
    flow = account_flow(money)
    pairs = _pair_amounts(money, members)
    share = np.maximum(pairs.amount / pairs.a.map(flow).to_numpy(), pairs.amount / pairs.b.map(flow).to_numpy())
    edges = [pd.DataFrame({"a": pairs.a, "b": pairs.b, "w": share.to_numpy()})]
    if use_links:
        st = _strengths(links, members)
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


def main() -> None:
    print("[rings] not built yet (phase 3)")
