"""P4 tokens, join, disclosure budget, passport (B5, B6). Spine: disclosure curve."""
import inspect
import re

import pandas as pd
import pytest

from conftest import TEST_JOIN_KEY
from xbank import disclosure as D
from xbank import join as J
from xbank import passport as P
from xbank import tokens as T

pytestmark = pytest.mark.p4


def test_token_shape_and_determinism():
    t = T.tokenize("A-000123", TEST_JOIN_KEY)
    assert re.fullmatch(r"[0-9a-f]{32}", t)
    assert t == T.tokenize("A-000123", TEST_JOIN_KEY)
    assert t != T.tokenize("A-000124", TEST_JOIN_KEY)
    assert t != T.tokenize("A-000123", bytes.fromhex("22" * 32))


def test_join_key_required(monkeypatch):
    monkeypatch.delenv(T.KEY_ENV, raising=False)
    with pytest.raises(Exception):
        T.join_key()
    monkeypatch.setenv(T.KEY_ENV, "ab" * 8)       # 8 bytes: too short
    with pytest.raises(Exception):
        T.join_key()


def test_matching_service_holds_no_key():
    assert list(inspect.signature(J.MatchingService.__init__).parameters) == ["self"]
    assert not [a for a in vars(J.MatchingService()) if "key" in a.lower()]


def test_shared_payload_has_only_allowed_fields(small_world, small_account_scores, small_reasons, small_links):
    reasons, _ = small_reasons
    acc = small_world["accounts"]
    payload = J.shared_payload("A", small_account_scores, reasons, small_links, None, 0.6, TEST_JOIN_KEY)
    assert list(payload.columns) == list(J.SHARED_FIELDS)
    raw_ids = set(acc.account_id)
    blob = payload.astype(str).to_csv()
    assert not any(rid in blob for rid in list(raw_ids)[:2000]), "raw account IDs crossed the boundary"


def test_scores_alone_and_joined_for_every_account(small_world, small_features, small_scored, small_links):
    js = J.joined_scores(small_world, small_features, small_scored.scores, small_links, 0.6, TEST_JOIN_KEY)
    assert {"account_id", "bank", "score_alone", "score_joined"} <= set(js.columns)
    assert set(js.account_id) == set(small_world["accounts"].account_id)


def test_disclosure_sweep_is_monotone(small_world, small_features, small_scored, small_links):
    curve = D.sweep(small_world, small_features, small_scored.scores, small_links, TEST_JOIN_KEY)
    assert list(curve.columns) == list(D.CURVE_COLUMNS)
    assert list(curve.threshold) == list(D.THRESHOLDS)
    assert curve.pct_customers_disclosed.is_monotonic_increasing   # lower threshold, more shared
    assert curve.pct_customers_disclosed.between(0, 100).all()
    assert re.search(r"\d+(\.\d+)?% of rings.*\d+(\.\d+)?% of customers", D.headline(curve))


def test_passport_multiplier_never_drops_links():
    links = pd.DataFrame([
        {"a": "x", "b": "y", "type": "common_exit", "weight": 0.35, "evidence": ["M1", "T9"]},
        {"a": "x", "b": "z", "type": "common_exit", "weight": 0.35, "evidence": ["M2", "T8"]},
    ])
    passports = pd.DataFrame([{"merchant_id": "M1", "token": "t" * 32, "issued": pd.Timestamp("2026-04-01")}])
    out = P.apply(links, passports)
    assert len(out) == 2
    assert out.loc[out.b == "y", "weight"].iloc[0] == pytest.approx(0.35 * P.PASSPORT_MULTIPLIER)
    assert out.loc[out.b == "z", "weight"].iloc[0] == pytest.approx(0.35)


@pytest.mark.full
def test_full_disclosure_outputs():
    from conftest import DATA, RESULTS, require
    curve = pd.read_csv(require(RESULTS / D.CURVE_CSV))
    assert list(curve.columns) == list(D.CURVE_COLUMNS) and len(curve) == len(D.THRESHOLDS)
    require(RESULTS / D.CURVE_PNG)
    js = pd.read_parquet(require(DATA / "joined_scores.parquet"))
    assert len(js) == 40000 and js[["score_alone", "score_joined"]].notna().all().all()


