"""P0 setup: environment, config numbers (B1.1), orchestration runs end to end."""
import importlib
import subprocess
import sys
from datetime import date

import pytest

from conftest import ROOT

pytestmark = pytest.mark.p0

MODULES = ["numpy", "pandas", "pyarrow", "faker", "yaml", "lightgbm", "sklearn", "statsmodels",
           "networkx", "igraph", "matplotlib", "fastapi", "uvicorn", "pydantic", "httpx"]


@pytest.mark.parametrize("mod", MODULES)
def test_required_package_imports(mod):
    importlib.import_module(mod)


def test_community_detection_available():
    try:
        importlib.import_module("leidenalg")
    except ImportError:
        import networkx.algorithms.community as c
        assert hasattr(c, "louvain_communities"), "neither leidenalg nor the Louvain fallback"


def test_full_config_matches_b1_1(full_cfg):
    assert full_cfg["banks"] == {"A": 24000, "B": 16000}
    assert sum(full_cfg["banks"].values()) == 40000
    r = full_cfg["rings"]
    assert (r["small"]["count"], r["medium"]["count"], r["large"]["count"]) == (130, 130, 4)
    assert r["small"]["size"] == [3, 5] and r["medium"]["size"] == [6, 20] and r["large"]["size"] == [50, 100]
    assert full_cfg["merchants"] == {"legit": 1200, "colluding": 40}
    assert full_cfg["exits"] == {"atm_locations": 300, "crypto_exchanges": 6, "wallets": 4}
    assert full_cfg["months"] == 6 and full_cfg["txns_per_account_month"] == 10
    assert isinstance(full_cfg["seed"], int)


def test_split_and_held_out_rules(full_cfg):
    assert full_cfg["split"]["train_months"] == [1, 2, 3, 4]
    assert full_cfg["split"]["test_months"] == [5, 6]
    assert full_cfg["held_out"] == {"archetypes": ["trading_wash"], "evasions": ["split_clean"], "from_month": 5}
    assert all(v == 4 for v in full_cfg["evasions"]["min_ring_size"].values())


def test_small_scale_is_smaller_and_same_shape(full_cfg, small_cfg):
    assert set(small_cfg) == set(full_cfg)
    assert sum(small_cfg["banks"].values()) < sum(full_cfg["banks"].values())


def test_month_arithmetic():
    from eval.split import month_of, month_start, START
    assert month_of(START) == 1
    assert month_start(1) == START
    assert month_of(month_start(5)) == 5
    assert month_of(date(START.year, START.month, 28)) == 1


def test_band_and_link_helpers_follow_spec():
    from core.links import combined_strength, is_strong
    from core.score import band_of
    assert [band_of(p) for p in (0.0, 0.299, 0.30, 0.599, 0.60, 0.849, 0.85, 1.0)] == \
        ["clear", "clear", "monitor", "monitor", "freeze", "freeze", "escalate", "escalate"]
    assert combined_strength([0.35, 0.35]) == pytest.approx(0.5775)
    assert is_strong([0.35, 0.35]) and not is_strong([0.35]) and not is_strong([0.15, 0.25])


def test_pipeline_runs_end_to_end_doing_nothing():
    p = subprocess.run([sys.executable, "tasks.py", "all"], cwd=ROOT, capture_output=True, text=True)
    assert p.returncode == 0, p.stderr


def test_api_health():
    from fastapi.testclient import TestClient
    from api.main import create_app
    r = TestClient(create_app()).get("/health")
    assert r.status_code == 200 and r.json()["ok"] is True
