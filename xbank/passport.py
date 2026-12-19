"""Merchant passport: weighted counter-evidence issued by the merchant's own bank (B6). Phase 4.

First feature to cut if behind ("designed, not built").

A bank issues passports for its **own** merchant accounts only, from its own transactions. The
passport carries the merchant token, a claim and an issue date (no customer data); the other bank
honours it without verification by multiplying link weights through that merchant by 0.4. It never
blocks a link, and it is withdrawn when the merchant starts receiving from flagged accounts or its
repeat-customer share falls below p25. Withdrawal applies forward only.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from xbank.tokens import tokenize_many

# Rule: link weights through a passport merchant x 0.4. (B3.2's "0.15" for common_exit is this
# rounded: 0.35 x 0.4 = 0.14. The multiplier wins.)
PASSPORT_MULTIPLIER = 0.4
MIN_STEADY_MONTHS = 3
REPEAT_SHARE_ISSUE_PCT = 0.50          # >= p50 of merchants to issue
REPEAT_SHARE_WITHDRAW_PCT = 0.25       # < p25 withdraws
MIN_MONTHLY_INFLOWS = 5                # "steady retail": at least this many customer payments every month
MAX_MONTHLY_CV = 0.5                   # ... and monthly payment counts with CV <= 0.5
FLAGGED_INFLOW_SHARE = 0.05            # "receives from flagged accounts" = >= 5% of its inflow amount
                                       # (a shop with ~200 customers almost always has one flagged payer:
                                       # "any payment" left 7 of 1,200 merchants eligible, all withdrawn)
BASE_DAYS = 90                         # withdrawal share counts the 90 days of inflow before issue too
ACTION_BANDS = ("freeze", "escalate")
PASSPORT_COLUMNS = ("merchant_id", "bank", "token", "claim", "issued")


def _inflows(transactions, merchant_ids, start=None, end=None) -> pd.DataFrame:
    t = transactions
    if "exit_type" in t.columns:                       # retail payments only (QR / card), the passport's claim
        t = t[t.exit_type == "merchant_qr"]
    t = t[["ts", "src_account", "dst_account", "amount"]]
    t = t[t.dst_account.isin(merchant_ids)]
    if start is not None:
        t = t[t.ts >= pd.Timestamp(start)]
    if end is not None:
        t = t[t.ts < pd.Timestamp(end)]
    return t


def repeat_share(inflows: pd.DataFrame) -> pd.Series:
    """Per merchant: share of its customer payments made by payers who paid it at least twice."""
    if len(inflows) == 0:
        return pd.Series(dtype=float)
    n = inflows.groupby(["dst_account", "src_account"]).size().rename("n").reset_index()
    total = n.groupby("dst_account").n.sum()
    rep = n[n.n >= 2].groupby("dst_account").n.sum().reindex(total.index, fill_value=0)
    return (rep / total).astype(float)


def _flagged_share(inflows: pd.DataFrame, flagged_mask) -> pd.Series:
    """Per merchant: share of its inflow amount that came from already-flagged payers."""
    total = inflows.groupby("dst_account").amount.sum()
    bad = inflows[flagged_mask].groupby("dst_account").amount.sum().reindex(total.index, fill_value=0.0)
    return (bad / total).fillna(0.0)


def first_flagged(scores) -> pd.Series:
    """Per account: the first scoring date it reached freeze or escalate (daily `scores` table)."""
    s = scores[scores.band.isin(ACTION_BANDS)]
    return s.groupby("account_id").scoring_date.min()


def eligible_merchants(accounts, transactions, scores, as_of):
    """DataFrame merchant account_id, bank, eligible (bool), reasons. Own bank's merchants only.

    Criteria at `as_of` (B6): >= 3 complete months of steady retail inflows, repeat-customer share
    >= p50 of merchants, kyc_verified, and no inflow from an account already at freeze/escalate."""
    as_of = pd.Timestamp(as_of).normalize()
    m = accounts.loc[accounts.type == "merchant", ["account_id", "bank", "kyc_verified"]].reset_index(drop=True)
    ids = set(m.account_id)
    month0 = (as_of - pd.offsets.MonthBegin(1)) if as_of.day != 1 else as_of
    start = month0 - pd.DateOffset(months=MIN_STEADY_MONTHS)
    inf = _inflows(transactions, ids, start, month0)
    monthly = (inf.assign(month=inf.ts.dt.to_period("M")).groupby(["dst_account", "month"]).size()
               .unstack(fill_value=0).reindex(m.account_id, fill_value=0))
    months = [p for p in pd.period_range(start, month0 - pd.Timedelta(days=1), freq="M")]
    monthly = monthly.reindex(columns=months, fill_value=0)
    counts = monthly.to_numpy(dtype=float)
    mean = counts.mean(axis=1)
    cv = np.divide(counts.std(axis=1), mean, out=np.full(len(mean), np.inf), where=mean > 0)
    steady = (counts >= MIN_MONTHLY_INFLOWS).all(axis=1) & (cv <= MAX_MONTHLY_CV)

    rs_s = repeat_share(_inflows(transactions, ids, None, as_of))
    rs = rs_s.reindex(m.account_id).fillna(0.0).to_numpy()
    # p50 over merchants that had retail payments (zero-inflow merchants would drag it down)
    p50 = float(np.quantile(rs_s.to_numpy(), REPEAT_SHARE_ISSUE_PCT)) if len(rs_s) else 0.0
    repeat_ok = rs >= p50

    flagged = first_flagged(scores[scores.scoring_date < as_of])
    inf_all = _inflows(transactions, ids, None, as_of)
    when = inf_all.src_account.map(flagged)
    dirty = set(_flagged_share(inf_all, when.notna() & (inf_all.ts >= when)).pipe(
        lambda r: r[r >= FLAGGED_INFLOW_SHARE]).index)
    clean = ~m.account_id.isin(dirty).to_numpy()
    kyc = m.kyc_verified.fillna(False).astype(bool).to_numpy()

    checks = {"not steady 3 months": steady, f"repeat share below p50 ({p50:.2f})": repeat_ok,
              "no KYC": kyc, f"inflow from flagged accounts >= {FLAGGED_INFLOW_SHARE:.0%}": clean}
    reasons = []
    for i in range(len(m)):
        failed = [name for name, ok in checks.items() if not ok[i]]
        reasons.append("; ".join(failed) if failed else "steady, repeat customers, KYC, no flagged inflow")
    out = m[["account_id", "bank"]].copy()
    out["eligible"] = steady & repeat_ok & kyc & clean
    out["repeat_share"] = rs
    out["reasons"] = reasons
    return out


def issue(eligible: pd.DataFrame, as_of, key: bytes) -> pd.DataFrame:
    """Passports for the eligible merchants: PASSPORT_COLUMNS (token, claim, issue date; no customer data)."""
    e = eligible[eligible.eligible]
    tok = tokenize_many(e.account_id, key)
    return pd.DataFrame({
        "merchant_id": e.account_id.to_numpy(), "bank": e.bank.to_numpy(),
        "token": e.account_id.map(tok).to_numpy(),
        "claim": "steady_retail_merchant", "issued": pd.Timestamp(as_of).normalize(),
    }, columns=list(PASSPORT_COLUMNS))


def _active(passports) -> set:
    if passports is None or len(passports) == 0:
        return set()
    p = passports
    if "withdrawn_at" in p.columns:
        p = p[p.withdrawn_at.isna()]
    return set(p.merchant_id)


def apply(links, passports):
    """Return `links` with weights through passport merchants multiplied by PASSPORT_MULTIPLIER.

    Never drops a link. Only edges whose evidence names the merchant are touched. Passports with a
    `withdrawn_at` date are no longer honoured."""
    out = links.copy()
    active = _active(passports)
    if not active or len(out) == 0:
        return out
    ev = out.evidence.explode()
    hit = ev[ev.isin(active)].index.unique()
    out["weight"] = out.weight.astype(float)
    out.loc[hit, "weight"] = out.loc[hit, "weight"] * PASSPORT_MULTIPLIER
    return out


def withdrawals(passports, transactions, scores, as_of):
    """Passports to withdraw at `as_of` (inflow from freeze/escalate accounts, or repeat share < p25).

    Rescoring after a withdrawal applies from that date forward; earlier scores are not rewritten.
    Returns the withdrawn passports with `withdrawn_at` (the flagged payment that brings flagged
    payers to >= 5% of the merchant's retail inflow since issue, else `as_of`) and
    `withdraw_reason`."""
    cols = list(PASSPORT_COLUMNS) + ["withdrawn_at", "withdraw_reason"]
    if passports is None or len(passports) == 0:
        return pd.DataFrame(columns=cols)
    as_of = pd.Timestamp(as_of)
    ids = set(passports.merchant_id)
    issued = passports.set_index("merchant_id").issued
    inf = _inflows(transactions, ids, None, as_of)
    inf = inf[inf.ts >= inf.dst_account.map(issued)]
    flagged = first_flagged(scores[scores.scoring_date < as_of])
    when = inf.src_account.map(flagged)
    mask = when.notna() & (inf.ts >= when)
    c = inf.assign(bad=np.where(mask, inf.amount, 0.0)).sort_values(["dst_account", "ts"], kind="stable")
    g = c.groupby("dst_account")
    # denominator starts from the merchant's retail inflow in the BASE_DAYS before issue, so one
    # flagged payment the day after issue is not "100% of inflow"
    pre = _inflows(transactions, ids, None, None)
    pre = pre[(pre.ts < pre.dst_account.map(issued)) & (pre.ts >= pre.dst_account.map(issued) - pd.Timedelta(days=BASE_DAYS))]
    base = pre.groupby("dst_account").amount.sum()
    c["cum_share"] = g.bad.cumsum() / (g.amount.cumsum() + c.dst_account.map(base).fillna(0.0))
    first_hit = c[(c.bad > 0) & (c.cum_share >= FLAGGED_INFLOW_SHARE)].groupby("dst_account").ts.min()

    # p25 over every merchant account (QR/card payees inside the banks) in the same window
    start = pd.Timestamp(passports.issued.min())
    shop = transactions[(transactions.dst_bank != "external") & (transactions.ts >= start) & (transactions.ts < as_of)]
    if "exit_type" in shop.columns:
        shop = shop[shop.exit_type == "merchant_qr"]
    pool = repeat_share(shop[["ts", "src_account", "dst_account", "amount"]])
    p25 = float(np.quantile(pool.to_numpy(), REPEAT_SHARE_WITHDRAW_PCT)) if len(pool) else 0.0
    rs = repeat_share(inf).reindex(sorted(ids)).fillna(0.0)
    low = set(rs[rs < p25].index)

    rows = []
    for _, p in passports.iterrows():
        mid = p.merchant_id
        if mid in first_hit.index:
            rows.append({**p.to_dict(), "withdrawn_at": first_hit[mid],
                         "withdraw_reason": f"inflow from flagged accounts >= {FLAGGED_INFLOW_SHARE:.0%}"})
        elif mid in low:
            rows.append({**p.to_dict(), "withdrawn_at": as_of, "withdraw_reason": f"repeat share below p25 ({p25:.2f})"})
    return pd.DataFrame(rows, columns=cols)
