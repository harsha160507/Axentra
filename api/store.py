"""Read-only view over results/ and data/ for the API (B10). Phase 5.

`Store.mock()` returns a small hand-made store with the same JSON shapes, so the UI (P5a) and the
API tests run before real results exist. These shapes are the contract between Track D and Track U.

Everything leaving the store is keyed by token (`joined_scores.token`), never by raw account id:
account ids inside evidence lists are replaced by their tokens too.

Loading is lazy: small tables (joined_scores, reasons, counter_evidence, rings, ring_stats) are read
on first use and cached; the big ones (money_edges, link_edges, features) are read per request with a
parquet row filter, so the API never holds them in memory.
"""
from __future__ import annotations

import json
import math
import re
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

ACTIONED = ("freeze", "escalate")
TABLE_FILES = {"metrics": "metrics.csv", "attacker": "attacker_table.csv",
               "crossbank": "crossbank_table.csv", "disclosure": "disclosure_curve.csv",
               "disclosure_loose": "disclosure_curve_loose.csv"}
ANIMATION_FILE = "attacker_frames.json"
NOT_A_REASON = "COUNTER_EVIDENCE_CHECKED"
# any case, also glued to "_" or a letter/digit; not inside a hex token (no hex char right before or after)
ACCOUNT_ID = re.compile(r"(?<![a-f])AC\d{6}(?![0-9a-f])", re.I)
HELPER_FEATURES = ("in_30d", "out_30d", "outflow_cps_pct_30d", "exit_types_30d", "cohort_size",
                   "shared_fp_undeclared")


class NotFound(LookupError):
    """Unknown token / ring / table, or a results file not written yet (API maps it to 404)."""


def jsonable(v):
    """numpy / pandas values -> plain JSON values (NaN -> None)."""
    if isinstance(v, dict):
        return {str(k): jsonable(x) for k, x in v.items()}
    if isinstance(v, (list, tuple, np.ndarray)):
        return [jsonable(x) for x in v]
    if isinstance(v, (np.bool_, bool)):
        return bool(v)
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.floating, float)):
        return None if math.isnan(v) else round(float(v), 6)
    if v is None or v is pd.NA or v is pd.NaT:
        return None
    if isinstance(v, (pd.Timestamp, datetime)):
        return v.isoformat()
    return v


