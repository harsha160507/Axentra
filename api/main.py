"""FastAPI over precomputed results (B10). Phase 5.

Run: uvicorn api.main:app --reload
Results directory: AXENTRA_RESULTS (default results/); data directory: AXENTRA_DATA (default data/).
`create_app(store)` lets tests pass a mock store. Cases live in memory (one CaseBook per app).
"""
from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from api.cases import CaseBook, CaseError
from api.store import NotFound, Store

RESULT_TABLES = ("metrics", "attacker", "crossbank", "disclosure", "disclosure_loose")
WEB_DIR = Path(__file__).resolve().parents[1] / "ui_web"
ROOT = Path(__file__).resolve().parents[1]


class NewCase(BaseModel):
    token: str
    user: str


class UserBody(BaseModel):
    user: str


class ChallengeBody(BaseModel):
    note: str


class DecisionBody(BaseModel):
    user: str
    reason: str = ""


def default_store() -> Store:
    return Store(Path(os.environ.get("AXENTRA_RESULTS", ROOT / "results")),
                 Path(os.environ.get("AXENTRA_DATA", ROOT / "data")))


def create_app(store=None) -> FastAPI:
    app = FastAPI(title="Axentra FIN06 API")
    store = store if store is not None else default_store()
    cases = CaseBook(scrub=store.scrub)
    app.state.store, app.state.cases = store, cases

    def call(fn, *args, **kw):
        try:
            return fn(*args, **kw)
        except NotFound as e:
            raise HTTPException(status_code=404, detail=str(e))
        except KeyError as e:
            raise HTTPException(status_code=404, detail=f"unknown case {e}")
        except CaseError as e:
            raise HTTPException(status_code=409, detail=str(e))
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))

    @app.get("/health")
    def health() -> dict:
        return {"ok": True, "phase": 5}

    @app.get("/queue")
    def queue(bank: str = "A", limit: int = 100):
        if bank not in ("A", "B"):
            raise HTTPException(status_code=400, detail="bank must be A or B")
        return call(store.queue, bank, limit=max(1, min(limit, 1000)))

    @app.get("/account/{token}")
    def account(token: str):
        return call(store.account, token)

    @app.get("/lookalike")
    def lookalike():
        """The honest merchant left out of the queue, with why (passport + counter-evidence)."""
        return call(store.lookalike)

    @app.get("/ring/{ring_id}")
    def ring(ring_id: str, view: str = "joined", links: str = "on", bank: str | None = None):
        if bank is not None and bank not in ("A", "B"):
            raise HTTPException(status_code=400, detail="bank must be A or B")
        return call(store.ring, ring_id, view, links, bank)

    @app.post("/case")
    def create_case(body: NewCase):
        """Flag the account and request a hold as `user` (the maker)."""
        if not body.user.strip():
            raise HTTPException(status_code=409, detail="user must not be blank")
        acc = call(store.account, body.token)
        codes = [r["code"] for r in acc["reasons"]]      # the 3-6 codes shown to the analyst
        cid = cases.flag(body.token, acc["band"], codes, bank=acc["bank"])
        return call(cases.request_hold, cid, body.user)

    @app.get("/case/{case_id}")
    def get_case(case_id: str):
        return call(cases.get, case_id)

    @app.post("/case/{case_id}/approve")
    def approve(case_id: str, body: UserBody):
        return call(cases.approve, case_id, body.user)

    @app.post("/case/{case_id}/challenge")
    def challenge(case_id: str, body: ChallengeBody):
        return call(cases.challenge, case_id, body.note)

    @app.post("/case/{case_id}/reverse")
    def reverse(case_id: str, body: DecisionBody):
        case = call(cases.reverse, case_id, body.user, body.reason)
        return {**case, "notice": cases.notices()[-1], "ring_rescored": call(store.mark_reversed, case["token"])}

    @app.post("/case/{case_id}/uphold")
    def uphold(case_id: str, body: UserBody):
        return call(cases.uphold, case_id, body.user)

    @app.get("/notices")
    def notices():
        return cases.notices()

    @app.get("/notices/filed")
    def notices_filed():
        """Reversal notices filed against each flagging bank's record (audit)."""
        return cases.filed()

    @app.get("/dashboard")
    def dashboard():
        return cases.dashboard()

    @app.get("/results/{table}")
    def results(table: str):
        if table not in RESULT_TABLES:
            raise HTTPException(status_code=404, detail=f"table must be one of {', '.join(RESULT_TABLES)}")
        return call(store.table, table)

    @app.get("/attacker/animation")
    def animation():
        return call(store.animation)

    if WEB_DIR.is_dir():   # analyst desk (ui_web/): open http://localhost:8000/app/
        from fastapi.responses import RedirectResponse
        from fastapi.staticfiles import StaticFiles
        app.mount("/app", StaticFiles(directory=str(WEB_DIR), html=True), name="app")

        @app.get("/", include_in_schema=False)
        def root():
            return RedirectResponse("/app/")

    return app


app = create_app()
