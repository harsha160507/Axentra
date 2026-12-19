"""FastAPI over precomputed results (B10). Phase 5.

Run: uvicorn api.main:app --reload
Results directory: AXENTRA_RESULTS (default results/). `create_app(store)` lets tests pass a mock store.
"""
from __future__ import annotations

from fastapi import FastAPI, HTTPException

RESULT_TABLES = ("metrics", "attacker", "crossbank", "disclosure")


def create_app(store=None) -> FastAPI:
    app = FastAPI(title="Axentra FIN06 API")

    @app.get("/health")
    def health() -> dict:
        return {"ok": True, "phase": 0}

    def todo():
        raise HTTPException(status_code=501, detail="phase 5")

    @app.get("/queue")
    def queue(bank: str = "A"):
        todo()

    @app.get("/account/{account_id}")
    def account(account_id: str):
        todo()

    @app.get("/ring/{ring_id}")
    def ring(ring_id: str, view: str = "joined", links: str = "on"):
        todo()

    @app.post("/case")
    def create_case():
        todo()

    @app.post("/case/{case_id}/approve")
    def approve(case_id: str):
        todo()

    @app.post("/case/{case_id}/challenge")
    def challenge(case_id: str):
        todo()

    @app.post("/case/{case_id}/reverse")
    def reverse(case_id: str):
        todo()

    @app.get("/results/{table}")
    def results(table: str):
        todo()

    @app.get("/attacker/animation")
    def animation():
        todo()

    return app


app = create_app()
