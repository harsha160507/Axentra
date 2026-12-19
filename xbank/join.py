"""Disclosure-limited join on tokens, then joined rescoring (B5.2, B5.3). Phase 4."""
from __future__ import annotations

# The only fields that may cross per token (B5.1). Raw account_id, names, balances never cross.
SHARED_FIELDS = ("token", "band", "reason_codes", "link_evidence_refs", "passport_claim")


def shared_payload(bank: str, scores, reasons, links, xbank_tokens, threshold: float, key: bytes):
    """What one bank sends: DataFrame with exactly SHARED_FIELDS.

    Rows: accounts with own score >= `threshold`, plus every token already on its cross-bank payments.
    """
    raise NotImplementedError("phase 4: join")


class MatchingService:
    """Sees tokens only. Takes no key and stores no raw IDs."""

    def __init__(self) -> None:
        self.payloads: dict = {}

    def receive(self, bank: str, payload) -> None:
        raise NotImplementedError("phase 4: join")

    def joined(self):
        """Tokens seen by both banks, with each side's fields."""
        raise NotImplementedError("phase 4: join")


def joined_scores(tables, features, scores, links, threshold: float, key: bytes, passports=None):
    """DataFrame account_id, bank, score_alone, score_joined, band_alone, band_joined."""
    raise NotImplementedError("phase 4: join")


def main() -> None:
    print("[join] not built yet (phase 4)")
