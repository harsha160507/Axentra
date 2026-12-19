"""P6 evaluation (B8). Spine: attacker table."""
import pandas as pd
import pytest

from eval import attacker_table as AT
from eval import crossbank_table as CT
from eval import metrics as M

pytestmark = pytest.mark.p6


@pytest.mark.parametrize("k,n,lo,hi", [(91, 130, 0.616, 0.772), (70, 100, 0.604, 0.781)])
def test_wilson_matches_planning_numbers(k, n, lo, hi):
    a, b = M.wilson(k, n)
    assert a == pytest.approx(lo, abs=0.002) and b == pytest.approx(hi, abs=0.002)


def test_wilson_matches_statsmodels():
    from statsmodels.stats.proportion import proportion_confint
    for k, n in [(0, 40), (3, 4), (250, 264), (1100, 1560)]:
        assert M.wilson(k, n) == pytest.approx(proportion_confint(k, n, method="wilson"), abs=1e-9)


def test_under_30_is_a_count():
    assert M.rate_or_count(3, 4)["kind"] == "count"
    r = M.rate_or_count(21, 30)
    assert r["kind"] == "rate" and r["rate"] == pytest.approx(0.7)


def test_alert_budget_takes_top_k_per_day():
    df = pd.DataFrame({"account_id": list("abcdef") * 2,
                       "scoring_date": ["d1"] * 6 + ["d2"] * 6,
                       "score": [.9, .8, .7, .1, .2, .3, .1, .2, .3, .9, .8, .7]})
    out = M.alerts_at_budget(df, 2)
    assert set(map(tuple, out[["scoring_date", "account_id"]].values)) == {("d1", "a"), ("d1", "b"), ("d2", "d"), ("d2", "e")}


@pytest.mark.full
def test_full_metric_table():
    from conftest import RESULTS, require
    m = pd.read_csv(require(RESULTS / "metrics.csv"))
    assert set(M.METRICS) <= set(m.metric)


@pytest.mark.full
def test_full_attacker_table():
    from gen.attacker import COUNT_ONLY_SCENARIOS, SCENARIOS
    from conftest import RESULTS, require
    t = pd.read_csv(require(RESULTS / AT.CSV))
    assert list(t.columns) == list(AT.COLUMNS)
    assert list(t.scenario) == list(SCENARIOS)
    for sc in COUNT_ONLY_SCENARIOS:
        assert t.loc[t.scenario == sc, "kind"].iloc[0] == "count"
    rates = t[t.kind == "rate"]
    assert (rates.n_rings >= M.MIN_UNITS_FOR_RATE).all()
    require(RESULTS / AT.FRAMES_JSON)


@pytest.mark.full
def test_full_crossbank_table():
    from conftest import RESULTS, require
    t = pd.read_csv(require(RESULTS / CT.CSV))
    assert list(t.row) == list(CT.ROWS) and list(t.columns) == list(CT.COLUMNS)
