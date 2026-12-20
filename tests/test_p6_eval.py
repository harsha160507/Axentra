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


# ---- P6 build: unit checks on hand-made data and the small world ----------------------------

def _world():
    acc = pd.DataFrame({"account_id": ["m1", "m2", "m3", "h1", "h2", "h3"],
                        "bank": ["A", "B", "A", "A", "B", "B"],
                        "is_mule": [True, True, True, False, False, False],
                        "ring_id": ["R1", "R1", "R2", None, None, None]})
    rings = pd.DataFrame({"ring_id": ["R1", "R2"], "last_active_ts": pd.to_datetime(["2026-06-01", "2026-06-01"]),
                          "first_inflow_ts": pd.to_datetime(["2026-05-02", "2026-03-01"])})
    return acc, rings


def test_crossbank_rows_and_bank_alone_denominators():
    acc, rings = _world()
    js = pd.DataFrame({"account_id": acc.account_id, "bank": acc.bank,
                       "band_alone": ["clear", "freeze", "clear", "clear", "clear", "clear"],
                       "band_joined": ["freeze", "freeze", "clear", "clear", "freeze", "clear"],
                       "disclosed": [True, True, False, False, True, False]})
    t = CT.table_from_joined(js, js, acc, rings)
    assert list(t.row) == list(CT.ROWS) and list(t.columns) == list(CT.COLUMNS)
    c = t.attrs["counts"]
    assert c["bank_a_alone"] == (0, 2)        # R1 and R2 both have an A member; neither A member actioned alone
    assert c["bank_b_alone"] == (1, 1)        # only R1 has a B member, m2 at freeze
    assert c["joined_passports_off"] == (1, 2)
    assert t.set_index("row").loc["joined_passports_on", "false_positives_added"] == 1   # h2 lifted
    assert t.set_index("row").loc["joined_passports_on", "pct_customers_disclosed"] == pytest.approx(50.0)
    assert t.set_index("row").loc["bank_a_alone", "false_positives_added"] == 0


def test_new_alerts_never_repeat_an_account():
    df = pd.DataFrame({"account_id": list("abc") * 2, "scoring_date": ["d1"] * 3 + ["d2"] * 3,
                       "score": [.9, .8, .1, .9, .8, .7]})
    out = M.new_alerts_at_budget(df, 2)
    assert list(out.account_id) == ["a", "b", "c"] and out.account_id.is_unique


def test_attacker_outcomes_and_time_to_catch():
    acc, rings = _world()
    world = {"accounts": acc, "rings": rings}
    sc = pd.DataFrame({"account_id": ["m1", "m1", "m3", "h1"],
                       "scoring_date": pd.to_datetime(["2026-05-05", "2026-05-09", "2026-05-09", "2026-05-05"]),
                       "p_mule": [.7, .9, .2, .95], "band": ["freeze", "escalate", "clear", "escalate"]})
    o = AT.ring_outcomes(world, sc, ["R1", "R2"]).set_index("ring_id")
    assert bool(o.loc["R1", "detected"]) and not bool(o.loc["R2", "detected"])
    assert o.loc["R1", "first_catch"] == pd.Timestamp("2026-05-05")
    assert AT.time_to_catch_hours(o.reset_index()) == pytest.approx(72.0)    # 2 May -> 5 May
    assert AT.precision(world, sc) == pytest.approx(0.5)                      # m1 and h1 actioned


def test_hub_row_counts_lookalike_merchants_at_freeze():
    acc = pd.DataFrame({"account_id": [f"x{i}" for i in range(40)], "archetype": ["merchant_clique"] * 40})
    bands = pd.Series(["freeze"] * 2 + ["clear"] * 38, index=acc.account_id)
    r = AT.hub_row("merchant_hub_passports_on", {"accounts": acc}, bands)
    assert r["kind"] == "rate" and r["detected"] == 2 and r["n_rings"] == 40


