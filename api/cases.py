"""Maker-checker hold and reversal path (B9). Phase 5 (pure logic, used by the API)."""
from __future__ import annotations

import itertools
import re
import statistics
from datetime import datetime, timezone
from typing import Callable

STATES = ("flagged", "hold_requested", "held", "challenged", "reversed", "upheld")
TRANSITIONS = {
    "flagged": ("hold_requested",),
    "hold_requested": ("held",),
    "held": ("challenged",),
    "challenged": ("reversed", "upheld"),
}
MINUTES_PER_REVIEW = 12      # B8.2: 12 min per review
ALERT_BUDGET_K = 40          # alerts reviewed per day


class CaseError(Exception):
    """Invalid transition or maker-checker violation (API maps it to 409)."""


def _now() -> datetime:
    return datetime.now(timezone.utc)


# any case, also glued to "_" or a letter/digit; not inside a hex token (no hex char right before or after)
ACCOUNT_ID = re.compile(r"(?<![a-f])AC\d{6}(?![0-9a-f])", re.I)
OTHER_BANK = {"A": "B", "B": "A"}


def default_scrub(text: str) -> str:
    """No id->token map: every raw account id becomes "[account]"."""
    return ACCOUNT_ID.sub("[account]", str(text))


def _user(user) -> str:
    """Users compare stripped and case-folded; blank users are refused."""
    u = str(user or "").strip()
    if not u:
        raise CaseError("user must not be blank")
    return u


class CaseBook:
    """Cases keyed by case_id. Stores tokens, never raw account IDs."""

    def __init__(self, clock: Callable[[], datetime] = _now,
                 scrub: Callable[[str], str] = default_scrub) -> None:
        self._clock = clock
        self._scrub = lambda t: default_scrub(scrub(t))     # known ids -> tokens, the rest -> [account]
        self._filed: dict[str, list[dict]] = {}              # notices filed against the flagging bank
        self._cases: dict[str, dict] = {}
        self._notices: list[dict] = []
        self._ids = itertools.count(1)

    def _case(self, case_id: str) -> dict:
        if case_id not in self._cases:
            raise KeyError(case_id)
        return self._cases[case_id]

    def _move(self, case: dict, to: str) -> None:
        if to not in TRANSITIONS.get(case["state"], ()):
            raise CaseError(f"case {case['case_id']}: {case['state']} -> {to} not allowed")
        case["state"] = to
        case[f"{to}_at"] = self._clock().isoformat()

    def flag(self, token: str, band: str, reason_codes: list[str], bank: str | None = None) -> str:
        case_id = f"C{next(self._ids):05d}"
        self._cases[case_id] = {
            "case_id": case_id, "token": token, "band": band, "reason_codes": list(reason_codes),
            "bank": bank,
            "state": "flagged", "flagged_at": self._clock().isoformat(),
            "requested_by": None, "approved_by": None, "challenge_note": None,
            "reversal_reason": None, "decided_by": None, "reviews": 0,
        }
        return case_id

    def request_hold(self, case_id: str, user: str) -> dict:
        case = self._case(case_id)
        user = _user(user)
        self._move(case, "hold_requested")
        case["requested_by"] = user
        case["reviews"] += 1
        return dict(case)

    def approve(self, case_id: str, user: str) -> dict:
        """Second reviewer. Same user as requested_by -> CaseError."""
        case = self._case(case_id)
        user = _user(user)
        if case["state"] == "hold_requested" and user.casefold() == str(case["requested_by"]).casefold():
            raise CaseError("maker-checker: the approver must differ from the requester")
        self._move(case, "held")
        case["approved_by"] = user
        case["reviews"] += 1
        return dict(case)

    def challenge(self, case_id: str, note: str) -> dict:
        case = self._case(case_id)
        self._move(case, "challenged")
        case["challenge_note"] = self._scrub(note)
        return dict(case)

    def reverse(self, case_id: str, user: str, reason: str) -> dict:
        """-> reversed; emits a reversal notice {token, case_id, from_bank, to_bank} for the other
        bank and files it against the flagging bank's record (audit only)."""
        case = self._case(case_id)
        user = _user(user)
        if not str(reason or "").strip():
            raise CaseError("a reversal needs a reason")
        self._move(case, "reversed")
        case["reversal_reason"], case["decided_by"] = self._scrub(reason), user
        case["reviews"] += 1
        bank = case.get("bank")
        notice = {"token": case["token"], "case_id": case_id, "reason": case["reversal_reason"],
                  "sent_at": case["reversed_at"], "from_bank": bank, "to_bank": OTHER_BANK.get(bank)}
        self._notices.append(notice)
        self._filed.setdefault(bank or "unknown", []).append(dict(notice))
        return dict(case)

    def uphold(self, case_id: str, user: str) -> dict:
        case = self._case(case_id)
        user = _user(user)
        self._move(case, "upheld")
        case["decided_by"] = user
        case["reviews"] += 1
        return dict(case)

    def get(self, case_id: str) -> dict:
        return dict(self._case(case_id))

    def notices(self) -> list[dict]:
        """Reversal notices sent to the other bank."""
        return [dict(n) for n in self._notices]

    def filed(self) -> dict[str, list[dict]]:
        """Reversal notices filed against each flagging bank's record."""
        return {b: [dict(n) for n in ns] for b, ns in self._filed.items()}

    def dashboard(self) -> dict:
        """reversals_per_100_flags, median_hold_to_reversal_h, analyst_minutes_per_case."""
        cases = list(self._cases.values())
        n = len(cases)
        reversed_ = [c for c in cases if c["state"] == "reversed"]
        hours = [(datetime.fromisoformat(c["reversed_at"]) - datetime.fromisoformat(c["held_at"]))
                 .total_seconds() / 3600 for c in reversed_ if c.get("held_at")]
        return {
            "flags": n,
            "reversals": len(reversed_),
            "reversals_per_100_flags": 100.0 * len(reversed_) / n if n else 0.0,
            "median_hold_to_reversal_h": statistics.median(hours) if hours else None,
            "analyst_minutes_per_case": (MINUTES_PER_REVIEW * sum(c["reviews"] for c in cases) / n
                                         if n else 0.0),
            "queue_cost_per_day_min": MINUTES_PER_REVIEW * ALERT_BUDGET_K,
            "reversals_filed_by_bank": {b: len(ns) for b, ns in self._filed.items()},
        }
