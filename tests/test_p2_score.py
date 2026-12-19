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
