"""Reason codes: rules on the account's own data, separate from the model, citing txn IDs (B4.1).

Phase 2. Rules use peer percentiles, never fixed counts.

Each flagged account (freeze or above on its strongest day) is explained at that day: rules read
its feature row for that date and cite its own transactions from before it (30 days, widened to 90
when the 30-day window has nothing to cite). Rules are evaluated for all flagged accounts at once;
only the citation step walks accounts, over pre-sorted numpy slices.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

REASON_CODES = (
    "MANY_IN_FEW_OUT", "PASS_THROUGH", "FAST_FORWARD", "EXIT_DIVERSITY", "CASH_CRYPTO_EXIT",
    "COHORT_OPENING", "SHARED_FINGERPRINT", "DORMANT_BURST", "CROSS_BANK_LINK",
    # extension of the B4.1 table (CLAUDE.md Decisions): the model's identity features
    "YOUNG_IN_COHORT", "YOUNG_SHARED_ID",
)
COUNTER_EVIDENCE_CODE = "COUNTER_EVIDENCE_CHECKED"   # listed always, outside the 3-6 count
COUNTER_EVIDENCE_CHECKS = ("billing_pattern", "repeat_counterparties", "payroll_regular", "passport")
MIN_CODES, MAX_CODES = 3, 6

# B4.1 thresholds (peer percentiles, plus the spec's own multiples for the dormant burst)
P_HIGH, P_LOW, P_TAIL, P_RARE = 0.95, 0.25, 0.05, 0.99
FORWARDED_MIN, PASS_THROUGH_MIN = 0.8, 0.9
DORMANT_IDLE_DAYS, DORMANT_RATIO = 30, 10
P_YOUNG, P_ID = 0.25, 0.75          # identity codes: age <= p25 of same bank/type, cohort / sharing >= p75
P_REPEAT = 0.90                     # repeat-counterparty counter-evidence: >= p90 of peers
DELAY_WINDOWS = {"1d": 1, "7d": 7, "30d": 30}   # FAST_FORWARD reads its strongest window
CITE_MAX = 5
COLUMNS = ["account_id", "code", "strength", "txn_ids", "text", "fired"]


def _flagged(scores) -> pd.DataFrame:
    from core.score import ACTION_BANDS, account_scores
    acc = account_scores(scores)
    return acc[acc.band.isin(ACTION_BANDS)][["account_id", "scoring_date", "p_mule"]].reset_index(drop=True)


def _peer_group(frame: pd.DataFrame, accounts: pd.DataFrame) -> list:
    """Group keys for (scoring date, bank, type, income_band, age bucket) as integer arrays."""
    from core.features import _age_bucket_codes
    a = accounts.set_index("account_id")
    pos = a.index.get_indexer(frame.account_id)
    return [frame.scoring_date.to_numpy(),
            pd.factorize(a.bank)[0][pos], pd.factorize(a.type)[0][pos], a.income_band.to_numpy()[pos],
            _age_bucket_codes(frame.account_age_days.to_numpy())]


def _delays(tx: pd.DataFrame, account_ids) -> pd.DataFrame:
    """Every outflow from a bank account, with the latest inflow to that account before it."""
    ids = pd.Index(account_ids)
    out = tx.loc[ids.get_indexer(tx.src_account) >= 0, ["txn_id", "ts", "src_account", "amount", "exit_type",
                                                         "device_id", "ip_prefix"]]
    out = out.rename(columns={"src_account": "acct"}).sort_values("ts")
    inn = tx.loc[ids.get_indexer(tx.dst_account) >= 0, ["txn_id", "ts", "dst_account"]]
    inn = inn.rename(columns={"dst_account": "acct", "txn_id": "in_txn", "ts": "in_ts"}).sort_values("in_ts")
    m = pd.merge_asof(out, inn, left_on="ts", right_on="in_ts", by="acct", direction="backward")
    m["delay_s"] = (m.ts - m.in_ts).dt.total_seconds()
    return m


def _context(features, scores, tables):
    """Flagged accounts with their feature row and the peer percentiles the rules need."""
    accounts, tx = tables["accounts"], tables["transactions"]
    fl = _flagged(scores)
    rows = fl.merge(features, on=["account_id", "scoring_date"], how="left")
    dates = fl.scoring_date.unique()
    peers = features.loc[features.scoring_date.isin(dates),
                         ["account_id", "scoring_date", "account_age_days", "retained_ratio",
                          "cash_crypto_share", "repeat_counterparty_share"]].copy()
    delays = _delays(tx, accounts.account_id)
    paired = delays.dropna(subset=["delay_s"])
    # median in->out delay per account over the 1 / 7 / 30 days before each date (peers included)
    dcols = [f"median_delay_s_{w}" for w in DELAY_WINDOWS]
    med = []
    ts = paired.ts.to_numpy()
    for d in dates:
        d = pd.Timestamp(d)
        per = []
        for w, days in DELAY_WINDOWS.items():
            m = (ts < d.to_datetime64()) & (ts >= (d - pd.Timedelta(days=days)).to_datetime64())
            per.append(paired.loc[m].groupby("acct").delay_s.median().rename(f"median_delay_s_{w}"))
        med.append(pd.concat(per, axis=1).rename_axis("account_id").reset_index().assign(scoring_date=d))
    med = pd.concat(med, ignore_index=True) if med else pd.DataFrame(columns=["account_id", "scoring_date", *dcols])
    peers = peers.merge(med, on=["account_id", "scoring_date"], how="left")
    g = peers.groupby(_peer_group(peers, accounts), sort=False)
    for c in ("retained_ratio", "cash_crypto_share", "repeat_counterparty_share", *dcols):
        peers[f"{c}_peer"] = g[c].rank(pct=True, method="min")
    # account age vs every account of the same bank and type on that date (the peer group itself
    # buckets age, so this one leaves the age bucket and income band out)
    a = accounts.set_index("account_id")
    peers["age_peer"] = peers.groupby([peers.scoring_date, peers.account_id.map(a.bank),
                                       peers.account_id.map(a.type)], sort=False) \
        .account_age_days.rank(pct=True, method="min")
    rows = rows.merge(peers[["account_id", "scoring_date", *dcols, *[c for c in peers if c.endswith("_peer")]]],
                      on=["account_id", "scoring_date"], how="left")
    acc = accounts.set_index("account_id")
    rows["type"] = rows.account_id.map(acc.type)
    return rows, delays


def _rules(r: pd.DataFrame) -> dict[str, tuple[np.ndarray, np.ndarray, list[str]]]:
    """code -> (fired, strength, text) for every flagged account (vectorised)."""
    def col(c, fill=0.0):
        return r[c].astype(float).fillna(fill).to_numpy()

    out = {}
    in_src = np.maximum(col("inflow_sources_pct_7d"), col("inflow_sources_pct_30d"))
    out_cp = col("outflow_cps_pct_30d", 1.0)
    fwd = np.max([col(f"forwarded_share_{w}") for w in ("1d", "7d", "30d")], axis=0)
    out["MANY_IN_FEW_OUT"] = (
        (in_src >= P_HIGH) & (out_cp <= P_LOW) & (fwd >= FORWARDED_MIN),
        (in_src + (1 - out_cp) + np.minimum(fwd, 1)) / 3,
        [f"inflow sources p{a * 100:.0f} of peers, outflow counterparties p{b * 100:.0f}, forwarded {c:.2f}"
         for a, b, c in zip(in_src, out_cp, fwd)])
    pts = {w: col(f"pass_through_{w}") for w in ("1h", "1d", "7d", "30d", "90d")}
    pt_w = np.array(list(pts))[np.argmax(np.stack(list(pts.values())), axis=0)]
    pt = np.max(np.stack(list(pts.values())), axis=0)
    rr = col("retained_ratio_peer", 0.5)
    out["PASS_THROUGH"] = (
        (pt >= PASS_THROUGH_MIN) & (rr <= P_TAIL),
        (np.minimum(pt, 1) + (1 - rr)) / 2,
        [f"pass-through {a:.2f} ({w} window), retained balance p{b * 100:.0f} of peers"
         for a, w, b in zip(pt, pt_w, rr)])
    # strongest window = the lowest peer percentile among the windows that had in->out pairs
    wins = list(DELAY_WINDOWS)
    dls = np.stack([col(f"median_delay_s_{w}_peer", 1.0) for w in wins])
    secs_all = np.stack([r[f"median_delay_s_{w}"].to_numpy(dtype=float) for w in wins])
    best = np.argmin(dls, axis=0)
    dl = dls[best, np.arange(len(r))]
    secs = secs_all[best, np.arange(len(r))]
    out["FAST_FORWARD"] = (
        dl <= P_TAIL, 1 - dl,
        [f"median in->out delay {s / 3600:.1f} h ({wins[b]} window), p{p * 100:.0f} of peers (lower = faster)"
         if s == s else "no in->out pairs" for s, p, b in zip(secs, dl, best)])
    ed = col("exit_diversity_pct")
    business = r.type.isin(["business", "merchant"]).to_numpy() | (col("business_like_flows") >= 0.5)
    out["EXIT_DIVERSITY"] = (
        (ed >= P_HIGH) & ~business, ed,
        [f"{int(n)} exit types in 30 days, p{p * 100:.0f} of peers" for n, p in zip(col("exit_types_30d"), ed)])
    cc = col("cash_crypto_share_peer")
    share = col("cash_crypto_share")
    out["CASH_CRYPTO_EXIT"] = (
        (cc >= P_HIGH) & (share > 0), np.where(share > 0, cc, 0),
        [f"cash + crypto {s:.0%} of outflow, p{p * 100:.0f} of peers" for s, p in zip(share, cc)])
    co, cn = col("cohort_size_pct"), col("cohort_size")
    out["COHORT_OPENING"] = (
        (co >= P_RARE) & (cn > 0), np.where(cn > 0, co, 0),
        [f"{int(n)} other accounts opened within 14 days at the same branch or agent, p{p * 100:.0f}"
         for n, p in zip(cn, co)])
    fp, fn = col("shared_fp_undeclared_pct"), col("shared_fp_undeclared")
    out["SHARED_FINGERPRINT"] = (
        (fp >= P_RARE) & (fn > 0), np.where(fn > 0, fp, 0),
        [f"shares device/IP {{ids}} with other accounts, p{p * 100:.0f} of peers" for p in fp])
    # identity extension: young for its bank and type, and opened in a cohort / sharing identifiers
    age, ap = col("account_age_days"), col("age_peer", 1.0)
    young = ap <= P_YOUNG
    out["YOUNG_IN_COHORT"] = (
        young & (co >= P_ID) & (cn > 0), np.where(cn > 0, ((1 - ap) + co) / 2, 0),
        [f"opened {int(d)} days ago (p{y * 100:.0f} of same bank and type by age), {int(n)} other accounts "
         f"opened within 14 days at the same branch or agent (p{p * 100:.0f})" for d, y, n, p in zip(age, ap, cn, co)])
    out["YOUNG_SHARED_ID"] = (
        young & (fp >= P_ID) & (fn > 0), np.where(fn > 0, ((1 - ap) + fp) / 2, 0),
        [f"opened {int(d)} days ago (p{y * 100:.0f} of same bank and type by age), shares device/IP {{ids}} "
         f"with other accounts (p{p * 100:.0f})" for d, y, p in zip(age, ap, fp)])
    idle, hc = col("dormancy_idle_days"), col("history_change")
    out["DORMANT_BURST"] = (
        (idle >= DORMANT_IDLE_DAYS) & (hc >= DORMANT_RATIO),
        np.minimum(idle / DORMANT_IDLE_DAYS, 1) * np.minimum(hc / DORMANT_RATIO, 1),
        [f"idle {int(i)} days, then 30-day throughput {h:.1f}x own baseline" for i, h in zip(idle, hc)])
    xb = col("xbank_ring_neighbours")
    out["CROSS_BANK_LINK"] = (
        xb > 0, np.minimum(xb, 1),
        [f"{x:.0%} of linked accounts at the other bank (via join tokens)" for x in xb])
    return out


class _Txns:
    """Per-account inflow / outflow slices before each account's reference date (90 days)."""

    def __init__(self, tx, delays, flagged: pd.DataFrame):
        ref = flagged.set_index("account_id").scoring_date
        ids = set(ref.index)

        def prep(frame, acct_col):
            f = frame[frame[acct_col].isin(ids)].copy()
            f["ref"] = f[acct_col].map(ref)
            f = f[(f.ts < f.ref) & (f.ts >= f.ref - pd.Timedelta(days=90))]
            f["recent"] = f.ts >= f.ref - pd.Timedelta(days=30)
            f["burst"] = f.ts >= f.ref - pd.Timedelta(days=7)
            return f.sort_values([acct_col, "ts"]).reset_index(drop=True)

        self.out = prep(delays, "acct")
        self.inn = prep(tx[["txn_id", "ts", "dst_account", "src_account", "amount"]], "dst_account")
        self._oi = self._index(self.out.acct)
        self._ii = self._index(self.inn.dst_account)
        self.devices = {}
        for c in ("device_id", "ip_prefix"):
            self.devices[c] = self.out[c].to_numpy()

    @staticmethod
    def _index(s: pd.Series) -> dict:
        v = s.to_numpy()
        if not len(v):
            return {}
        starts = np.flatnonzero(np.r_[True, v[1:] != v[:-1]])
        ends = np.r_[starts[1:], len(v)]
        return {v[s0]: (s0, e) for s0, e in zip(starts, ends)}

    def outs(self, acc):
        s, e = self._oi.get(acc, (0, 0))
        return self.out.iloc[s:e]

    def ins(self, acc):
        s, e = self._ii.get(acc, (0, 0))
        return self.inn.iloc[s:e]