def test_metric_table_on_small_world(small_world, small_scored):
    from eval.baseline import baseline_scores
    base = baseline_scores(small_world)
    assert {"account_id", "scoring_date", "p_baseline"} <= set(base.columns)
    assert base.scoring_date.min() == pd.Timestamp("2026-05-01")
    m = M.metric_table(small_world, small_scored.scores, small_world["rings"], base)
    assert list(m.metric) == list(M.METRICS)
    v = m.set_index("metric").value
    for k in ("precision_freeze", "ring_detection_rate", "account_recall", "false_positive_rate"):
        assert 0.0 <= v[k] <= 1.0
    assert -1.0 <= v["baseline_gap"] <= 1.0


def test_catch_before_first_inflow_is_counted_apart_not_zero_hours():
    o = pd.DataFrame({"ring_id": ["R1", "R2", "R3"], "detected": [True, True, False],
                      "first_catch": pd.to_datetime(["2026-05-05", "2026-05-03", None]),
                      "first_inflow_ts": pd.to_datetime(["2026-05-02 00:00", "2026-05-04 10:00", "2026-05-02 00:00"])})
    med, n_timed, before = AT.catch_timing(o)
    assert (med, n_timed, before) == (72.0, 1, 1)
    assert list(AT.COLUMNS)[-3:] == ["n_timed", "caught_before_inflow", "unit"]


def test_money_not_recovered_counts_ring_flow_only_and_cases_skip_idle_rings(small_world, small_scored):
    from eval.baseline import baseline_scores
    base = baseline_scores(small_world)
    m = M.metric_table(small_world, small_scored.scores, small_world["rings"], base)
    no_flow = {**small_world, "rings": small_world["rings"].drop(columns="txn_ids")}
    m_all = M.metric_table(no_flow, small_scored.scores, no_flow["rings"], base)
    v, v_all = m.set_index("metric").value, m_all.set_index("metric").value
    assert v["money_not_recovered_per_1k"] < v_all["money_not_recovered_per_1k"]   # everyday spend left out
    acc = small_world["accounts"]
    idle = pd.DataFrame({"ring_id": ["IDLE"] * 2, "account_id": acc.loc[~acc.is_mule, "account_id"].head(2)})
    with_idle = M.metric_table(small_world, small_scored.scores, small_world["rings"], base, rings_found=idle)
    assert with_idle.attrs["detail"]["cases_after"] <= with_idle.attrs["detail"]["alerts_before"]


def test_hold_rule_needs_consecutive_days_and_a_ring():
    d = pd.to_datetime(["2026-05-01", "2026-05-02", "2026-05-03", "2026-05-04"])
    s = pd.DataFrame({"account_id": ["A"] * 4 + ["B"] * 4 + ["C"] * 4, "scoring_date": list(d) * 3,
                      "band": ["freeze", "clear", "escalate", "monitor",            # A: never 3 days in a row
                               "freeze", "escalate", "freeze", "freeze",            # B: held, in a ring
                               "freeze", "freeze", "escalate", "clear"]})           # C: held, no ring
    h = M.held_bands(s, pd.Series({"B": 0.7, "C": 0.5}), days=3, gate=0.60)
    top = h.groupby("account_id").band.agg(lambda x: max(x, key=M._RANK.get))
    assert top.to_dict() == {"A": "clear", "B": "freeze", "C": "monitor"}
    assert M.held_bands(s, None, days=1).band.tolist() == s.band.tolist()   # no rule = unchanged


def test_hold_counts_the_strongest_held_band_not_the_top_score_day(small_world, small_scored):
    from core.score import ACTION_BANDS
    s = small_scored.scores[small_scored.scores.scoring_date >= pd.Timestamp("2026-05-01")]
    h = M.held_bands(s, None)
    held_any = set(h.loc[h.band.isin(ACTION_BANDS), "account_id"])
    from eval.baseline import baseline_scores
    m = M.metric_table(small_world, small_scored.scores, small_world["rings"], baseline_scores(small_world))
    mule = small_world["accounts"].set_index("account_id").is_mule.astype(bool)
    exp = mule.reindex(sorted(held_any)).mean()
    assert abs(m.set_index("metric").value["precision_freeze"] - exp) < 1e-12
