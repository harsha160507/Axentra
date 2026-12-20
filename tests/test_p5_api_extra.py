"""P5 extras beyond the up-front acceptance tests: 404s, token-only payloads, the reversal path over
HTTP, and the spine ring on the real store (full)."""
import json

import numpy as np
import pytest

from tests.conftest import DATA, require

pytestmark = pytest.mark.p5


@pytest.fixture()
def client():
    from fastapi.testclient import TestClient
    from api.main import create_app
    from api.store import Store
    return TestClient(create_app(Store.mock()))


def _top(client):
    return client.get("/queue", params={"bank": "A"}).json()[0]


def test_raw_account_id_refused(client):
    assert client.get("/account/AC900001").status_code == 404


def test_unknown_ring_case_table(client):
    assert client.get("/ring/NOPE").status_code == 404
    assert client.get("/case/C99999").status_code == 404
    assert client.get("/results/nope").status_code == 404
    assert client.get("/ring/MR01", params={"view": "sideways"}).status_code == 400
    assert client.get("/queue", params={"bank": "C"}).status_code == 400


def test_missing_results_files_are_404(tmp_path):
    from fastapi.testclient import TestClient
    from api.main import create_app
    from api.store import Store
    c = TestClient(create_app(Store(tmp_path, tmp_path)))
    for t in ("metrics", "attacker", "crossbank", "disclosure"):
        assert c.get(f"/results/{t}").status_code == 404
    assert c.get("/attacker/animation").status_code == 404
    (tmp_path / "attacker_table.csv").write_text("scenario,rate\nplain,0.8\n")
    (tmp_path / "attacker_frames.json").write_text(json.dumps({"speed": []}))
    assert c.get("/results/attacker").json() == [{"scenario": "plain", "rate": 0.8}]
    assert c.get("/attacker/animation").json() == {"speed": []}


def test_reversal_over_http_sends_notice(client):
    tok = _top(client)["token"]
    case = client.post("/case", json={"token": tok, "user": "a1"}).json()
    cid = case["case_id"]
    assert case["state"] == "hold_requested" and case["reason_codes"] and "account_id" not in case
    assert client.post(f"/case/{cid}/reverse", json={"user": "a3", "reason": "x"}).status_code == 409
    client.post(f"/case/{cid}/approve", json={"user": "a2"})
    client.post(f"/case/{cid}/challenge", json={"note": "my restaurant"})
    r = client.post(f"/case/{cid}/reverse", json={"user": "a3", "reason": "lookalike"}).json()
    assert r["state"] == "reversed" and r["notice"]["token"] == tok and r["notice"]["case_id"] == cid
    assert client.get("/notices").json()[-1]["case_id"] == cid
    assert client.get("/dashboard").json()["reversals_per_100_flags"] == pytest.approx(100.0)
    assert client.post(f"/case/{cid}/approve", json={"user": "a4"}).status_code == 409


def test_uphold_path(client):
    tok = _top(client)["token"]
    cid = client.post("/case", json={"token": tok, "user": "a1"}).json()["case_id"]
    client.post(f"/case/{cid}/approve", json={"user": "a2"})
    client.post(f"/case/{cid}/challenge", json={"note": "n"})
    assert client.post(f"/case/{cid}/uphold", json={"user": "a3"}).json()["state"] == "upheld"


def test_ring_links_off_shows_pairs_apart(client):
    off = client.get("/ring/MR01", params={"links": "off"}).json()
    assert len({n["ring_links_off"] for n in off["nodes"]}) == 2
    assert off["stats"]["rings_links_off"] == ["MR01", "MR02"]
    alone = client.get("/ring/MR01", params={"view": "alone", "bank": "B"}).json()
    assert {n["bank"] for n in alone["nodes"]} == {"B"}


def test_no_account_id_anywhere_in_payloads():
    from fastapi.testclient import TestClient
    from api.main import create_app
    from api.mock_data import mock_frames, mock_tables, mock_animation
    from api.store import Store
    frames = mock_frames()
    frames["link_edges"].at[0, "evidence"] = np.array(["AC900005", "T1", "T2"], dtype=object)
    c = TestClient(create_app(Store("results", "data", frames=frames, tables=mock_tables(),
                                    animation=mock_animation())))
    tok = _top(c)["token"]
    bodies = [c.get("/queue", params={"bank": b}).text for b in "AB"]
    bodies += [c.get(f"/account/{tok}").text, c.get("/ring/MR01").text, c.get("/ring/MR01?links=off").text]
    assert not any("AC9000" in b for b in bodies)


@pytest.mark.full
def test_spine_ring_rejoins_on_real_store():
    from fastapi.testclient import TestClient
    from api.main import create_app
    require(DATA / "rings_found.parquet")
    c = TestClient(create_app())
    on = c.get("/ring/FR0077", params={"links": "on"}).json()
    off = c.get("/ring/FR0077", params={"links": "off"}).json()
    assert len(on["nodes"]) == 13 and any(e["kind"] == "link" for e in on["edges"])
    assert len(off["stats"]["rings_links_off"]) >= 2 and not any(e["kind"] == "link" for e in off["edges"])