def _recent(f: pd.DataFrame) -> pd.DataFrame:
    r = f[f.recent]
    return r if len(r) else f


def _window_txns(o: pd.DataFrame, i: pd.DataFrame) -> list[str]:
    """The latest transactions in the window a rule read (fallback citation)."""
    both = pd.concat([_recent(o)[["txn_id", "ts"]], _recent(i)[["txn_id", "ts"]]]).sort_values("ts")
    return list(both.txn_id.tail(CITE_MAX))


def _cite(code: str, acc: str, o: pd.DataFrame, i: pd.DataFrame, shared: dict) -> list[str]:
    """Transaction IDs that support `code` (the account is src or dst on each)."""
    o0, i0 = o, i
    o, i = _recent(o), _recent(i)
    if code == "MANY_IN_FEW_OUT":
        return list(i.txn_id.tail(3)) + list(o.txn_id.tail(3))
    if code in ("PASS_THROUGH", "FAST_FORWARD"):
        pairs = o.dropna(subset=["in_txn"])
        pairs = pairs[pairs.in_ts >= pairs.ref - pd.Timedelta(days=90)]
        if code == "FAST_FORWARD":
            pairs = pairs.nsmallest(3, "delay_s")
        else:
            pairs = pairs.nlargest(3, "amount")
        ids = []
        for a, b in zip(pairs.in_txn, pairs.txn_id):
            ids += [a, b]
        return list(dict.fromkeys(ids))
    if code == "EXIT_DIVERSITY":
        return list(o.dropna(subset=["exit_type"]).drop_duplicates("exit_type", keep="last").txn_id)
    if code == "CASH_CRYPTO_EXIT":
        return list(o[o.exit_type.isin(["cash", "crypto"])].nlargest(CITE_MAX, "amount").txn_id)
    if code in ("COHORT_OPENING", "YOUNG_IN_COHORT"):
        both = pd.concat([o0[["txn_id", "ts"]], i0[["txn_id", "ts"]]]).sort_values("ts")
        return list(both.txn_id.head(3))               # the account's earliest txns in the window
    if code in ("SHARED_FINGERPRINT", "YOUNG_SHARED_ID"):
        ids = shared.get(acc, set())
        hit = o0[o0.device_id.isin(ids) | o0.ip_prefix.isin(ids)]
        if not ids:
            return []                                  # nothing nameable: the rule has no evidence
        if len(hit) or code == "SHARED_FINGERPRINT":
            return list(hit.txn_id.tail(CITE_MAX))     # txns made from the shared device / IP
        both = pd.concat([o0[["txn_id", "ts"]], i0[["txn_id", "ts"]]]).sort_values("ts")
        return list(both.txn_id.head(3))               # young account: its earliest txns
    if code == "DORMANT_BURST":
        both = pd.concat([o.loc[o.burst, ["txn_id", "amount"]], i.loc[i.burst, ["txn_id", "amount"]]])
        return list(both.nlargest(CITE_MAX, "amount").txn_id)
    return []                                          # CROSS_BANK_LINK: cited from the join (P4)


