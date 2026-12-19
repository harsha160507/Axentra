"""Merchant passport: weighted counter-evidence issued by the merchant's own bank (B6). Phase 4.

First feature to cut if behind ("designed, not built").
"""
from __future__ import annotations

# Rule: link weights through a passport merchant x 0.4. (B3.2's "0.15" for common_exit is this
# rounded: 0.35 x 0.4 = 0.14. The multiplier wins.)
PASSPORT_MULTIPLIER = 0.4
MIN_STEADY_MONTHS = 3
REPEAT_SHARE_ISSUE_PCT = 0.50          # >= p50 of merchants to issue
REPEAT_SHARE_WITHDRAW_PCT = 0.25       # < p25 withdraws


def eligible_merchants(accounts, transactions, scores, as_of):
    """DataFrame merchant account_id, bank, eligible (bool), reasons. Own bank's merchants only."""
    raise NotImplementedError("phase 4: passport")


def apply(links, passports):
    """Return `links` with weights through passport merchants multiplied by PASSPORT_MULTIPLIER.

    Never drops a link. Only edges whose evidence names the merchant are touched.
    """
    raise NotImplementedError("phase 4: passport")


def withdrawals(passports, transactions, scores, as_of):
    """Passports to withdraw at `as_of` (inflow from freeze/escalate accounts, or repeat share < p25).

    Rescoring after a withdrawal applies from that date forward; earlier scores are not rewritten.
    """
    raise NotImplementedError("phase 4: passport")
