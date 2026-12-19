"""P5 API + case workflow (B9, B10). The API tests run against a mock store (api.store.Store.mock())
so the UI can be built on the same JSON shapes before real results exist (P5a)."""
import pytest

from api.cases import CaseBook, CaseError

pytestmark = pytest.mark.p5


# ---- maker-checker and reversal path (pure logic) ----

def _held_case():
    cb = CaseBook()
    cid = cb.flag("t" * 32, "freeze", ["PASS_THROUGH", "FAST_FORWARD", "CASH_CRYPTO_EXIT"])
    cb.request_hold(cid, "analyst1")
    cb.approve(cid, "analyst2")
    return cb, cid


def test_same_user_cannot_approve():
    cb = CaseBook()
    cid = cb.flag("t" * 32, "freeze", ["PASS_THROUGH"])
    cb.request_hold(cid, "analyst1")
    with pytest.raises(CaseError):
        cb.approve(cid, "analyst1")
    assert cb.get(cid)["state"] == "hold_requested"


def test_full_reversal_path_sends_notice():
    cb, cid = _held_case()
    assert cb.get(cid)["state"] == "held"
    cb.challenge(cid, "customer: this is my restaurant")
    case = cb.reverse(cid, "analyst3", "restaurant lookalike")
    assert case["state"] == "reversed" and case["reversal_reason"]
    assert {"token": "t" * 32, "case_id": cid}.items() <= cb.notices()[-1].items()
    assert all(case.get(f"{s}_at") for s in ("flagged", "hold_requested", "held", "challenged", "reversed"))


def test_invalid_transitions_rejected():
    cb = CaseBook()
    cid = cb.flag("t" * 32, "freeze", [])
    with pytest.raises(CaseError):
        cb.approve(cid, "analyst2")          # no hold requested yet
    with pytest.raises(CaseError):
        cb.reverse(cid, "analyst2", "x")     # not challenged


def test_case_stores_no_raw_id():
    cb, cid = _held_case()
    assert "account_id" not in cb.get(cid)


def test_dashboard_numbers():
    cb, cid = _held_case()
    cb.challenge(cid, "n")
    cb.reverse(cid, "analyst3", "r")
    d = cb.dashboard()
    assert d["reversals_per_100_flags"] == pytest.approx(100.0)
    assert {"median_hold_to_reversal_h", "analyst_minutes_per_case"} <= set(d)


# ---- API over the mock store ----

@pytest.fixture(scope="module")
def client():
    from fastapi.testclient import TestClient
    from api.main import create_app
    from api.store import Store
    return TestClient(create_app(Store.mock()))


def test_queue_ranked_by_money_reachable(client):
    rows = client.get("/queue", params={"bank": "A"}).json()
    assert rows and {"token", "band", "score_alone", "score_joined", "ring_id", "money_reachable"} <= set(rows[0])
    vals = [r["money_reachable"] for r in rows]
    assert vals == sorted(vals, reverse=True)


def test_account_has_reasons_with_txns(client):
    tok = client.get("/queue", params={"bank": "A"}).json()[0]["token"]
    acc = client.get(f"/account/{tok}").json()
    assert 3 <= len(acc["reasons"]) <= 6 and all(r["txn_ids"] for r in acc["reasons"])
    assert acc["counter_evidence"]


def test_ring_view_toggles(client):
    rid = client.get("/queue", params={"bank": "A"}).json()[0]["ring_id"]
    on = client.get(f"/ring/{rid}", params={"view": "joined", "links": "on"}).json()
    off = client.get(f"/ring/{rid}", params={"view": "alone", "links": "off"}).json()
    assert any(e["kind"] == "link" and e["type"] and e["evidence"] for e in on["edges"])
    assert not any(e["kind"] == "link" for e in off["edges"])


def test_case_endpoints_enforce_maker_checker(client):
    tok = client.get("/queue", params={"bank": "A"}).json()[0]["token"]
    cid = client.post("/case", json={"token": tok, "user": "analyst1"}).json()["case_id"]
    assert client.post(f"/case/{cid}/approve", json={"user": "analyst1"}).status_code == 409
    assert client.post(f"/case/{cid}/approve", json={"user": "analyst2"}).status_code == 200


@pytest.mark.parametrize("table", ["metrics", "attacker", "crossbank", "disclosure"])
def test_results_tables(client, table):
    r = client.get(f"/results/{table}")
    assert r.status_code == 200 and r.json()
