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
