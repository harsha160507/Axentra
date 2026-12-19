"""Shared fixtures. The `small_*` chain builds the pipeline once per session on the small world
(gen/config.yaml scales.small). The `full_*` fixtures read the real generated data in data/ and
fail, not skip, when it is missing: a gate must never pass on absent data.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
DATA = ROOT / "data"
RESULTS = ROOT / "results"

TEST_JOIN_KEY = bytes.fromhex("11" * 32)


@pytest.fixture(scope="session")
def small_cfg():
    from gen.generator import load_config
    return load_config("small")


@pytest.fixture(scope="session")
def full_cfg():
    from gen.generator import load_config
    return load_config("full")


@pytest.fixture(scope="session")
def small_world(small_cfg):
    from gen.generator import generate
    return generate(small_cfg)


@pytest.fixture(scope="session")
def small_features(small_world):
    from core.features import build_features
    from eval.split import TEST_MONTHS, month_start
    import pandas as pd
    # weekly scoring dates across all six months keeps the small pipeline fast
    dates = pd.date_range(month_start(1), month_start(TEST_MONTHS[-1] + 1), freq="7D", inclusive="left")
    return build_features(small_world, dates)


@pytest.fixture(scope="session")
def small_scored(small_world, small_features):
    from core.score import fit_and_score
    return fit_and_score(small_features, small_world["accounts"])


@pytest.fixture(scope="session")
def small_account_scores(small_scored):
    from core.score import account_scores
    return account_scores(small_scored.scores)


@pytest.fixture(scope="session")
def small_reasons(small_world, small_features, small_scored):
    from core.reasons import counter_evidence_for_all, reasons_for_all
    return (reasons_for_all(small_features, small_scored.scores, small_world),
            counter_evidence_for_all(small_features, small_scored.scores, small_world))


@pytest.fixture(scope="session")
def small_money(small_world):
    from core.links import money_edges
    return money_edges(small_world["transactions"])


@pytest.fixture(scope="session")
def small_links(small_world, small_account_scores, small_money):
    from core.links import link_edges
    from core.score import MONITOR_LOW
    cands = set(small_account_scores.loc[small_account_scores.p_mule >= MONITOR_LOW, "account_id"])
    return link_edges(small_world["accounts"], small_world["transactions"], cands, small_money)


@pytest.fixture(scope="session")
def full_world():
    from gen.generator import read_tables
    missing = [t for t in ("accounts", "transactions", "rings", "victims")
               if not (DATA / f"{t}.parquet").exists()]
    if missing:
        pytest.fail(f"full data missing ({', '.join(missing)}): run `python tasks.py data`")
    return read_tables(DATA)


def require(path: Path) -> Path:
    if not path.exists():
        pytest.fail(f"missing {path.relative_to(ROOT)}: run its pipeline step first")
    return path