def _shared_identifiers(accounts: pd.DataFrame, flagged: pd.DataFrame) -> dict:
    """Devices / IP prefixes a flagged account shares with another account open by its date.

    IP prefixes count only when shared by more accounts than the typical prefix (households share
    one anyway)."""
    parts = []
    for c in ("device_ids", "ip_prefixes"):
        e = accounts[["account_id", "open_date", c]].explode(c).dropna(subset=[c]).rename(columns={c: "k"})
        e["kind"] = c
        parts.append(e)
    e = pd.concat(parts, ignore_index=True)
    typical_ip = e[e.kind == "ip_prefixes"].groupby("k").size().median()
    mine = e[e.account_id.isin(flagged.account_id)].merge(flagged[["account_id", "scoring_date"]], on="account_id")
    pairs = mine[["account_id", "k", "kind", "scoring_date"]].merge(
        e[["account_id", "k", "open_date"]].rename(columns={"account_id": "other"}), on="k")
    pairs = pairs[(pairs.other != pairs.account_id) & (pairs.open_date < pairs.scoring_date)]
    n = pairs.groupby(["account_id", "k", "kind"]).size().reset_index(name="n")
    n = n[((n.kind == "device_ids") & (n.n > 0)) | ((n.kind == "ip_prefixes") & (n.n > typical_ip))]
    return {acc: set(g.k) for acc, g in n.groupby("account_id")}


