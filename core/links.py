"""Money edges and link edges, the spine (B3). Phase 3."""
from __future__ import annotations

import math
from collections.abc import Iterable
from pathlib import Path

import numpy as np
import pandas as pd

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

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"


def combined_strength(weights: Iterable[float]) -> float:
    """1 - prod(1 - w_i) over the link types present between two accounts."""
    return 1.0 - math.prod(1.0 - w for w in weights)


def is_strong(weights: Iterable[float]) -> bool:
    return combined_strength(weights) >= STRONG_LINK


def money_edges(transactions):
    """Aggregate payments per (src, dst): MONEY_EDGE_COLUMNS.

    `median_delay_s` = median over this edge's payments of the time since `src`'s latest inflow
    before the payment (NaN when src is external or had no inflow yet).
    """
    t = transactions[["ts", "src_account", "dst_account", "src_bank", "dst_bank", "amount"]]
    t = t.sort_values("ts", kind="stable")
    inflow = t.loc[t.dst_bank != "external", ["ts", "dst_account"]].rename(columns={"dst_account": "acct"})
    inflow["in_ts"] = inflow.ts
    out = t.loc[t.src_bank != "external", ["ts", "src_account"]].rename(columns={"src_account": "acct"})
    merged = pd.merge_asof(out.reset_index(), inflow, on="ts", by="acct", direction="backward")
    delay = pd.Series(np.nan, index=t.index)
    delay.loc[merged["index"].to_numpy()] = (merged.ts - merged.in_ts).dt.total_seconds().to_numpy()
    t = t.assign(delay=delay)
    m = t.groupby(["src_account", "dst_account"], sort=True).agg(
        amount=("amount", "sum"), count=("amount", "size"), first_ts=("ts", "min"),
        last_ts=("ts", "max"), median_delay_s=("delay", "median")).reset_index()
    m = m.rename(columns={"src_account": "src", "dst_account": "dst"})
    m["count"] = m["count"].astype(np.int64)
    return m[list(MONEY_EDGE_COLUMNS)]


def _pair_keys(a, b) -> pd.Index:
    """Canonical 'lo|hi' key per unordered pair."""
    a, b = np.asarray(a, dtype=object), np.asarray(b, dtype=object)
    lo, hi = np.where(a < b, a, b), np.where(a < b, b, a)
    return pd.Index(pd.Series(lo, dtype=str).to_numpy() + "|" + pd.Series(hi, dtype=str).to_numpy())


def money_pair_index(money) -> pd.Index:
    """Canonical keys of every pair joined by a money edge (either direction)."""
    return _pair_keys(money.src.to_numpy(), money.dst.to_numpy())


# --------------------------------------------------------------------------------------------
# link edges

# A key (source, exit, device, branch) used by more accounts than this inside one window is public
# infrastructure (an employer's payroll run, a biller, a busy ATM day), not one operator's trace.
MAX_KEY_ACCOUNTS = 100
MAX_EVIDENCE_KEYS = 3                  # evidence names at most this many shared keys per link
DAY_S, HOUR_S = 86_400, 3_600


def _seconds(ts) -> np.ndarray:
    return np.asarray(pd.to_datetime(ts).to_numpy().astype("datetime64[s]").astype(np.int64))


def _cap(ev: pd.DataFrame, by: list[str]) -> pd.DataFrame:
    """Drop events of keys used by more than MAX_KEY_ACCOUNTS accounts (per window bucket)."""
    n = ev.groupby(by, sort=False).acct.transform("nunique")
    return ev[n.to_numpy() <= MAX_KEY_ACCOUNTS]