# --- regression tests for the P4 build decisions (hand-built two-bank world) -----------------

def _tiny(links_rows, money_rows=(), p=None):
    ids = ["A1", "A2", "B1", "B2"]
    accounts = pd.DataFrame({"account_id": ids, "bank": ["A", "A", "B", "B"]})
    p = p or {"A1": 0.40, "A2": 0.05, "B1": 0.95, "B2": 0.05}
    scores = pd.DataFrame({"account_id": ids, "p_mule": [p[i] for i in ids]})
    tx = pd.DataFrame([{"ts": pd.Timestamp("2026-05-02"), "src_account": s, "dst_account": d,
                        "src_bank": s[0], "dst_bank": d[0], "amount": a} for s, d, a in money_rows]
                      or [{"ts": pd.Timestamp("2026-05-02"), "src_account": "A2", "dst_account": "B2",
                           "src_bank": "A", "dst_bank": "B", "amount": 10.0}])
    money = tx.groupby(["src_account", "dst_account"], as_index=False).amount.sum().rename(
        columns={"src_account": "src", "dst_account": "dst"})
    links = pd.DataFrame(links_rows, columns=["a", "b", "type", "weight", "evidence"])
    return {"accounts": accounts, "transactions": tx, "money_edges": money}, scores, links


def _row(js, acc):
    return js.set_index("account_id").loc[acc]


def test_strong_cross_bank_link_to_flagged_account_lifts_score():
    tables, scores, links = _tiny([                         # exit 0.35 + source 0.35 = 0.578 >= 0.55
        {"a": "A1", "b": "B1", "type": "common_exit", "weight": 0.35, "evidence": ["ATM1", "T1", "T2"]},
        {"a": "A1", "b": "B1", "type": "common_source", "weight": 0.35, "evidence": ["V1", "T3", "T4"]}])
    js = J.joined_scores(tables, None, scores, links, 0.3, TEST_JOIN_KEY)
    a1 = _row(js, "A1")
    assert a1.score_joined > a1.score_alone and a1.band_joined in ("freeze", "escalate")
    assert a1.xbank_ring_neighbours == 1
    assert (js.score_joined >= js.score_alone).all()


def test_lone_weak_cross_bank_link_does_not_lift():
    tables, scores, links = _tiny([
        {"a": "A1", "b": "B1", "type": "common_exit", "weight": 0.35, "evidence": ["ATM1", "T1", "T2"]}])
    js = J.joined_scores(tables, None, scores, links, 0.3, TEST_JOIN_KEY)
    assert _row(js, "A1").score_joined == pytest.approx(0.40)
    loose = J.score_with_context(J.build_context(tables, scores, links, TEST_JOIN_KEY), 0.3, min_strength=0.0)
    assert _row(loose, "A1").score_joined > 0.40          # the loose variant would have lifted it


def test_lone_cross_bank_money_edge_does_not_lift_but_joins_with_a_link():
    money = [("B1", "A1", 5000.0)]
    tables, scores, links = _tiny([], money)
    js = J.joined_scores(tables, None, scores, links, 0.3, TEST_JOIN_KEY)
    assert _row(js, "A1").score_joined == pytest.approx(0.40)
    tables, scores, links = _tiny([
        {"a": "A1", "b": "B1", "type": "common_source", "weight": 0.35, "evidence": ["V1", "T1", "T2"]}], money)
    js = J.joined_scores(tables, None, scores, links, 0.3, TEST_JOIN_KEY)
    assert _row(js, "A1").score_joined > 0.40             # money 0.35 + source 0.35 = 0.58 >= 0.55


def test_undisclosed_end_gets_no_link_evidence():
    tables, scores, links = _tiny([
        {"a": "A1", "b": "B1", "type": "common_exit", "weight": 0.35, "evidence": ["ATM1", "T1", "T2"]},
        {"a": "A1", "b": "B1", "type": "common_source", "weight": 0.35, "evidence": ["V1", "T3", "T4"]}])
    js = J.joined_scores(tables, None, scores, links, 0.5, TEST_JOIN_KEY)   # A1 (0.40) not shared
    assert _row(js, "A1").score_joined == pytest.approx(0.40)
    assert not _row(js, "A1").disclosed and _row(js, "B1").disclosed