# ---- builder 2: regressions for the tester's faults ----

def test_ring_bad_bank_400_and_empty_bank_view_is_empty_graph(client):
    assert client.get("/ring/MR01", params={"view": "alone", "bank": "C"}).status_code == 400
    from api.mock_data import mock_frames
    from api.store import Store
    frames = mock_frames()
    frames["rings_found"] = frames["rings_found"].iloc[:2]        # ring MR01 = bank A pair only
    st = Store("results", "data", frames=frames)
    r = st.ring("MR01", "alone", "on", "B")
    assert r["nodes"] == [] and r["edges"] == []
    real = Store(DATA.parent / "results", DATA)                    # real parquet path: no filter on []
    if (DATA / "rings_found.parquet").exists():
        assert real.ring("FR0077", "alone", "on", "A")["edges"] == []


def test_case_free_text_scrubbed(client):
    tok = _top(client)["token"]
    cid = client.post("/case", json={"token": tok, "user": "a1"}).json()["case_id"]
    client.post(f"/case/{cid}/approve", json={"user": "a2"})
    client.post(f"/case/{cid}/challenge", json={"note": "I paid AC900001 and AC123456"})
    r = client.post(f"/case/{cid}/reverse", json={"user": "a3", "reason": "same as AC900002"})
    bodies = r.text + client.get(f"/case/{cid}").text + client.get("/notices").text
    assert "AC900001" not in bodies and "AC123456" not in bodies and "AC900002" not in bodies
    assert "[account]" in client.get(f"/case/{cid}").json()["challenge_note"]
    from api.cases import CaseBook
    cb = CaseBook()
    c2 = cb.flag("t" * 32, "freeze", [])
    cb.request_hold(c2, "x"); cb.approve(c2, "y")
    assert "AC" not in cb.challenge(c2, "AC000042 is my cousin")["challenge_note"]


def test_maker_checker_normalises_and_refuses_blank_users(client):
    from api.cases import CaseBook, CaseError
    cb = CaseBook()
    cid = cb.flag("t" * 32, "freeze", [])
    with pytest.raises(CaseError):
        cb.request_hold(cid, "   ")
    cb.request_hold(cid, "alice")
    for u in ("alice ", " ALICE", "", "  "):
        with pytest.raises(CaseError):
            cb.approve(cid, u)
    tok = _top(client)["token"]
    assert client.post("/case", json={"token": tok, "user": " "}).status_code == 409
    cid2 = client.post("/case", json={"token": tok, "user": "bob"}).json()["case_id"]
    assert client.post(f"/case/{cid2}/approve", json={"user": "Bob "}).status_code == 409


def test_reversal_notice_banks_filing_and_rescore(client):
    q = _top(client)
    cid = client.post("/case", json={"token": q["token"], "user": "a1"}).json()["case_id"]
    client.post(f"/case/{cid}/approve", json={"user": "a2"})
    client.post(f"/case/{cid}/challenge", json={"note": "n"})
    r = client.post(f"/case/{cid}/reverse", json={"user": "a3", "reason": "lookalike"}).json()
    assert r["notice"]["from_bank"] == "A" and r["notice"]["to_bank"] == "B"
    assert client.get("/notices/filed").json()["A"][-1]["case_id"] == cid
    assert client.get("/dashboard").json()["reversals_filed_by_bank"]["A"] >= 1
    rs = r["ring_rescored"]
    assert rs["ring_id"] == q["ring_id"] and rs["size_without"] == 3
    assert rs["mean_p_without"] == pytest.approx((0.87 + 0.95 + 0.86) / 3, abs=1e-6)
    assert client.get(f"/account/{q['token']}").json()["reversed"] is True


def test_lookalike_left_out_with_passport_and_counter_evidence(client):
    r = client.get("/lookalike")
    assert r.status_code == 200 and "AC9000" not in r.text
    j = r.json()
    assert j["band"] in ("clear", "monitor") and j["type"] == "merchant"
    assert j["passport"]["active"] is True and j["passport"]["withdrawn_at"] is None
    fired = {c["check"] for c in j["counter_evidence"] if c["fired"]}
    assert {"repeat_counterparties", "steady_history", "passport"} <= fired


def test_scrub_catches_glued_and_lowercase_ids_but_not_hex_tokens():
    from api.cases import default_scrub
    out = default_scrub("id_AC123456 / 2AC123456 / ac123456 / AC000001.")
    assert "123456" not in out and "000001" not in out
    tok = "3fac1234567b9e" + "0" * 18
    assert default_scrub(f"token {tok}") == f"token {tok}"


def test_web_desk_is_served_and_root_redirects():
    from fastapi.testclient import TestClient
    from api.main import create_app
    from api.store import Store
    c = TestClient(create_app(Store.mock()))
    page = c.get("/app/")
    assert page.status_code == 200 and "Axentra" in page.text
    assert c.get("/app/app.js").status_code == 200
    r = c.get("/", follow_redirects=False)
    assert r.status_code in (302, 307) and r.headers["location"] == "/app/"
