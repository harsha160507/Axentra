"""Reason codes: rules on the account's own data, separate from the model, citing txn IDs (B4.1).

Phase 2. Rules use peer percentiles, never fixed counts.
"""
from __future__ import annotations

REASON_CODES = (
    "MANY_IN_FEW_OUT", "PASS_THROUGH", "FAST_FORWARD", "EXIT_DIVERSITY", "CASH_CRYPTO_EXIT",
    "COHORT_OPENING", "SHARED_FINGERPRINT", "DORMANT_BURST", "CROSS_BANK_LINK",
)
COUNTER_EVIDENCE_CODE = "COUNTER_EVIDENCE_CHECKED"   # listed always, outside the 3-6 count
COUNTER_EVIDENCE_CHECKS = ("billing_pattern", "repeat_counterparties", "payroll_regular", "passport")
MIN_CODES, MAX_CODES = 3, 6


def reasons_for_all(features, scores, tables):
    """DataFrame: account_id, code, strength, txn_ids (list[str]), text.

    For every account at freeze or above: 3-6 codes, strongest first, each citing real txn IDs
    that involve the account.
    """
    raise NotImplementedError("phase 2: reasons")


def counter_evidence_for_all(features, scores, tables):
    """DataFrame: account_id, check (one of COUNTER_EVIDENCE_CHECKS), fired (bool), detail."""
    raise NotImplementedError("phase 2: reasons")
