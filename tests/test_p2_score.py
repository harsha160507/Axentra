"""P2 features, score, reason codes (B2, B4)."""
import pandas as pd
import pytest

from core import features as F
from core import reasons as R
from core import score as S

pytestmark = pytest.mark.p2


def test_no_ground_truth_in_features(small_features):
    assert not set(F.FORBIDDEN_COLUMNS) & set(small_features.columns)


def test_all_feature_columns_present(small_features):
    missing = set(F.feature_columns()) - set(small_features.columns)
    assert not missing, missing
    assert {"account_id", "scoring_date"} <= set(small_features.columns)


def test_feature_ranges(small_features):
    for w in F.WINDOWS:
        pt = small_features[f"pass_through_{w}"].dropna()
        assert pt.between(0, F.PASS_THROUGH_CAP).all()
    pct = [c for c in small_features.columns if c.endswith("_pct") or "_pct_" in c]
    assert pct, "no percentile features"
    for c in pct:
        assert small_features[c].dropna().between(0, 1).all(), c


def test_age_buckets():
    assert [F.age_bucket(d) for d in (0, 89, 90, 364, 365, 1094, 1095, 5000)] == \
        ["<90d", "<90d", "90d-1y", "90d-1y", "1-3y", "1-3y", "3y+", "3y+"]


def test_trained_on_months_1_to_4_only(small_scored):
    from eval.split import month_start
    assert small_scored.train_max_date is not None
    assert pd.Timestamp(small_scored.train_max_date) < pd.Timestamp(month_start(5))


def test_scores_and_bands(small_scored):
    s = small_scored.scores
    assert {"account_id", "scoring_date", "p_mule", "band"} <= set(s.columns)
    assert s.p_mule.between(0, 1).all()
    assert (s.band == s.p_mule.map(S.band_of)).all()


def test_model_separates_mules_on_train_months(small_world, small_account_scores):
    from sklearn.metrics import roc_auc_score
    m = small_account_scores.merge(small_world["accounts"][["account_id", "is_mule"]], on="account_id")
    assert roc_auc_score(m.is_mule, m.p_mule) > 0.75


def test_every_flag_has_3_to_6_reasons_citing_own_txns(small_world, small_account_scores, small_reasons):
    reasons, _ = small_reasons
    flagged = set(small_account_scores.loc[small_account_scores.band.isin(S.ACTION_BANDS), "account_id"])
    assert flagged, "nothing flagged at freeze or above in the small world"
    tx = small_world["transactions"].set_index("txn_id")
    for acc, grp in reasons[reasons.account_id.isin(flagged)].groupby("account_id"):
        assert R.MIN_CODES <= len(grp) <= R.MAX_CODES, acc
        assert set(grp.code) <= set(R.REASON_CODES)
        assert list(grp.strength) == sorted(grp.strength, reverse=True)
        for ids in grp.txn_ids:
            assert len(ids) > 0
            rows = tx.loc[list(ids)]
            assert ((rows.src_account == acc) | (rows.dst_account == acc)).all()
    assert flagged <= set(reasons.account_id)


def test_counter_evidence_always_listed(small_account_scores, small_reasons):
    _, ce = small_reasons
    flagged = set(small_account_scores.loc[small_account_scores.band.isin(S.ACTION_BANDS), "account_id"])
    for acc in flagged:
        assert set(ce.loc[ce.account_id == acc, "check"]) == set(R.COUNTER_EVIDENCE_CHECKS), acc


@pytest.mark.full
def test_full_outputs_exist():
    from conftest import DATA, RESULTS, require
    require(DATA / "features.parquet")
    s = pd.read_parquet(require(DATA / "scores.parquet"))
    assert {"account_id", "p_mule", "band"} <= set(s.columns)
    require(RESULTS / "p2_score_summary.md")


@pytest.mark.full
def test_full_every_flag_has_reasons_and_counter_evidence():
    from conftest import DATA, require
    acc = pd.read_parquet(require(DATA / "account_scores.parquet"))
    reasons = pd.read_parquet(require(DATA / "reasons.parquet"))
    ce = pd.read_parquet(require(DATA / "counter_evidence.parquet"))
    flagged = acc.loc[acc.band.isin(S.ACTION_BANDS), "account_id"]
    n = reasons.groupby("account_id").size().reindex(flagged, fill_value=0)
    assert n.between(R.MIN_CODES, R.MAX_CODES).all(), n[~n.between(R.MIN_CODES, R.MAX_CODES)].head()
    assert reasons.txn_ids.map(len).gt(0).all()
    checks = ce[ce.account_id.isin(flagged)].groupby("account_id").check.nunique().reindex(flagged, fill_value=0)
    assert (checks == len(R.COUNTER_EVIDENCE_CHECKS)).all()


