"""Out-of-time split (B1.5): train/tune on months 1-4, test on months 5-6. Real since phase 0."""
from __future__ import annotations

from datetime import date, datetime

from gen.generator import load_config

_CFG = load_config("full")
START = date.fromisoformat(_CFG["start_date"])
TRAIN_MONTHS = tuple(_CFG["split"]["train_months"])
TEST_MONTHS = tuple(_CFG["split"]["test_months"])
BASELINE_MONTHS = tuple(_CFG["split"]["baseline_months"])


def month_of(ts: date | datetime, start: date = START) -> int:
    """Month number of `ts` (1 = the month containing `start`). Before start -> <= 0."""
    d = ts.date() if isinstance(ts, datetime) else ts
    return (d.year - start.year) * 12 + (d.month - start.month) + 1


def month_start(month: int, start: date = START) -> date:
    """First day of month number `month`."""
    idx = start.year * 12 + (start.month - 1) + (month - 1)
    return date(idx // 12, idx % 12 + 1, 1)


def is_train(ts) -> bool:
    return month_of(ts) in TRAIN_MONTHS


def is_test(ts) -> bool:
    return month_of(ts) in TEST_MONTHS