class Store:
    def __init__(self, results_dir: Path, data_dir: Path, frames: dict | None = None,
                 tables: dict | None = None, animation: dict | None = None) -> None:
        self.results_dir, self.data_dir = Path(results_dir), Path(data_dir)
        self._frames: dict[str, pd.DataFrame] = dict(frames or {})
        self._in_memory = frames is not None
        self._tables = tables
        self._animation = animation
        self._token_of: dict[str, str] | None = None
        self._reversed: set[str] = set()     # tokens whose hold was reversed (B9)

    # ---- loading ----

    def _frame(self, name: str, columns: list[str] | None = None) -> pd.DataFrame:
        if name not in self._frames:
            path = self.data_dir / f"{name}.parquet"
            if not path.exists():
                raise NotFound(f"data/{name}.parquet not found")
            self._frames[name] = pd.read_parquet(path, columns=columns)
        return self._frames[name]

    def _filtered(self, name: str, filters: list, mask_fn) -> pd.DataFrame:
        """Big tables: filter in memory for the mock, parquet row filter for real files."""
        if self._in_memory:
            df = self._frames.get(name, pd.DataFrame())
            return df[mask_fn(df)] if len(df) else df
        path = self.data_dir / f"{name}.parquet"
        if not path.exists():
            return pd.DataFrame()
        return pd.read_parquet(path, filters=filters)

    def _scores(self) -> pd.DataFrame:
        return self._frame("joined_scores")

    def _tok(self) -> dict[str, str]:
        if self._token_of is None:
            s = self._scores()
            self._token_of = dict(zip(s.account_id.astype(str), s.token.astype(str)))
        return self._token_of

    def scrub(self, text) -> str:
        """Free text -> known account ids replaced by their tokens, any other AC id by "[account]"."""
        if text is None:
            return None
        tok = self._tok()
        return ACCOUNT_ID.sub(lambda m: tok.get(m.group(0).upper(), "[account]"), str(text))

    _scrub = scrub

    def _ring_of(self, links: str = "on") -> pd.Series:
        name = "rings_found" if links == "on" else "rings_found_links_off"
        try:
            r = self._frame(name)
        except NotFound:
            return pd.Series(dtype=object)
        return r.drop_duplicates("account_id").set_index("account_id").ring_id

    def _row(self, token: str) -> pd.Series:
        s = self._scores()
        hit = s[s.token == token]
        if hit.empty:
            raise NotFound("unknown token (the API takes tokens, never account ids)")
        return hit.iloc[0]

    # ---- endpoints ----

    @classmethod
    def mock(cls) -> "Store":
        from api.mock_data import mock_frames, mock_tables, mock_animation
        return cls(Path("results"), Path("data"), frames=mock_frames(), tables=mock_tables(),
                   animation=mock_animation())

    def queue(self, bank: str, limit: int = 100) -> list[dict]:
        """[{token, band, score_alone, score_joined, ring_id, money_reachable}], money_reachable desc."""
        s = self._scores()
        q = s[(s.bank == bank) & s.band_joined.isin(ACTIONED)].copy()
        q["ring_id"] = q.account_id.map(self._ring_of("on"))
        try:
            reach = self._frame("ring_stats").set_index("ring_id").money_reachable
        except NotFound:
            reach = pd.Series(dtype=float)
        q["money_reachable"] = q.ring_id.map(reach).fillna(0.0)
        q = q.sort_values(["money_reachable", "score_joined"], ascending=False).head(limit)
        return [jsonable({"token": r.token, "bank": r.bank, "band": r.band_joined,
                          "band_alone": r.band_alone, "score_alone": r.score_alone,
                          "score_joined": r.score_joined, "ring_id": r.ring_id if isinstance(r.ring_id, str) else None,
                          "money_reachable": r.money_reachable})
                for r in q.itertuples()]

    def account(self, token: str) -> dict:
        """{token, bank, band, score_alone, score_joined, features, reasons: [{code, strength,
        txn_ids, text}], counter_evidence: [{check, fired, detail}]}."""
        row = self._row(token)
        aid = row.account_id
        rs = self._frame("reasons")
        rs = rs[(rs.account_id == aid) & (rs.code != NOT_A_REASON)].sort_values("strength", ascending=False)
        ce = self._frame("counter_evidence")
        ce = ce[ce.account_id == aid]
        ring = self._ring_of("on").get(aid)
        return jsonable({
            "token": token, "bank": row.bank, "band": row.band_joined, "band_alone": row.band_alone,
            "score_alone": row.score_alone, "score_joined": row.score_joined,
            "xbank_ring_neighbours": row.xbank_ring_neighbours, "disclosed": row.disclosed,
            "ring_id": ring if isinstance(ring, str) else None,
            "reversed": token in self._reversed,
            "features": self._features(aid),
            "reasons": [{"code": r.code, "strength": r.strength, "fired": r.fired,
                         "txn_ids": list(r.txn_ids), "text": self._scrub(r.text)} for r in rs.itertuples()],
            "counter_evidence": [{"check": c.check, "fired": c.fired, "detail": self._scrub(c.detail)}
                                 for c in ce.itertuples()],
        })

    def _features(self, aid: str) -> dict:
        f = self._filtered("features", [("account_id", "==", aid)], lambda d: d.account_id == aid)
        if f.empty:
            return {}
        try:
            acc = self._frame("account_scores", ["account_id", "scoring_date"])
            day = acc.loc[acc.account_id == aid, "scoring_date"]
            if len(day) and (f.scoring_date == day.iloc[0]).any():
                f = f[f.scoring_date == day.iloc[0]]
        except NotFound:
            pass
        row = f.sort_values("scoring_date").iloc[-1].drop(["account_id"]).drop(list(HELPER_FEATURES), errors="ignore")
        return jsonable(row.to_dict())

    def ring(self, ring_id: str, view: str, links: str, bank: str | None = None) -> dict:
        """{ring_id, stats, nodes: [{token, bank, band, p}], edges: [{source, target, kind:
        "money"|"link", type, weight, evidence}]}.

        `ring_id` is a ring found with links on; `links=off` shows the same accounts with money edges
        only (and each account's links-off ring id), so the split pairs fall apart on screen.
        `view=alone` keeps only one bank's accounts (`bank`, default the ring's largest bank) with
        alone scores; `joined` shows both banks with joined scores."""
        if view not in ("alone", "joined") or links not in ("on", "off"):
            raise ValueError("view must be alone|joined and links on|off")
        if bank is not None and bank not in ("A", "B"):
            raise ValueError("bank must be A or B")
        found = self._frame("rings_found")
        members = found.loc[found.ring_id == ring_id, "account_id"].tolist()
        if not members:
            raise NotFound(f"unknown ring {ring_id}")
        s = self._scores()
        nodes = s[s.account_id.isin(members)]
        if view == "alone":
            bank = bank or nodes.bank.value_counts().idxmax()
            nodes = nodes[nodes.bank == bank]
        ids = nodes.account_id.tolist()
        tok = self._tok()
        off = self._ring_of("off")
        out_nodes = [{"token": n.token, "bank": n.bank,
                      "band": n.band_alone if view == "alone" else n.band_joined,
                      "p": n.score_alone if view == "alone" else n.score_joined,
                      "ring_links_off": off.get(n.account_id) if isinstance(off.get(n.account_id), str) else None}
                     for n in nodes.itertuples()]
        idset = set(ids)
        edges: list[dict] = []
        if not ids:          # e.g. view=alone for a bank with no member in this ring: empty graph
            money = pd.DataFrame(columns=["src", "dst", "amount", "count"])
        else:
            flt = [("src", "in", ids), ("dst", "in", ids)]
            money = self._filtered("money_edges", flt, lambda d: d.src.isin(idset) & d.dst.isin(idset))
        edges += [{"source": tok[m.src], "target": tok[m.dst], "kind": "money", "type": "money",
                  "weight": m.amount, "evidence": [f"Rs {m.amount:,.0f} in {m.count} payments"]}
                 for m in money.itertuples()]
        if links == "on" and ids:
            flt = [("a", "in", ids), ("b", "in", ids)]
            ln = self._filtered("link_edges", flt, lambda d: d.a.isin(idset) & d.b.isin(idset))
            edges += [{"source": tok[e.a], "target": tok[e.b], "kind": "link", "type": e.type,
                       "weight": e.weight, "evidence": [self._scrub(x) for x in e.evidence]}
                      for e in ln.itertuples()]
        try:
            st = self._frame("ring_stats")
            st = st[st.ring_id == ring_id]
            stats = st.iloc[0].drop("ring_id").to_dict() if len(st) else {}
        except NotFound:
            stats = {}
        stats["rings_links_off"] = sorted({n["ring_links_off"] for n in out_nodes if n["ring_links_off"]})
        stats["accounts_in_no_ring_links_off"] = sum(1 for n in out_nodes if not n["ring_links_off"])
        return jsonable({"ring_id": ring_id, "view": view, "links": links, "bank": bank if view == "alone" else None,
                         "stats": stats, "nodes": out_nodes, "edges": edges})

    def lookalike(self) -> dict:
        """The "left out" example (B11 #2): the merchant (one holding a passport if any) with the highest
        joined score that is still clear/monitor, with its passport and counter-evidence computed from its features. Picked by
        account type only (no ground truth)."""
        acc = self._frame("accounts", ["account_id", "type"])
        s = self._scores().merge(acc, on="account_id")
        m = s[(s.type == "merchant") & s.band_joined.isin(("clear", "monitor"))]
        if m.empty:
            raise NotFound("no merchant left out")
        try:
            allpp = self._frame("passports")
        except NotFound:
            allpp = pd.DataFrame(columns=["merchant_id"])
        m = m.assign(has_passport=m.account_id.isin(set(allpp.merchant_id)))
        r = m.sort_values(["has_passport", "score_joined"], ascending=False).iloc[0]   # passported first
        pp = allpp[allpp.merchant_id == r.account_id]
        passport = None
        if len(pp):
            q = pp.iloc[0]
            passport = {"claim": q.claim, "issued": q.issued, "withdrawn_at": q.withdrawn_at,
                        "withdraw_reason": q.withdraw_reason, "active": pd.isna(q.withdrawn_at)}
        f = self._features(r.account_id)
        rep, steady = f.get("repeat_counterparty_share"), f.get("steady_history")
        payroll, biz = f.get("payroll_regular"), f.get("business_like_flows")
        checks = [
            {"check": "repeat_counterparties", "fired": rep is not None and rep >= 0.5,
             "detail": f"{(rep or 0):.0%} of activity with repeat counterparties (regular customers)"},
            {"check": "steady_history", "fired": steady is not None and steady >= 0.5,
             "detail": f"steady weekly takings (steady_history {(steady or 0):.2f}, fires at >= 0.5)"},
            {"check": "retail_billing_pattern", "fired": bool(biz),
             "detail": "business-like flows: many small retail receipts, few large outflows" if biz
             else "no business-like flow pattern"},
            {"check": "payroll_regular", "fired": bool(payroll),
             "detail": "regular salary-like payments" if payroll else "no regular salary-like payments"},
            {"check": "passport", "fired": bool(passport and passport["active"]),
             "detail": ("merchant passport from its own bank, active: links through it weighted x0.4"
                        if passport and passport["active"] else
                        f"passport withdrawn ({passport['withdraw_reason']})" if passport else "no passport")},
        ]
        return jsonable({"token": r.token, "bank": r.bank, "type": "merchant", "band": r.band_joined,
                         "score_alone": r.score_alone, "score_joined": r.score_joined,
                         "passport": passport, "counter_evidence": checks,
                         "why": "looks like a ring fragment (many payers, money moves on) but the checks "
                                "below explain it as a shop, so it stays below freeze and out of the queue"})

    def bank_of(self, token: str) -> str:
        return str(self._row(token).bank)

    def mark_reversed(self, token: str) -> dict:
        """Record a reversed hold and rescore its ring.

        Rescore = the ring's mean joined p_mule recomputed without the account (model not re-run)."""
        row = self._row(token)
        self._reversed.add(token)
        ring_id = self._ring_of("on").get(row.account_id)
        if not isinstance(ring_id, str):
            return {"token": token, "ring_id": None, "mean_p_before": None, "mean_p_without": None}
        found = self._frame("rings_found")
        members = found.loc[found.ring_id == ring_id, "account_id"]
        s = self._scores()
        p = s[s.account_id.isin(members)].set_index("account_id").score_joined
        rest = p.drop(row.account_id, errors="ignore")
        return jsonable({"token": token, "ring_id": ring_id, "mean_p_before": p.mean(),
                         "mean_p_without": rest.mean() if len(rest) else None, "size_without": len(rest),
                         "note": "rescore = ring mean without the account, model not re-run"})

    def table(self, name: str) -> list[dict]:
        if name not in TABLE_FILES:
            raise NotFound(f"unknown table {name}")
        if self._tables is not None:
            if name not in self._tables:
                raise NotFound(f"{name} not available")
            return jsonable(self._tables[name])
        path = self.results_dir / TABLE_FILES[name]
        if not path.exists():
            raise NotFound(f"results/{TABLE_FILES[name]} not written yet")
        df = pd.read_csv(path)
        return jsonable(df.to_dict("records"))

    def animation(self) -> dict:
        if self._animation is not None:
            return self._animation
        path = self.results_dir / ANIMATION_FILE
        if not path.exists():
            raise NotFound(f"results/{ANIMATION_FILE} not written yet")
        return json.loads(path.read_text(encoding="utf-8"))