def test_evidence_refs_are_tokenised_and_counterparties_carry_no_fields():
    links = pd.DataFrame([{"a": "AC000001", "b": "AC000002", "type": "common_exit", "weight": 0.35,
                           "evidence": ["AC009999", "T1", "T2"]}])
    scores = pd.DataFrame({"account_id": ["AC000001", "AC000002"], "p_mule": [0.9, 0.1], "band": ["escalate", "clear"]})
    pay = J.shared_payload("A", scores, None, links, ["c" * 32], 0.5, TEST_JOIN_KEY)
    blob = pay.astype(str).to_csv()
    assert "AC0" not in blob and "T1" not in blob
    assert len(pay) == 2
    cp = pay[pay.token == "c" * 32].iloc[0]
    assert cp.band is None and cp.reason_codes == [] and cp.link_evidence_refs == []


def test_matching_service_returns_only_tokens_both_banks_sent():
    svc = J.MatchingService()
    mk = lambda toks, band: pd.DataFrame({"token": toks, "band": band, "reason_codes": [[]] * len(toks),
                                          "link_evidence_refs": [[]] * len(toks), "passport_claim": None})
    t1, t2, t3 = "1" * 32, "2" * 32, "3" * 32
    svc.receive("A", mk([t1, t2], "freeze"))
    svc.receive("B", mk([t2, t3], None))
    out = svc.joined()
    assert list(out.token) == [t2] and out.band_A.iloc[0] == "freeze"
    with pytest.raises(ValueError):
        svc.receive("A", mk([t1], "freeze").assign(account_id="AC1"))
    with pytest.raises(ValueError):                         # a raw id in the token column
        svc.receive("A", mk(["AC000123"], "freeze"))
    with pytest.raises(ValueError):                         # a score instead of a band
        svc.receive("A", mk([t1], "0.93"))
    with pytest.raises(ValueError):                         # untokenised evidence ref
        svc.receive("A", mk([t1], "freeze").assign(link_evidence_refs=[["ATM0075"]]))


def test_shared_payload_refuses_raw_counterparty_ids():
    scores = pd.DataFrame({"account_id": ["AC000001"], "p_mule": [0.9], "band": ["escalate"]})
    with pytest.raises(ValueError):
        J.shared_payload("A", scores, None, None, ["AC000002"], 0.5, TEST_JOIN_KEY)


def test_cohort_and_sync_links_do_not_cross_banks():
    tables, scores, links = _tiny([               # 0.35 + 0.15 + 0.25 would be 0.63 if all counted
        {"a": "A1", "b": "B1", "type": "common_exit", "weight": 0.35, "evidence": ["ATM1", "T1", "T2"]},
        {"a": "A1", "b": "B1", "type": "opening_cohort", "weight": 0.15, "evidence": ["agent=X"]},
        {"a": "A1", "b": "B1", "type": "sync_timing", "weight": 0.25, "evidence": []}])
    js = J.joined_scores(tables, None, scores, links, 0.3, TEST_JOIN_KEY)
    assert _row(js, "A1").score_joined == pytest.approx(0.40)


def test_passport_end_to_end_can_drop_a_pair_below_strong():
    rows = [{"a": "A1", "b": "B1", "type": "common_exit", "weight": 0.35, "evidence": ["M9", "T1", "T2"]},
            {"a": "A1", "b": "B1", "type": "common_source", "weight": 0.35, "evidence": ["V1", "T3", "T4"]}]
    tables, scores, links = _tiny(rows)
    ctx = J.build_context(tables, scores, links, TEST_JOIN_KEY)
    off = J.score_with_context(ctx, 0.3, None)
    pp = pd.DataFrame([{"merchant_id": "M9", "bank": "A", "token": "9" * 32, "claim": "steady_retail_merchant",
                        "issued": pd.Timestamp("2026-05-01")}])
    on = J.score_with_context(ctx, 0.3, pp)                 # 0.14 + 0.35 = 0.44 < 0.55
    assert _row(off, "A1").score_joined > 0.40
    assert _row(on, "A1").score_joined == pytest.approx(0.40)
    gone = pp.assign(withdrawn_at=pd.Timestamp("2026-06-01"))
    assert _row(J.score_with_context(ctx, 0.3, gone), "A1").score_joined > 0.40