def _keyed_pairs(ev: pd.DataFrame, left_ids: set, right_ids: set, window_s: int | None) -> pd.DataFrame:
    """Inverted index: pairs of different accounts sharing a key, one in `left_ids`, the other in
    `right_ids`, with events within `window_s` of each other (None = any time).

    ev: key, acct, t (seconds), ref. Returns a < b, key, ref_a, ref_b, dt: the closest event pair
    per (a, b, key)."""
    cols = ["a", "b", "key", "ref_a", "ref_b", "dt"]
    if ev.empty:
        return pd.DataFrame(columns=cols)
    if window_s is None:
        ev = _cap(ev, ["key"])
        ev = ev.sort_values("t", kind="stable").drop_duplicates(["key", "acct"])
        on = ["key"]
    else:
        ev = ev.assign(bk=ev.t.to_numpy() // window_s)
        ev = _cap(ev, ["key", "bk"]).sort_values("t", kind="stable")
        # first and last event per (key, account, bucket) are enough to find the closest pair
        ev = pd.concat([ev.drop_duplicates(["key", "acct", "bk"], keep="first"),
                        ev.drop_duplicates(["key", "acct", "bk"], keep="last")]).drop_duplicates()
        on = ["key", "bk"]
    left = ev[ev.acct.isin(left_ids)]
    right = ev[ev.acct.isin(right_ids)]
    parts = [left.merge(right, on=on, suffixes=("_l", "_r"))]
    if window_s is not None:                       # neighbouring buckets
        parts += [left.merge(right.assign(bk=right.bk - 1), on=on, suffixes=("_l", "_r")),
                  left.merge(right.assign(bk=right.bk + 1), on=on, suffixes=("_l", "_r"))]
    p = pd.concat(parts, ignore_index=True)
    p = p[p.acct_l.to_numpy() != p.acct_r.to_numpy()]
    dt = np.abs(p.t_l.to_numpy() - p.t_r.to_numpy())
    if window_s is not None:
        p, dt = p[dt <= window_s], dt[dt <= window_s]
    al, ar = p.acct_l.to_numpy(dtype=object), p.acct_r.to_numpy(dtype=object)
    rl, rr = p.ref_l.to_numpy(dtype=object), p.ref_r.to_numpy(dtype=object)
    swap = al > ar
    out = pd.DataFrame({"a": np.where(swap, ar, al), "b": np.where(swap, al, ar), "key": p.key.to_numpy(),
                        "ref_a": np.where(swap, rr, rl), "ref_b": np.where(swap, rl, rr), "dt": dt})
    return out.sort_values(["a", "b", "key", "dt"], kind="stable").drop_duplicates(["a", "b", "key"])


def _evidence_rows(pairs: pd.DataFrame, link_type: str, refs: bool = True) -> pd.DataFrame:
    """One row per (a, b): evidence = [key, ref_a, ref_b, key2, ref_a2, ...], closest pairs first.

    No dedupe across keys: each key keeps its own refs, so the list always reads in triples."""
    if pairs.empty:
        return pd.DataFrame(columns=list(LINK_EDGE_COLUMNS))
    pairs = pairs.sort_values(["a", "b", "dt", "key"], kind="stable")
    pairs = pairs.groupby(["a", "b"], sort=False).head(MAX_EVIDENCE_KEYS)
    cols = ["key", "ref_a", "ref_b"] if refs else ["key"]
    items = pairs[cols].astype(str).to_numpy().tolist()
    ev = pairs.assign(items=items).groupby(["a", "b"], sort=False)["items"].agg(
        lambda s: [x for row in s for x in row if x])
    ev = ev.reset_index().rename(columns={"items": "evidence"})
    ev["type"] = link_type
    ev["weight"] = LINK_WEIGHTS[link_type]
    return ev[list(LINK_EDGE_COLUMNS)]


def _common_source(tx: pd.DataFrame, cands: set, scope: set) -> pd.DataFrame:
    """Both received from the same victim or upstream account within 7 days.

    A payer of more than MAX_KEY_ACCOUNTS accounts over the whole period (an employer's payroll,
    spread over several days) is not one operator's trace either, whatever the week."""
    inn = tx[tx.dst_bank != "external"]
    ev = pd.DataFrame({"key": inn.src_account.to_numpy(), "acct": inn.dst_account.to_numpy(),
                       "t": _seconds(inn.ts), "ref": inn.txn_id.to_numpy()})
    ev = _cap(ev[ev.key.to_numpy() != ev.acct.to_numpy()], ["key"])
    return _evidence_rows(_keyed_pairs(ev, cands, scope, COMMON_SOURCE_WINDOW_DAYS * DAY_S), "common_source")


def _common_exit(tx: pd.DataFrame, cands: set, scope: set) -> pd.DataFrame:
    """Same ATM or merchant QR within 24h; same crypto deposit reference, wallet id or outside payee.

    A shop or an ATM sees hundreds of honest customers over six months, so only same-day use counts,
    and merchant-QR pairs need both payers to be candidates (the busiest keys, the noisiest pairs).
    Evidence starts with the exit_ref (xbank.passport reads it)."""
    out = tx[tx.exit_type.notna() & (tx.src_bank != "external")]
    ev = pd.DataFrame({"key": out.exit_ref.to_numpy(), "acct": out.src_account.to_numpy(),
                       "t": _seconds(out.ts), "ref": out.txn_id.to_numpy()})
    kind, dst_bank = out.exit_type.to_numpy(), out.dst_bank.to_numpy()
    ok = ev.key.to_numpy() != ev.acct.to_numpy()
    w = COMMON_EXIT_ATM_WINDOW_HOURS * HOUR_S
    exact = np.isin(kind, ["crypto", "wallet"]) | ((kind == "bank_transfer") & (dst_bank == "external"))
    pairs = pd.concat([_keyed_pairs(ev[ok & (kind == "cash")], cands, scope, w),
                       _keyed_pairs(ev[ok & (kind == "merchant_qr")], cands, cands, w),
                       _keyed_pairs(ev[ok & exact], cands, scope, None)], ignore_index=True)
    return _evidence_rows(pairs, "common_exit")


def _shared_fingerprint(accounts: pd.DataFrame, cands: set, scope: set) -> pd.DataFrame:
    """Same device or phone. IP prefixes are ISP blocks shared by ~6 unrelated customers each and
    every email pattern by >= 122 accounts, so neither alone is a fingerprint; a shared IP prefix is
    added to the evidence when the pair also shares a device."""
    dev = accounts[["account_id", "device_ids"]].explode("device_ids").dropna()
    ev = pd.concat([
        pd.DataFrame({"key": dev.device_ids.astype(str).to_numpy(), "acct": dev.account_id.to_numpy()}),
        pd.DataFrame({"key": accounts.phone_hash.astype(str).to_numpy(), "acct": accounts.account_id.to_numpy()}),
    ], ignore_index=True).drop_duplicates()
    ev["t"], ev["ref"] = 0, ""
    ev = ev[ev.key.duplicated(keep=False)]         # shared keys only; popularity counts all accounts
    pairs = _keyed_pairs(ev, cands, scope, None)
    rows = _evidence_rows(pairs, "shared_fingerprint", refs=False)
    if len(rows):
        ips = {k: set(v) if v is not None else set() for k, v in zip(accounts.account_id, accounts.ip_prefixes)}
        rows["evidence"] = [e + sorted(ips.get(a, set()) & ips.get(b, set()))
                            for a, b, e in zip(rows.a, rows.b, rows.evidence)]
    return rows


def _opening_cohort(accounts: pd.DataFrame, cands: set, scope: set) -> pd.DataFrame:
    """Opened within 14 days at the same branch or through the same agent.

    Evidence reads for a judge: the shared keys labelled (`agent=...`, `branch=...`), then
    `opened=<a's open date>/<b's open date>` once (both keys share the accounts' dates)."""
    t = _seconds(accounts.open_date)
    day = pd.to_datetime(accounts.open_date).dt.strftime("%Y-%m-%d").to_numpy()
    ids = accounts.account_id.to_numpy()
    ev = pd.concat([pd.DataFrame({"key": "branch=" + accounts.branch_id.astype(str).to_numpy(), "acct": ids, "t": t, "ref": ""}),
                    pd.DataFrame({"key": "agent=" + accounts.onboarding_agent_id.astype(str).to_numpy(), "acct": ids,
                                  "t": t, "ref": ""})],
                   ignore_index=True)
    rows = _evidence_rows(_keyed_pairs(ev, cands, scope, COHORT_WINDOW_DAYS * DAY_S), "opening_cohort", refs=False)
    if len(rows):
        opened = dict(zip(ids, day))
        rows["evidence"] = [e + [f"opened={opened[a]}/{opened[b]}"] for a, b, e in zip(rows.a, rows.b, rows.evidence)]
    return rows


SYNC_ACTIVITY = None   # hourly activity = transaction count; amount-weighted lets one big hour dominate (933 pairs >= 0.8, 42 in one ring)


def hourly_activity(transactions, accounts: list, weight: str | None = SYNC_ACTIVITY):
    """Sparse (len(accounts) x hours) activity per hour (as payer or payee) and the first hour
    (hours since the epoch). `weight` = a transactions column to sum (None = count)."""
    from scipy import sparse
    idx = pd.Series(np.arange(len(accounts)), index=pd.Index(accounts))
    hours = _seconds(transactions.ts) // HOUR_S
    h0 = int(hours.min()) if len(hours) else 0
    w = transactions[weight].to_numpy(dtype=np.float64) if weight else np.ones(len(transactions))
    rows, cols, vals = [], [], []
    for col in ("src_account", "dst_account"):
        r = transactions[col].map(idx).to_numpy()
        ok = ~pd.isna(r)
        rows.append(r[ok].astype(np.int64))
        cols.append(hours[ok] - h0)
        vals.append(w[ok])
    rows, cols, vals = np.concatenate(rows), np.concatenate(cols), np.concatenate(vals)
    n_h = int(cols.max()) + 1 if len(cols) else 1
    m = sparse.csr_matrix((vals, (rows, cols)), shape=(len(accounts), n_h))
    m.sum_duplicates()
    return m, h0


SYNC_BLOCK_ROWS = 512    # rows per block of the n x n products (~8.5 MB per float32 block at n = 4,154)


def sync_pairs(transactions, accounts):
    """Pearson correlation of two accounts' hourly activity over the days both were active, for
    every two `accounts` active together on >= SYNC_MIN_ACTIVE_DAYS days.

    All sums come from matrix products: hours x days indicator M, active-day matrix D, so the
    per-pair sums over co-active days are (X M) D^T, (X^2 M) D^T and X X^T (an hour both were
    active in lies on a co-active day), computed SYNC_BLOCK_ROWS rows at a time (memory O(block x n),
    not ~6 dense n x n matrices). Returns (pairs: a, b, corr, coactive_days, hours) for
    corr >= SYNC_MIN_CORR, and sync_score = each account's highest such correlation (0 if none)."""
    from scipy import sparse
    accounts = sorted(accounts)
    n = len(accounts)
    pairs = pd.DataFrame(columns=["a", "b", "corr", "coactive_days", "hours"])
    if n < 2:
        return pairs, pd.Series(0.0, index=pd.Index(accounts, name="account_id"), name="sync_score")
    X, h0 = hourly_activity(transactions, accounts)
    n_h = X.shape[1]
    day = (np.arange(n_h) + h0 % 24) // 24
    M = sparse.csr_matrix((np.ones(n_h), (np.arange(n_h), day)), shape=(n_h, int(day.max()) + 1))
    xd = (X @ M).toarray()                                   # per-day sums
    x2d = (X.multiply(X) @ M).toarray()
    D = (xd > 0).astype(np.float32)
    xd32, x2d32 = xd.astype(np.float32), x2d.astype(np.float32)
    XT = X.T.tocsc()
    # the n x n products in row blocks, so memory stays O(SYNC_BLOCK_ROWS x n) whatever n is
    best = np.zeros(n, dtype=np.float32)
    hit_i, hit_j, hit_c, hit_d = [], [], [], []
    for r0 in range(0, n, SYNC_BLOCK_ROWS):
        r1 = min(r0 + SYNC_BLOCK_ROWS, n)
        Db = D[r0:r1]
        co = Db @ D.T                                        # co-active days
        sx = xd32[r0:r1] @ D.T                               # sum of x over the pair's co-active days
        sxT = (xd32 @ Db.T).T                                # the same sum for the other account
        sxx = x2d32[r0:r1] @ D.T
        sxxT = (x2d32 @ Db.T).T
        sxy = (X[r0:r1] @ XT).toarray().astype(np.float32)
        N = 24.0 * co
        vx, vxT = N * sxx - sx * sx, N * sxxT - sxT * sxT
        with np.errstate(invalid="ignore", divide="ignore"):
            corr = (N * sxy - sx * sxT) / np.sqrt(vx * vxT)
        corr[~np.isfinite(corr) | (co < SYNC_MIN_ACTIVE_DAYS)] = 0.0
        rows = np.arange(r1 - r0)
        corr[rows, rows + r0] = 0.0                          # the diagonal
        best[r0:r1] = corr.max(axis=1)
        bi, bj = np.nonzero(corr >= SYNC_MIN_CORR)
        keep = bj > bi + r0                                  # upper triangle: each pair once
        bi, bj = bi[keep], bj[keep]
        hit_i.append(bi + r0)
        hit_j.append(bj)
        hit_c.append(corr[bi, bj])
        hit_d.append(co[bi, bj])
    score = pd.Series(np.clip(best, 0.0, 1.0).astype(float),
                      index=pd.Index(accounts, name="account_id"), name="sync_score")
    i, j = np.concatenate(hit_i), np.concatenate(hit_j)
    c, d = np.concatenate(hit_c), np.concatenate(hit_d)
    if len(i):
        ids = np.array(accounts, dtype=object)
        both = X[i].multiply(X[j]).tocsr()
        base = pd.Timestamp(h0 * HOUR_S, unit="s")
        hrs = [[(base + pd.Timedelta(hours=int(h))).strftime("%Y-%m-%dT%H")
                for h in both.indices[both.indptr[k]:both.indptr[k + 1]][:5]] for k in range(len(i))]
        pairs = pd.DataFrame({"a": ids[i], "b": ids[j], "corr": c.astype(float),
                              "coactive_days": d.astype(int), "hours": hrs})
    return pairs, score


def _sync_timing(tx: pd.DataFrame, cands: set):
    pairs, score = sync_pairs(tx, cands)
    if pairs.empty:
        return pd.DataFrame(columns=list(LINK_EDGE_COLUMNS)), score
    ev = [[f"corr={c:.2f}", f"coactive_days={d}", *h] for c, d, h in zip(pairs["corr"], pairs.coactive_days, pairs.hours)]
    rows = pd.DataFrame({"a": pairs.a, "b": pairs.b, "type": "sync_timing",
                         "weight": LINK_WEIGHTS["sync_timing"], "evidence": ev})
    return rows, score


def link_scope(transactions, candidates, accounts=None) -> set:
    """Candidates plus their 1-hop money neighbours (bank accounts only)."""
    cands = set(candidates)
    t = transactions
    hit = (t.src_account.isin(cands) | t.dst_account.isin(cands)).to_numpy()
    nb = set(t.src_account.to_numpy()[hit]) | set(t.dst_account.to_numpy()[hit])
    if accounts is not None:
        nb &= set(accounts.account_id)
    return cands | nb


def link_edges(accounts, transactions, candidates, money, passports=None, with_sync_score: bool = False):
    """LINK_EDGE_COLUMNS among `candidates` (+ 1-hop money neighbours), via inverted indexes.

    Never between two accounts that share a money edge. `evidence` is a non-empty list of IDs.
    Weights through passport merchants are multiplied by xbank.passport.PASSPORT_MULTIPLIER.
    Every link has a candidate at one end at least; sync_timing runs among candidates only.
    `with_sync_score=True` also returns sync_score per candidate (Series indexed by account_id).
    """
    cands = set(candidates) & set(accounts.account_id)
    scope = link_scope(transactions, cands, accounts)
    tx = transactions
    sync_rows, sync_score = _sync_timing(tx, cands)
    parts = [_common_source(tx, cands, scope), _common_exit(tx, cands, scope),
             _shared_fingerprint(accounts, cands, scope), _opening_cohort(accounts, cands, scope), sync_rows]
    parts = [p for p in parts if len(p)]
    links = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=list(LINK_EDGE_COLUMNS))
    if len(links):
        parallel = _pair_keys(links.a.to_numpy(), links.b.to_numpy()).isin(money_pair_index(money))
        links = links[~np.asarray(parallel) & (links.evidence.map(len).to_numpy() > 0)]
    if passports is not None and len(links):
        from xbank.passport import apply as apply_passport
        links = apply_passport(links, passports)
    links = links.sort_values(["a", "b", "type"], kind="stable").reset_index(drop=True)
    links["weight"] = links["weight"].astype(float)
    links = links[list(LINK_EDGE_COLUMNS)]
    return (links, sync_score) if with_sync_score else links


