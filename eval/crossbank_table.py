"""Cross-bank table: A alone, B alone, joined (passports off), joined (passports on) (B8.5). Phase 6.

Units: planted rings active in the test months (B8.1). A bank alone sees only its own accounts: its
denominator is the active rings with a member in that bank, detected when one of *its* members is at
freeze+ on its own scores. Joined rows use the P4 operating point (share threshold 0.9) on all rings.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

ROWS = ("bank_a_alone", "bank_b_alone", "joined_passports_off", "joined_passports_on")
COLUMNS = ("row", "ring_detection_rate", "lo", "hi", "precision", "false_positives_added",
           "pct_customers_disclosed")
CSV = "crossbank_table.csv"
OPERATING_THRESHOLD = 0.9


def _rate(k: int, n: int) -> tuple:
    from eval.metrics import rate_or_count
    r = rate_or_count(k, n)
    if r["kind"] == "count":
        return (np.nan, np.nan, np.nan)
    return (round(r["rate"], 4), round(r["lo"], 4), round(r["hi"], 4))


def _row(name, js, accounts, rings, band_col, bank=None, fp=0, disclosed=0.0) -> dict:
    from core.score import ACTION_BANDS
    from xbank.disclosure import active_rings
    act = active_rings(rings)
    m = accounts.loc[accounts.ring_id.isin(act), ["account_id", "ring_id", "bank"]]
    band = js.set_index("account_id")[band_col]
    own = js if bank is None else js[js.bank == bank]
    if bank is not None:
        m = m[m.bank == bank]
    hit = m.assign(a=m.account_id.map(band).isin(ACTION_BANDS)).groupby("ring_id").a.any()
    k, n = int(hit.sum()), int(hit.size)
    flagged = own.loc[own[band_col].isin(ACTION_BANDS), "account_id"]
    mule = accounts.set_index("account_id").is_mule
    prec = float(mule.reindex(flagged).fillna(False).astype(bool).mean()) if len(flagged) else np.nan
    rate, lo, hi = _rate(k, n)
    return {"row": name, "ring_detection_rate": rate, "lo": lo, "hi": hi, "precision": round(prec, 4),
            "false_positives_added": int(fp), "pct_customers_disclosed": round(disclosed, 3),
            "_detected": k, "_n": n}


def _fp_added(js, accounts) -> int:
    from core.score import ACTION_BANDS
    honest = ~js.account_id.map(accounts.set_index("account_id").is_mule).fillna(False).astype(bool)
    return int((js.band_joined.isin(ACTION_BANDS) & ~js.band_alone.isin(ACTION_BANDS) & honest).sum())


def table_from_joined(js_off, js_on, accounts, rings) -> pd.DataFrame:
    rows = [_row("bank_a_alone", js_off, accounts, rings, "band_alone", bank="A"),
            _row("bank_b_alone", js_off, accounts, rings, "band_alone", bank="B")]
    for name, js in (("joined_passports_off", js_off), ("joined_passports_on", js_on)):
        rows.append(_row(name, js, accounts, rings, "band_joined", fp=_fp_added(js, accounts),
                         disclosed=100.0 * float(js.disclosed.mean())))
    out = pd.DataFrame(rows)[list(COLUMNS)].copy()
    out.attrs["counts"] = {r["row"]: (r["_detected"], r["_n"]) for r in rows}
    return out


def joined_pair(tables, scores, links, key: bytes, passports=None):
    """(joined scores passports off, joined scores passports on) at the operating threshold."""
    from xbank.join import build_context, score_with_context
    ctx = build_context(tables, scores, links, key)
    return (score_with_context(ctx, OPERATING_THRESHOLD, None),
            score_with_context(ctx, OPERATING_THRESHOLD, passports))


def crossbank_table(tables, features, scores, links, key: bytes, passports=None):
    """`features` is unused (the join does not re-run the model; see xbank.join)."""
    js_off, js_on = joined_pair(tables, scores, links, key, passports)
    return table_from_joined(js_off, js_on, tables["accounts"], tables["rings"])