def test_eligible_merchants_rules():
    accounts = pd.DataFrame({"account_id": ["M1", "M2", "M3", "M4"], "bank": ["A", "A", "B", "B"],
                             "type": "merchant", "kyc_verified": [True, True, False, True]})
    rows = []
    for m, months in (("M1", (2, 3, 4)), ("M2", (4,)), ("M3", (2, 3, 4)), ("M4", (2, 3, 4))):
        for mo in months:
            for i in range(8):                               # the same 8 customers each month: repeat share 1
                rows.append({"ts": pd.Timestamp(f"2026-0{mo}-1{i % 9}"), "src_account": f"C{m}{i}",
                             "dst_account": m, "exit_type": "merchant_qr", "amount": 100.0})
    rows.append({"ts": pd.Timestamp("2026-04-20"), "src_account": "X", "dst_account": "M4",
                 "exit_type": "merchant_qr", "amount": 5000.0})
    tx = pd.DataFrame(rows)
    scores = pd.DataFrame({"account_id": ["X"], "scoring_date": [pd.Timestamp("2026-04-01")], "band": ["escalate"]})
    e = P.eligible_merchants(accounts, tx, scores, pd.Timestamp("2026-05-01")).set_index("account_id")
    assert e.eligible.to_dict() == {"M1": True, "M2": False, "M3": False, "M4": False}
    assert "not steady" in e.reasons["M2"] and "KYC" in e.reasons["M3"] and "flagged" in e.reasons["M4"]


def test_passport_withdrawn_on_material_flagged_inflow_only():
    passports = pd.DataFrame([{"merchant_id": m, "bank": "A", "token": m * 4, "claim": "steady_retail_merchant",
                               "issued": pd.Timestamp("2026-05-01")} for m in ("M1", "M2")])
    rows = []
    for i in range(40):                                      # 40 honest repeat payers for each merchant
        for m in ("M1", "M2"):
            rows += [{"ts": pd.Timestamp("2026-05-03") + pd.Timedelta(days=d), "src_account": f"H{i}",
                      "dst_account": m, "dst_bank": "A", "exit_type": "merchant_qr", "amount": 100.0} for d in (0, 9)]
    rows.append({"ts": pd.Timestamp("2026-05-20"), "src_account": "X", "dst_account": "M1", "dst_bank": "A",
                 "exit_type": "merchant_qr", "amount": 100.0})          # 1 flagged payment: 1.2% of M1
    rows.append({"ts": pd.Timestamp("2026-05-20"), "src_account": "X", "dst_account": "M2", "dst_bank": "A",
                 "exit_type": "merchant_qr", "amount": 2000.0})         # 20% of M2
    tx = pd.DataFrame(rows)
    scores = pd.DataFrame({"account_id": ["X"], "scoring_date": [pd.Timestamp("2026-05-10")], "band": ["freeze"]})
    w = P.withdrawals(passports, tx, scores, pd.Timestamp("2026-07-01"))
    assert list(w.merchant_id) == ["M2"]
    assert w.withdrawn_at.iloc[0] == pd.Timestamp("2026-05-20")


@pytest.mark.p4
def test_headline_says_when_the_join_matches_each_bank_alone():
    curve = pd.DataFrame({"threshold": [0.9, 0.5], "pct_customers_disclosed": [4.7, 7.6],
                          "ring_detection_rate": [0.9563, 0.9563], "false_positives_added": [0, 0]})
    assert D.headline(curve, alone=0.9563).endswith("the same as each bank alone")
    assert "+2.0 points over each bank alone (93.6%)" in D.headline(curve, alone=0.9363)
    assert "each bank alone" not in D.headline(curve)
