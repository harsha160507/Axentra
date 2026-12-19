"""Read-only view over results/ and data/ for the API (B10). Phase 5.

`Store.mock()` returns a small hand-made store with the same JSON shapes, so the UI (P5a) and the
API tests run before real results exist. These shapes are the contract between Track D and Track U.
"""
from __future__ import annotations

from pathlib import Path


class Store:
    def __init__(self, results_dir: Path, data_dir: Path) -> None:
        self.results_dir, self.data_dir = results_dir, data_dir

    @classmethod
    def mock(cls) -> "Store":
        raise NotImplementedError("phase 5: mock store")

    def queue(self, bank: str) -> list[dict]:
        """[{token, band, score_alone, score_joined, ring_id, money_reachable}], money_reachable desc."""
        raise NotImplementedError("phase 5: store")

    def account(self, token: str) -> dict:
        """{token, bank, band, score_alone, score_joined, features, reasons: [{code, strength,
        txn_ids, text}], counter_evidence: [{check, fired, detail}]}."""
        raise NotImplementedError("phase 5: store")

    def ring(self, ring_id: str, view: str, links: str) -> dict:
        """{ring_id, stats, nodes: [{token, bank, band, p}], edges: [{source, target, kind:
        "money"|"link", type, weight, evidence}]}."""
        raise NotImplementedError("phase 5: store")

    def table(self, name: str) -> list[dict]:
        raise NotImplementedError("phase 5: store")

    def animation(self) -> dict:
        raise NotImplementedError("phase 5: store")