def reasons_for_all(features, scores, tables):
    """DataFrame: account_id, code, strength, txn_ids (list[str]), text.

    For every account at freeze or above: 3-6 codes, strongest first, each citing real txn IDs
    that involve the account. Codes whose rule fired come first; when fewer than 3 fire, the
    strongest remaining rules that still have evidence fill up to 3 (`fired` False, text says
    "below threshold", strength kept under every fired code).
    """
    rows, delays = _context(features, scores, tables)
    if rows.empty:
        return pd.DataFrame(columns=COLUMNS)
    rules = _rules(rows)
    txns = _Txns(tables["transactions"], delays, rows[["account_id", "scoring_date"]])
    shared = _shared_identifiers(tables["accounts"], rows[["account_id", "scoring_date"]]) \
        if rules["SHARED_FINGERPRINT"][1].max() > 0 else {}

    def id_text(acc):
        ids = sorted(shared.get(acc, ()))
        return ", ".join(ids[:4]) + (f" (+{len(ids) - 4})" if len(ids) > 4 else "") if ids else "(none named)"
    recs = []
    for k, acc in enumerate(rows.account_id):
        o, i = txns.outs(acc), txns.ins(acc)
        cands = []
        for code, (fired, strength, text) in rules.items():
            if not fired[k] and strength[k] <= 0:
                continue
            ids = _cite(code, acc, o, i, shared)
            if ids:
                cands.append((bool(fired[k]), float(strength[k]), code, ids, text[k].replace("{ids}", id_text(acc))))
        cands.sort(key=lambda c: (c[0], c[1]), reverse=True)
        chosen = [c for c in cands if c[0]][:MAX_CODES]
        for c in cands:
            if len(chosen) >= MIN_CODES:
                break
            if not c[0]:
                chosen.append(c)
        if len(chosen) < MIN_CODES:
            # thin accounts (e.g. inflows only): cite the window each remaining rule read
            window = _window_txns(o, i)
            used = {c[2] for c in chosen}
            rest = sorted(((float(st[k]), code, tx[k]) for code, (_, st, tx) in rules.items()
                           if code not in used and code != "CROSS_BANK_LINK"), reverse=True)
            for st_k, code, text in rest:
                if len(chosen) >= MIN_CODES or not window:
                    break
                chosen.append((False, st_k, code, window, f"{text.replace('{ids}', id_text(acc))}; window checked"))
        last = None
        for fired, s, code, ids, text in chosen:
            s = round(s, 3)
            if last is not None and s >= last:
                s = round(last - 0.001, 3)
            last = s
            recs.append((acc, code, s, ids, text if fired else f"{text} (below threshold)", fired))
    return pd.DataFrame(recs, columns=COLUMNS)


