"""Maker-checker hold and reversal path (B9). Phase 5 (pure logic, used by the API)."""
from __future__ import annotations

STATES = ("flagged", "hold_requested", "held", "challenged", "reversed", "upheld")
TRANSITIONS = {
    "flagged": ("hold_requested",),
    "hold_requested": ("held",),
    "held": ("challenged",),
    "challenged": ("reversed", "upheld"),
}


class CaseError(Exception):
    """Invalid transition or maker-checker violation (API maps it to 409)."""


class CaseBook:
    """Cases keyed by case_id. Stores tokens, never raw account IDs."""

    def flag(self, token: str, band: str, reason_codes: list[str]) -> str:
        raise NotImplementedError("phase 5: cases")

    def request_hold(self, case_id: str, user: str) -> dict:
        raise NotImplementedError("phase 5: cases")

    def approve(self, case_id: str, user: str) -> dict:
        """Second reviewer. Same user as requested_by -> CaseError."""
        raise NotImplementedError("phase 5: cases")

    def challenge(self, case_id: str, note: str) -> dict:
        raise NotImplementedError("phase 5: cases")

    def reverse(self, case_id: str, user: str, reason: str) -> dict:
        """-> reversed; emits a reversal notice {token, case_id} for the other bank."""
        raise NotImplementedError("phase 5: cases")

    def uphold(self, case_id: str, user: str) -> dict:
        raise NotImplementedError("phase 5: cases")

    def get(self, case_id: str) -> dict:
        raise NotImplementedError("phase 5: cases")

    def notices(self) -> list[dict]:
        """Reversal notices sent to the other bank."""
        raise NotImplementedError("phase 5: cases")

    def dashboard(self) -> dict:
        """reversals_per_100_flags, median_hold_to_reversal_h, analyst_minutes_per_case."""
        raise NotImplementedError("phase 5: cases")