def combine_links(links):
    """One row per (a, b): a, b, strength, types (list), evidence (list)."""
    cols = ["a", "b", "strength", "types", "evidence"]
    if links is None or len(links) == 0:
        return pd.DataFrame(columns=cols)
    links = links.sort_values(["a", "b", "type"], kind="stable")
    links = links.assign(log_keep=np.log1p(-links.weight.astype(float).clip(upper=1 - 1e-12)))
    g = links.groupby(["a", "b"], sort=True)
    out = g.agg(types=("type", list), evidence=("evidence", lambda s: [x for e in s for x in e]),
                log_keep=("log_keep", "sum")).reset_index()
    out["strength"] = 1.0 - np.exp(out.log_keep)
    return out[cols]


# --------------------------------------------------------------------------------------------
# pipeline step

from eval.split import TEST_MONTHS, month_start  # noqa: E402

TEST_START = pd.Timestamp(month_start(TEST_MONTHS[0]))   # first test day (1 May)


def test_month_account_scores(scores) -> pd.DataFrame:
    """One row per account: its strongest scoring day in the test months (5-6).

    Train-month scores are in-sample (37.7% of all-date strongest days fall there), so candidates,
    seeds and ring scores read test-month scores only."""
    s = scores[scores.scoring_date >= TEST_START]
    top = s.loc[s.groupby("account_id", sort=False).p_mule.idxmax()]
    return top[["account_id", "scoring_date", "p_mule", "band"]].reset_index(drop=True)


def main() -> None:
    import time
    from core.score import MONITOR_LOW
    t0 = time.perf_counter()
    accounts = pd.read_parquet(DATA_DIR / "accounts.parquet")
    tx = pd.read_parquet(DATA_DIR / "transactions.parquet")
    scores = pd.read_parquet(DATA_DIR / "scores.parquet", columns=["account_id", "scoring_date", "p_mule", "band"])
    acc_scores = test_month_account_scores(scores)
    money = money_edges(tx)
    money.to_parquet(DATA_DIR / "money_edges.parquet", index=False)
    print(f"[links] money edges {len(money):,} ({time.perf_counter() - t0:.0f}s)")
    cands = set(acc_scores.loc[acc_scores.p_mule >= MONITOR_LOW, "account_id"])
    links, sync = link_edges(accounts, tx, cands, money, with_sync_score=True)
    links.to_parquet(DATA_DIR / "link_edges.parquet", index=False)
    sync.reset_index().to_parquet(DATA_DIR / "sync_scores.parquet", index=False)
    print(f"[links] candidates {len(cands):,}, link edges {len(links):,}: "
          f"{links.type.value_counts().to_dict()} ({time.perf_counter() - t0:.0f}s)")
