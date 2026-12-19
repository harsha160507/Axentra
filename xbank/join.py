"""Disclosure-limited join on tokens, then joined rescoring (B5.2, B5.3). Phase 4.

Each bank sends the matching service a payload of tokens: (a) its own accounts at or above the
share threshold, with band, reason-code names, tokenised link-evidence refs and passport claim;
(b) the counterparty tokens on its own cross-bank payments (token only, no fields). The service
holds no key and sees no raw id; it returns the tokens both banks sent, with each side's fields.

Joined rescoring: the P2 model was trained with `xbank_ring_neighbours = 0`, so the join does not
re-run the model. It adds the cross-bank evidence the join reveals to the own-bank score as a
noisy-OR (each term in [0, 1), so the joined score never falls below the score alone):

    score_joined = 1 - (1 - score_alone) * prod over cross-bank neighbours y (1 - strength(x, y) * v(y))

where v(y) is the band value the other bank disclosed for y (clear 0, monitor 0.45, freeze 0.725,
escalate 0.925: band midpoints) and strength(x, y) = 1 - prod(1 - w) over the pair's cross-bank
traces: P3 link types plus a cross-bank money edge (>= 5% of x's flow, weight 0.35; on its own it
lifted ~200 honest accounts for ~25 mules). A pair counts only with both ends disclosed (their evidence refs meet at the service) and a
combined strength >= 0.55 (P3's strong-link rule: weak links alone, e.g. a shared busy ATM, lifted
~1,500 honest accounts), with passport merchants' links weighted x 0.4 before combining.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from core.links import MONEY_EDGE_MIN_SHARE, STRONG_LINK, combine_links, money_edges, test_month_account_scores
from core.score import ACTION_BANDS, bands_of
from xbank import passport as passport_mod
from xbank.tokens import tokenize, tokenize_many

# The only fields that may cross per token (B5.1). Raw account_id, names, balances never cross.
SHARED_FIELDS = ("token", "band", "reason_codes", "link_evidence_refs", "passport_claim")
BAND_VALUE = {"clear": 0.0, "monitor": 0.45, "freeze": 0.725, "escalate": 0.925}
XBANK_MONEY_WEIGHT = 0.35              # a cross-bank money edge (>= 5% of x's flow) = one mid trace, like common_exit
XBANK_LINK_MIN = STRONG_LINK           # same rule as ring growth: one weak link never joins (P3)
EVIDENCE_LINK_TYPES = ("common_source", "common_exit", "shared_fingerprint")   # refs that can meet across banks
REF_PREFIX = "ref:"                    # evidence refs are tokenised too (merchant refs are account ids)
JOINED_COLUMNS = ("account_id", "bank", "token", "score_alone", "score_joined", "band_alone", "band_joined",
                  "xbank_ring_neighbours", "disclosed")

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
RESULTS_DIR = ROOT / "results"
SUMMARY_PATH = RESULTS_DIR / "p4_join_summary.md"


# --------------------------------------------------------------------------------------------
# payload pieces (each bank computes these from its own data)

def _evidence_keys(links) -> pd.DataFrame:
    """account_id, ref (raw evidence key) for link types whose refs can meet across banks."""
    if links is None or len(links) == 0:
        return pd.DataFrame(columns=["account_id", "ref"])
    lk = links[links.type.isin(EVIDENCE_LINK_TYPES)]
    keys = [list(ev[0::3]) if t != "shared_fingerprint" else list(ev)
            for t, ev in zip(lk.type.to_numpy(), lk.evidence.to_numpy())]
    pairs = pd.DataFrame({"a": lk.a.to_numpy(), "b": lk.b.to_numpy(), "ref": keys}).explode("ref").dropna()
    both = pd.concat([pairs[["a", "ref"]].rename(columns={"a": "account_id"}),
                      pairs[["b", "ref"]].rename(columns={"b": "account_id"})])
    return both.drop_duplicates()


def evidence_ref_map(links, key: bytes) -> dict:
    """{account_id: sorted tokenised evidence refs}."""
    ek = _evidence_keys(links)
    if len(ek) == 0:
        return {}
    tok = {k: tokenize(REF_PREFIX + str(k), key) for k in ek.ref.unique()}
    ek = ek.assign(ref=ek.ref.map(tok))
    return {a: sorted(set(r)) for a, r in ek.groupby("account_id").ref}


def reason_code_map(reasons) -> dict:
    """{account_id: reason-code names, strongest first} (names only, no text or txn ids)."""
    if reasons is None or len(reasons) == 0:
        return {}
    r = reasons.sort_values(["account_id", "strength"], ascending=[True, False], kind="stable")
    return {a: list(dict.fromkeys(c)) for a, c in r.groupby("account_id").code}


def passport_claims(passports) -> dict:
    """{merchant account_id: claim string} for passports still honoured."""
    if passports is None or len(passports) == 0:
        return {}
    p = passports
    if "withdrawn_at" in p.columns:
        p = p[p.withdrawn_at.isna()]
    return {m: f"{c}@{pd.Timestamp(i):%Y-%m-%d}" for m, c, i in zip(p.merchant_id, p.claim, p.issued)}


def xbank_counterparties(transactions, bank: str) -> pd.Series:
    """Raw ids of the other banks' accounts on `bank`'s cross-bank payments (bank-side knowledge)."""
    t = transactions[["src_account", "dst_account", "src_bank", "dst_bank"]]
    inside = (t.src_bank != "external") & (t.dst_bank != "external") & (t.src_bank != t.dst_bank)
    t = t[inside]
    out = pd.concat([t.loc[t.src_bank == bank, "dst_account"], t.loc[t.dst_bank == bank, "src_account"]])
    return pd.Series(sorted(out.unique()), dtype=object)


def _token_list(xbank_tokens) -> list:
    if xbank_tokens is None:
        return []
    if isinstance(xbank_tokens, pd.DataFrame):
        xbank_tokens = xbank_tokens["token"]
    return list(dict.fromkeys(xbank_tokens))


def _payload(own: pd.DataFrame, tok: dict, reason_map: dict, ref_map: dict, claims: dict,
             xtokens: list, threshold: float) -> pd.DataFrame:
    sel = own[own.p_mule >= threshold]
    ids = sel.account_id.to_numpy()
    a = pd.DataFrame({
        "token": [tok[i] for i in ids],
        "band": sel.band.to_numpy(),
        "reason_codes": [reason_map.get(i, []) for i in ids],
        "link_evidence_refs": [ref_map.get(i, []) for i in ids],
        "passport_claim": [claims.get(i) for i in ids],
    })
    seen = set(a.token)
    extra = [t for t in xtokens if t not in seen]
    bad = [t for t in extra if not _TOKEN_RE.fullmatch(str(t))]
    if bad:
        raise ValueError(f"xbank_tokens must be HMAC tokens, got e.g. {str(bad[0])[:4]}...")
    b = pd.DataFrame({"token": extra, "band": None, "reason_codes": [[] for _ in extra],
                      "link_evidence_refs": [[] for _ in extra], "passport_claim": None})
    out = pd.concat([a, b], ignore_index=True) if len(b) else a
    return out[list(SHARED_FIELDS)]


def shared_payload(bank: str, scores, reasons, links, xbank_tokens, threshold: float, key: bytes,
                   passports=None):
    """What one bank sends: DataFrame with exactly SHARED_FIELDS.

    Rows: accounts with own score >= `threshold`, plus every token already on its cross-bank payments.
    `scores` are the bank's own scores (one row per account; filtered to `bank` when it carries a
    `bank` column). `xbank_tokens`: counterparty tokens (iterable or a frame with `token`), or None.
    """
    own = scores[scores.bank == bank] if "bank" in scores.columns else scores
    tok = tokenize_many(own.account_id, key)
    return _payload(own, tok, reason_code_map(reasons), evidence_ref_map(links, key), passport_claims(passports),
                    _token_list(xbank_tokens), threshold)


# --------------------------------------------------------------------------------------------
# matching service

_TOKEN_RE = re.compile(r"[0-9a-f]{32}")


def _check_crossing(payload) -> None:
    """Refuse anything but tokens, known bands, tokenised refs and passport claims."""
    toks = payload.token.astype(str)
    if not toks.map(lambda t: bool(_TOKEN_RE.fullmatch(t))).all():
        raise ValueError("payload tokens must be 32 lowercase hex chars (HMAC tokens, never raw ids)")
    bands = payload.band.dropna()
    if not bands.isin(BAND_VALUE.keys()).all():
        raise ValueError(f"payload bands must be one of {tuple(BAND_VALUE)}")
    refs = [r for rs in payload.link_evidence_refs for r in rs]
    if not all(_TOKEN_RE.fullmatch(str(r)) for r in refs):
        raise ValueError("link evidence refs must be tokenised")


class MatchingService:
    """Sees tokens only. Takes no key and stores no raw IDs."""

    def __init__(self) -> None:
        self.payloads: dict = {}

    def receive(self, bank: str, payload) -> None:
        if list(payload.columns) != list(SHARED_FIELDS):
            raise ValueError(f"payload fields must be exactly {SHARED_FIELDS}, got {list(payload.columns)}")
        _check_crossing(payload)
        self.payloads[bank] = payload.drop_duplicates("token").reset_index(drop=True)

    def joined(self):
        """Tokens seen by both banks, with each side's fields.

        Columns: token, then `<field>_<bank>` for every other field and bank."""
        banks = sorted(self.payloads)
        if len(banks) < 2:
            return pd.DataFrame(columns=["token"])
        out = None
        for b in banks:
            p = self.payloads[b].rename(columns={f: f"{f}_{b}" for f in SHARED_FIELDS if f != "token"})
            p[f"_seen_{b}"] = True
            out = p if out is None else out.merge(p, on="token", how="outer")
        seen = [f"_seen_{b}" for b in banks]
        n = out[seen].fillna(False).astype(bool).sum(axis=1)
        return out[n >= 2].drop(columns=seen).reset_index(drop=True)


# --------------------------------------------------------------------------------------------
# joined rescoring

@dataclass
class JoinContext:
    """Everything the sweep reuses across thresholds (each bank's own knowledge, side by side)."""
    own: pd.DataFrame          # account_id, bank, p_mule, band (score alone, test months)
    tok: dict                  # account_id -> token
    reason_map: dict
    ref_map: dict
    xtokens: dict              # bank -> counterparty tokens on its cross-bank payments
    money_terms: pd.DataFrame  # x, y (cross-bank, y's money share of x's flow >= 5%)
    raw_links: pd.DataFrame    # per-type links with at least one cross-bank pair


def _score_alone(tables, scores) -> pd.DataFrame:
    acc = tables["accounts"][["account_id", "bank"]]
    s = scores
    if "scoring_date" in s.columns and s.account_id.duplicated().any():
        s = test_month_account_scores(s)
    own = acc.merge(s[["account_id", "p_mule"]], on="account_id", how="left")
    own["p_mule"] = own.p_mule.fillna(0.0).astype(float)
    own["band"] = bands_of(own.p_mule.to_numpy())
    return own


def _money_terms(money: pd.DataFrame, bank: pd.Series) -> pd.DataFrame:
    m = money[["src", "dst", "amount"]]
    m = m[m.src.isin(bank.index) & m.dst.isin(bank.index)]
    flow = pd.concat([m.groupby("src").amount.sum(), m.groupby("dst").amount.sum()]).groupby(level=0).sum()
    m = m[bank.reindex(m.src).to_numpy() != bank.reindex(m.dst).to_numpy()]
    both = pd.concat([m.rename(columns={"src": "x", "dst": "y"}), m.rename(columns={"dst": "x", "src": "y"})])
    pair = both.groupby(["x", "y"], as_index=False).amount.sum()
    pair = pair[pair.amount / pair.x.map(flow).to_numpy() >= MONEY_EDGE_MIN_SHARE]
    return pair[["x", "y"]].reset_index(drop=True)


def build_context(tables, scores, links, key: bytes) -> JoinContext:
    own = _score_alone(tables, scores)
    bank = own.set_index("account_id").bank
    money = tables.get("money_edges")
    if money is None:
        money = money_edges(tables["transactions"])
    tok = tokenize_many(own.account_id, key)
    xt = {}
    for b in sorted(own.bank.unique()):
        cps = xbank_counterparties(tables["transactions"], b)
        xt[b] = [tok[i] if i in tok else tokenize(i, key) for i in cps]
    lk = links if links is not None else pd.DataFrame(columns=["a", "b", "type", "weight", "evidence"])
    # only link types whose refs can meet at the service count across banks (cohort and sync send none)
    cross = (bank.reindex(lk.a).to_numpy() != bank.reindex(lk.b).to_numpy()) & lk.type.isin(EVIDENCE_LINK_TYPES).to_numpy()
    return JoinContext(own=own, tok=tok, reason_map=reason_code_map(tables.get("reasons")),
                       ref_map=evidence_ref_map(lk, key), xtokens=xt,
                       money_terms=_money_terms(money, bank), raw_links=lk[cross].reset_index(drop=True))


def _combine_terms(x, y, terms) -> pd.DataFrame:
    df = pd.DataFrame({"x": x, "y": y, "log_keep": np.log1p(-np.clip(terms, 0, 1 - 1e-12))})
    return df.groupby(["x", "y"], as_index=False).log_keep.sum()


def score_with_context(ctx: JoinContext, threshold: float, passports=None, min_strength: float = XBANK_LINK_MIN) -> pd.DataFrame:
    """JOINED_COLUMNS for every account at one share threshold.

    `min_strength` = 0 is the loose variant (every cross-bank trace counts, also a lone weak one),
    reported next to the default to show what the strong-link rule costs and saves."""
    own = ctx.own
    claims = passport_claims(passports)
    svc = MatchingService()
    for b, part in own.groupby("bank", sort=True):
        svc.receive(b, _payload(part, ctx.tok, ctx.reason_map, ctx.ref_map, claims, ctx.xtokens[b], threshold))
    matched = svc.joined()
    banks = sorted(svc.payloads)

    # each bank learns, per counterparty token it sent, the band the other bank disclosed
    told = {}
    for b in banks:
        for o in banks:
            if o == b:
                continue
            col = f"band_{o}"
            rows = matched[matched[col].notna() & matched[f"band_{b}"].isna()] if f"band_{b}" in matched else matched
            told.update(dict(zip(rows.token, rows[col])))
    # a link match (refs meeting at the service) tells each side the other end's disclosed band
    band_of = {}
    for b in banks:
        p = svc.payloads[b]
        band_of.update(dict(zip(p.loc[p.band.notna(), "token"], p.loc[p.band.notna(), "band"])))
    disclosed = set(band_of)

    tok = ctx.tok
    parts = []
    # a cross-bank money edge is one trace (weight XBANK_MONEY_WEIGHT) of the pair, seen by both
    # banks as a payment token the other side disclosed; it joins only with other traces (>= 0.55)
    mt = ctx.money_terms
    mt = mt[mt.y.map(tok).isin(told.keys()) & mt.x.map(tok).isin(disclosed)]
    lo, hi = np.minimum(mt.x.to_numpy(), mt.y.to_numpy()), np.maximum(mt.x.to_numpy(), mt.y.to_numpy())
    money_links = pd.DataFrame({"a": lo, "b": hi, "type": "xbank_money", "weight": XBANK_MONEY_WEIGHT,
                                "evidence": [[] for _ in range(len(mt))]}).drop_duplicates(["a", "b"])
    lk = ctx.raw_links
    if len(lk):
        lk = passport_mod.apply(lk, passports)
        lk = lk[lk.a.map(tok).isin(disclosed) & lk.b.map(tok).isin(disclosed)]
    lk = pd.concat([lk, money_links], ignore_index=True) if len(money_links) else lk
    if len(lk):
        comb = combine_links(lk)
        comb = comb[comb.strength >= min_strength]
        if len(comb):
            for x, y in (("a", "b"), ("b", "a")):
                v = comb[y].map(tok).map(band_of).map(BAND_VALUE).fillna(0.0).to_numpy()
                parts.append(_combine_terms(comb[x].to_numpy(), comb[y].to_numpy(), comb.strength.to_numpy() * v))
    out = own.rename(columns={"p_mule": "score_alone", "band": "band_alone"}).copy()
    out["token"] = out.account_id.map(tok)
    if parts:
        t = pd.concat(parts).groupby(["x", "y"], as_index=False).log_keep.sum()
        t["term"] = -np.expm1(t.log_keep)
        t = t[t.term > 0]
        flagged = t.y.map(tok).map(band_of).isin(ACTION_BANDS)
        nb = t[flagged.to_numpy()].groupby("x").y.nunique()
        keep = t.groupby("x").log_keep.sum()
        out["score_joined"] = 1.0 - (1.0 - out.score_alone) * np.exp(out.account_id.map(keep).fillna(0.0))
        out["xbank_ring_neighbours"] = out.account_id.map(nb).fillna(0).astype(int)
    else:
        out["score_joined"] = out.score_alone
        out["xbank_ring_neighbours"] = 0
    out["score_joined"] = np.maximum(out.score_joined.to_numpy(), out.score_alone.to_numpy())
    out["band_joined"] = bands_of(out.score_joined.to_numpy())
    out["disclosed"] = out.token.isin(disclosed)
    return out[list(JOINED_COLUMNS)].reset_index(drop=True)


def joined_scores(tables, features, scores, links, threshold: float, key: bytes, passports=None):
    """DataFrame account_id, bank, score_alone, score_joined, band_alone, band_joined.

    (Also token, xbank_ring_neighbours, disclosed.) `features` is unused: the model is not re-run
    (it was trained with xbank_ring_neighbours = 0); see the module docstring."""
    return score_with_context(build_context(tables, scores, links, key), threshold, passports)


# --------------------------------------------------------------------------------------------
# pipeline step

def _key() -> bytes:
    from xbank.tokens import env_file_key, join_key
    try:
        return join_key()
    except KeyError:
        k = env_file_key()
        if k is not None:
            return k
    import secrets
    print("[join] AXENTRA_JOIN_KEY not set: using a one-off random key (tokens change each run)")
    return secrets.token_bytes(32)


def md_table(df) -> str:
    """Plain markdown table (no tabulate dependency)."""
    def cell(v):
        return f"{v:.4g}" if isinstance(v, float) else str(v)
    rows = ["| " + " | ".join(df.columns) + " |", "|" + "---|" * len(df.columns)]
    rows += ["| " + " | ".join(cell(v) for v in r) + " |" for r in df.itertuples(index=False)]
    return "\n".join(rows)


def summary_text(curve, curve_off, op, js, passports, withdrawn, accounts, rings, head, curve_loose=None,
                 alone=None) -> str:
    from xbank.disclosure import active_rings
    mule = accounts.set_index("account_id").is_mule
    js = js.assign(is_mule=js.account_id.map(mule).fillna(False).astype(bool))
    act_a, act_j = js.band_alone.isin(ACTION_BANDS), js.band_joined.isin(ACTION_BANDS)
    L = ["# P4: cross-bank join, disclosure budget, merchant passport", "",
         f"**Headline:** {head}", "",
         f"Operating point: share threshold **{op.threshold}** (each bank shares its own accounts with score >= "
         f"{op.threshold}, plus counterparty tokens on its cross-bank payments, which carry no fields).", "",
         "## Disclosure curve (passports on)", "", md_table(curve), "",
         "## Same sweep with passports off", "", md_table(curve_off), "",
         "## Loose variant: every cross-bank trace counts (no strong-link rule)", "",
         "Shown to price the rule, not used: it buys a few points of ring detection with many honest "
         "customers frozen.", "", md_table(curve_loose) if curve_loose is not None else "(not run)", "",
         (f"Ring detection with each bank alone: {100 * alone:.1f}% (B8.1: at least one member at freeze+). "
          "The own-account model already reaches most rings, so under this metric the strict join adds "
          "little; its value is the cross-bank evidence and the whole-ring view, at a disclosure cost "
          "shown above." if alone is not None else ""), "",
         "## Scores alone vs joined (all 40k accounts, operating point)", "",
         "| band | alone | joined |", "|---|---|---|"]
    for b in ("clear", "monitor", "freeze", "escalate"):
        L.append(f"| {b} | {(js.band_alone == b).sum():,} | {(js.band_joined == b).sum():,} |")
    act = active_rings(rings)
    members = accounts[accounts.ring_id.isin(act)]
    two = members.groupby("ring_id").bank.nunique()
    two = set(two[two > 1].index)
    tm = js[js.account_id.isin(members.loc[members.ring_id.isin(two), "account_id"])]
    raised = (act_j & ~act_a)
    L += ["",
          f"- Accounts raised to freeze+ by the join: {int(raised.sum()):,} "
          f"({int((raised & js.is_mule).sum()):,} mules, {int((raised & ~js.is_mule).sum()):,} honest).",
          f"- Mule accounts actioned in two-bank rings ({len(two)} active rings, {len(tm):,} accounts): "
          f"alone {int(tm.band_alone.isin(ACTION_BANDS).sum()):,}, joined {int(tm.band_joined.isin(ACTION_BANDS).sum()):,}.",
          f"- Accounts with a cross-bank neighbour at freeze+ (`xbank_ring_neighbours` > 0): "
          f"{int((js.xbank_ring_neighbours > 0).sum()):,}.",
          f"- Customers disclosed with a band: {int(js.disclosed.sum()):,} of {len(js):,} "
          f"({100 * js.disclosed.mean():.2f}%). Counterparty tokens (no fields) are not counted: almost every "
          "account has a cross-bank payment, and those tokens tell the service nothing about the customer.",
          "", "## Merchant passport", "",
          f"- Issued at 1 May (each bank for its own merchants): {len(passports):,} of "
          f"{int((accounts.type == 'merchant').sum()):,} merchant accounts.",
          f"- Withdrawn by 30 Jun: {len(withdrawn):,}"
          + (f" ({withdrawn.withdraw_reason.str.split(' \\(').str[0].value_counts().to_dict()})" if len(withdrawn) else "")
          + "; withdrawn passports are not honoured in the joined score.",
          ("- **Measured effect: none on bands.** The passports-on and passports-off curves are identical: "
           "the links they down-weight are not the ones that lift any account.\n"
           if curve_off is not None and curve.equals(curve_off) else "")
          + "- Effect: links through a passport merchant x 0.4; never drops a link. "
          "The model feature `passport_weight` stays 0 (the P2 model was trained with it at 0).",
          "", "## What crosses the boundary", "",
          "Per token: band, reason-code names, tokenised link-evidence refs (victim / exit / device keys, "
          "HMAC'd with the join key, so merchant refs never show an account id), passport claim. "
          "The matching service takes no key; it only returns tokens both banks sent.", ""]
    return "\n".join(L)


def main() -> None:
    import time
    from xbank import disclosure
    t0 = time.perf_counter()
    key = _key()
    accounts = pd.read_parquet(DATA_DIR / "accounts.parquet")
    tx = pd.read_parquet(DATA_DIR / "transactions.parquet")
    rings = pd.read_parquet(DATA_DIR / "rings.parquet")
    scores = pd.read_parquet(DATA_DIR / "scores.parquet", columns=["account_id", "scoring_date", "p_mule", "band"])
    reasons = pd.read_parquet(DATA_DIR / "reasons.parquet")
    money = pd.read_parquet(DATA_DIR / "money_edges.parquet")
    links = pd.read_parquet(DATA_DIR / "link_edges.parquet")
    links["evidence"] = links.evidence.map(list)
    tables = {"accounts": accounts, "transactions": tx, "rings": rings, "reasons": reasons, "money_edges": money}

    from core.links import TEST_START
    end = pd.Timestamp("2026-07-01")
    elig = passport_mod.eligible_merchants(accounts, tx, scores, TEST_START)
    issued = passport_mod.issue(elig, TEST_START, key)
    withdrawn = passport_mod.withdrawals(issued, tx, scores, end)
    passports = issued.merge(withdrawn[["merchant_id", "withdrawn_at", "withdraw_reason"]], on="merchant_id", how="left")
    passports.to_parquet(DATA_DIR / "passports.parquet", index=False)
    print(f"[join] passports issued {len(issued):,}, withdrawn {len(withdrawn):,} ({time.perf_counter() - t0:.0f}s)")

    ctx = build_context(tables, scores, links, key)
    print(f"[join] context: {len(ctx.money_terms):,} cross-bank money terms, {len(ctx.raw_links):,} cross-bank "
          f"links ({time.perf_counter() - t0:.0f}s)")
    curve = disclosure.sweep_with_context(ctx, accounts, rings, passports=passports)
    curve_off = disclosure.sweep_with_context(ctx, accounts, rings, passports=None)
    curve_loose = disclosure.sweep_with_context(ctx, accounts, rings, passports=passports, min_strength=0.0)
    curve_loose.to_csv(RESULTS_DIR / "disclosure_curve_loose.csv", index=False)
    RESULTS_DIR.mkdir(exist_ok=True)
    curve.to_csv(RESULTS_DIR / disclosure.CURVE_CSV, index=False)
    curve_off.to_csv(RESULTS_DIR / "disclosure_curve_passports_off.csv", index=False)
    disclosure.plot(curve, RESULTS_DIR / disclosure.CURVE_PNG, alone=disclosure.alone_rate(ctx, accounts, rings),
                    loose=curve_loose)
    op = disclosure.operating_point(curve)
    js = score_with_context(ctx, float(op.threshold), passports)
    js.to_parquet(DATA_DIR / "joined_scores.parquet", index=False)
    head = disclosure.headline(curve)
    SUMMARY_PATH.write_text(summary_text(curve, curve_off, op, js, issued, withdrawn, accounts, rings, head,
                                         curve_loose, disclosure.alone_rate(ctx, accounts, rings)),
                            encoding="utf-8")
    print(f"[join] {head} ({time.perf_counter() - t0:.0f}s)")
