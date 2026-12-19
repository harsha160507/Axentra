"""Cross-bank table: A alone, B alone, joined (passports off), joined (passports on) (B8.5). Phase 6."""
from __future__ import annotations

ROWS = ("bank_a_alone", "bank_b_alone", "joined_passports_off", "joined_passports_on")
COLUMNS = ("row", "ring_detection_rate", "lo", "hi", "precision", "false_positives_added",
           "pct_customers_disclosed")
CSV = "crossbank_table.csv"


def crossbank_table(tables, features, scores, links, key: bytes):
    raise NotImplementedError("phase 6: cross-bank table")