def counter_evidence_for_all(features, scores, tables):
    """DataFrame: account_id, check (one of COUNTER_EVIDENCE_CHECKS), fired (bool), detail."""
    fl = _flagged(scores)
    r = fl.merge(features, on=["account_id", "scoring_date"], how="left")
    peers = features.loc[features.scoring_date.isin(fl.scoring_date.unique()),
                         ["account_id", "scoring_date", "account_age_days", "repeat_counterparty_share"]].copy()
    peers["rep_peer"] = peers.groupby(_peer_group(peers, tables["accounts"]), sort=False) \
        .repeat_counterparty_share.rank(pct=True, method="min")
    r = r.merge(peers[["account_id", "scoring_date", "rep_peer"]], on=["account_id", "scoring_date"], how="left")
    recs = []
    for x in r.itertuples():
        blf = 0.0 if pd.isna(x.business_like_flows) else float(x.business_like_flows)
        rep = 0.0 if pd.isna(x.repeat_counterparty_share) else float(x.repeat_counterparty_share)
        rp = 0.0 if pd.isna(x.rep_peer) else float(x.rep_peer)
        recs += [
            (x.account_id, "billing_pattern", blf >= 0.5,
             f"QR/card receipts {blf:.0%} of 30-day inflow (business billing if >= 50%)"),
            (x.account_id, "repeat_counterparties", rp >= P_REPEAT,
             f"{rep:.0%} of activity with repeat counterparties, p{rp * 100:.0f} of peers "
             f"(fires at >= p{P_REPEAT * 100:.0f})"),
            (x.account_id, "payroll_regular", bool(x.payroll_regular == 1),
             "regular monthly salary-like inflow" if x.payroll_regular == 1 else "no regular salary-like inflow"),
            (x.account_id, "passport", bool(x.passport_weight > 0),
             "merchant passport held" if x.passport_weight > 0 else "no merchant passport (passports issued in P4)"),
        ]
    return pd.DataFrame(recs, columns=["account_id", "check", "fired", "detail"])