def test_no_lookahead_in_features(small_world):
    """Features on a date must not change when every later transaction is removed."""
    from eval.split import month_start
    d = pd.Timestamp(month_start(3)) + pd.Timedelta(days=9)
    full = F.build_features(small_world, [d])
    cut = dict(small_world)
    cut["transactions"] = small_world["transactions"][small_world["transactions"].ts < d]
    early = F.build_features(cut, [d])
    cols = F.feature_columns()
    a = full.set_index("account_id")[cols].sort_index()
    b = early.set_index("account_id")[cols].sort_index()
    pd.testing.assert_frame_equal(a, b)


# --- regression tests (P2 tester round) -----------------------------------------------------


def test_identity_codes_fire_and_cite_own_txns(small_reasons):
    """Fault 1: the model's identity features (age, cohort, shared ids) have codes that fire."""
    reasons, _ = small_reasons
    assert {"YOUNG_IN_COHORT", "YOUNG_SHARED_ID"} <= set(R.REASON_CODES)
    fired = reasons[reasons.fired & reasons.code.isin(["YOUNG_IN_COHORT", "YOUNG_SHARED_ID"])]
    assert len(fired), "no identity code fired in the small world"
    assert fired.text.str.contains(r"opened \d+ days ago \(p\d+ of same bank and type").all()
    assert fired.txn_ids.map(len).gt(0).all()


def test_repeat_counterparties_fires_only_at_p90(small_reasons):
    """Fault 2: repeat-counterparty counter-evidence needs >= p90 of peers, not p50."""
    _, ce = small_reasons
    rep = ce[ce.check == "repeat_counterparties"]
    pct = rep.detail.str.extract(r"p(\d+) of peers")[0].astype(float)
    assert (pct[rep.fired] >= 90).all() and (pct[~rep.fired] <= 90).all()
    assert rep.detail.str.contains("fires at >= p90").all()
    assert rep.fired.mean() < 0.5


def test_held_out_rings_never_train():
    """Fault 3: held-out rings / trading_wash mules get no label, with or without `rings`."""
    import numpy as np
    accounts = pd.DataFrame({"account_id": ["A", "B", "C"], "is_mule": [True, True, False],
                             "ring_id": ["R1", "R2", None], "archetype": ["trading_wash", "fan_out", "regular"]})
    feats = pd.DataFrame({"account_id": ["A", "B", "C"], "scoring_date": pd.Timestamp("2026-03-01"),
                          "in_30d": 1.0, "out_30d": 1.0})
    y = S._train_labels(feats, accounts, None)
    assert np.isnan(y[0]) and y[1] == 1 and y[2] == 0
    rings = pd.DataFrame({"ring_id": ["R1", "R2"], "held_out": [False, True],
                          "first_inflow_ts": pd.Timestamp("2026-01-01")})
    y = S._train_labels(feats, accounts, rings)
    assert np.isnan(y[0]) and np.isnan(y[1]) and y[2] == 0


def test_lightgbm_is_deterministic():
    """Fault 4: same data, same model on any machine / thread count."""
    assert S.LGBM_PARAMS["deterministic"] is True and S.LGBM_PARAMS["force_row_wise"] is True


def test_fast_forward_reads_strongest_window(small_features, small_scored, small_world):
    """Fault 5: FAST_FORWARD fires when any delay window (not only 30d) is <= p5 of peers."""
    rows, _ = R._context(small_features, small_scored.scores, small_world)
    r = rows.head(2).copy()
    r["median_delay_s_1d"], r["median_delay_s_1d_peer"] = 600.0, 0.01
    r["median_delay_s_30d"], r["median_delay_s_30d_peer"] = 90000.0, 0.9
    r["median_delay_s_7d"], r["median_delay_s_7d_peer"] = float("nan"), float("nan")
    fired, strength, text = R._rules(r)["FAST_FORWARD"]
    assert fired.all() and (strength > 0.98).all()
    assert all("(1d window)" in t for t in text)


def test_shared_fingerprint_text_names_the_ids(small_world, small_reasons):
    """Fault 6: SHARED_FINGERPRINT (and YOUNG_SHARED_ID) name the shared device / IP ids."""
    reasons, _ = small_reasons
    acc = small_world["accounts"].set_index("account_id")
    sh = reasons[reasons.code.isin(["SHARED_FINGERPRINT", "YOUNG_SHARED_ID"]) & reasons.fired]
    assert len(sh)
    assert not sh.text.str.contains("{ids}", regex=False).any()
    for r in sh.itertuples():
        own = set(acc.device_ids[r.account_id]) | set(acc.ip_prefixes[r.account_id])
        assert any(k in r.text for k in own), r.text
