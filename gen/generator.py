"""Synthetic world: two banks, accounts, transactions, rings, victims (DETAILS.md B1).

Phase 1. `load_config` is real (phase 0); everything else is the phase 1 contract.
"""
from __future__ import annotations

import copy
import math
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "gen" / "config.yaml"
DATA_DIR = ROOT / "data"

TABLES = ("accounts", "transactions", "rings", "victims")

ACCOUNT_COLUMNS = (
    "account_id", "bank", "open_date", "branch_id", "onboarding_agent_id", "type",
    "income_band", "kyc_verified", "device_ids", "ip_prefixes", "phone_hash", "email_pattern",
    "pre_period_in", "pre_period_out",           # synthetic 6-month pre-period averages (B1.5)
    "is_mule", "ring_id", "archetype",           # ground truth, never features
)
TRANSACTION_COLUMNS = (
    "txn_id", "ts", "src_account", "dst_account", "src_bank", "dst_bank", "amount",
    "channel", "exit_type", "exit_ref", "device_id", "ip_prefix",
)
RING_COLUMNS = (
    "ring_id", "size", "archetype", "evasions", "first_inflow_ts", "month_introduced", "held_out",
)
VICTIM_COLUMNS = (
    "victim_id", "ring_id", "first_payment_ts", "last_payment_ts", "n_payments", "total_amount",
)
GROUND_TRUTH_COLUMNS = ("is_mule", "ring_id", "archetype")

BANKS = ("A", "B")
ACCOUNT_TYPES = ("individual", "business", "merchant")
CHANNELS = ("UPI", "IMPS", "NEFT", "QR", "ATM", "CRYPTO", "WALLET", "CARD")
EXIT_TYPES = ("bank_transfer", "merchant_qr", "cash", "crypto", "wallet")
RING_PATTERNS = ("chain", "hub_and_spoke", "fan_out", "circular")
HELD_OUT_ARCHETYPES = ("trading_wash",)
LOOKALIKE_ARCHETYPES = (
    "payroll", "household", "merchant_retail", "merchant_clique",
    "aggregator", "device_sharing", "slow_saver", "small_business",
)


def load_config(scale: str = "full", path: Path | None = None) -> dict:
    """Return the config with `scales[scale]` merged to the top level (keys: banks, rings, ...)."""
    raw = yaml.safe_load(Path(path or CONFIG_PATH).read_text(encoding="utf-8"))
    if scale not in raw["scales"]:
        raise KeyError(f"unknown scale {scale!r}; have {sorted(raw['scales'])}")
    cfg = copy.deepcopy({k: v for k, v in raw.items() if k != "scales"})
    cfg.update(copy.deepcopy(raw["scales"][scale]))
    cfg["scale"] = scale
    return cfg


def generate(cfg: dict) -> dict:
    """Build the world from `cfg`: {"accounts", "transactions", "rings", "victims"} DataFrames.

    Same seed -> identical tables. Rings and lookalikes are matched on degree, volume and
    channel mix (B1.3). Evasion flags obey `cfg["evasions"]["min_ring_size"]` and held-out rules.
    """
    raise NotImplementedError("phase 1: generator")


def write_tables(tables: dict, out_dir: Path = DATA_DIR) -> None:
    """Write each table as `<name>.parquet` into `out_dir`."""
    raise NotImplementedError("phase 1: generator")


def read_tables(in_dir: Path = DATA_DIR) -> dict:
    """Read the four parquet tables back."""
    raise NotImplementedError("phase 1: generator")


def main(scale: str = "full") -> None:
    try:
        tables = generate(load_config(scale))
    except NotImplementedError as e:
        print(f"[data] not built yet ({e})")
        return
    write_tables(tables)


# --------------------------------------------------------------------------------------------
# Building blocks (phase 1)
# --------------------------------------------------------------------------------------------

DAY = 86_400
HOUR = 3_600
FULL_ACCOUNTS = 40_000          # lookalike plan below is written for the full scale
SLOW_LEVELS = ("days", "weeks", "months")
SPLIT_TRACES = ("victims", "exits", "devices", "onboarding", "timing")
EMAIL_PATTERNS = (
    "first.last@gmail", "firstlast##@gmail", "first_last@yahoo", "first.l@outlook",
    "flast####@gmail", "first.last##@rediffmail", "firstl@icloud", "first####@gmail",
    "first.last@company", "last.first@gmail", "f.last##@yahoo", "first_last###@outlook",
)


def _hex(rng: np.random.Generator, n: int, width: int = 10) -> np.ndarray:
    """`n` random lowercase hex strings of `width` digits (deterministic under `rng`)."""
    vals = rng.integers(0, 16 ** width, size=n, dtype=np.int64) if width <= 15 else None
    return np.array([format(int(v), f"0{width}x") for v in vals], dtype=object)


def _month_bounds(start: pd.Timestamp, months: int) -> np.ndarray:
    """Seconds from `start` to the start of month 1..months+1 (index 0 = month 1 start = 0)."""
    return np.array([int((start + pd.DateOffset(months=i) - start).total_seconds())
                     for i in range(months + 1)], dtype=np.int64)


def _diurnal_seconds(rng: np.random.Generator, n: int) -> np.ndarray:
    """Second of the day with a daytime peak (people pay during waking hours)."""
    hours = np.arange(24)
    w = np.where((hours >= 8) & (hours <= 22), 1.0, 0.15)
    w[[12, 13, 19, 20]] *= 1.6
    h = rng.choice(24, size=n, p=w / w.sum())
    return h * HOUR + rng.integers(0, HOUR, size=n)


def _scaled(full_count: int, f: float, floor: int) -> int:
    return max(int(floor), int(round(full_count * f)))


class _Tx:
    """Append-only transaction buffer. Each block is a dict of equal-length arrays.

    `ring` marks planted ring-flow rows with the ring's index (-1 = not ring flow): ground truth
    used only to fill `rings.txn_ids` and to keep ring flow out of the pre-period averages.
    """

    COLS = ("src", "dst", "ts", "amount", "channel", "exit_type", "exit_ref", "ring")

    def __init__(self) -> None:
        self.blocks: list[dict] = []

    def emit(self, src, dst, ts, amount, channel, exit_type=None, exit_ref=None, ring=-1) -> None:
        src = np.asarray(src, dtype=object)
        n = len(src)
        if n == 0:
            return

        def full(v, dtype=object):
            if isinstance(v, np.ndarray) or isinstance(v, list):
                return np.asarray(v, dtype=dtype)
            return np.full(n, v, dtype=dtype)

        self.blocks.append({
            "src": src, "dst": full(dst), "ts": full(ts, np.int64),
            "amount": np.round(full(amount, float), 2), "channel": full(channel),
            "exit_type": full(exit_type), "exit_ref": full(exit_ref), "ring": full(ring, np.int64),
        })

    def frame(self) -> pd.DataFrame:
        if not self.blocks:
            return pd.DataFrame({c: [] for c in self.COLS})
        return pd.DataFrame({c: np.concatenate([b[c] for b in self.blocks]) for c in self.COLS})

    def count(self) -> int:
        return sum(len(b["src"]) for b in self.blocks)


def _upi_or_imps(amount: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """UPI up to 1 lakh (mostly), IMPS above or by habit, NEFT for very large amounts."""
    amount = np.asarray(amount, dtype=float)
    ch = np.where(rng.random(len(amount)) < 0.8, "UPI", "IMPS").astype(object)
    ch[amount > 100_000] = "IMPS"
    ch[amount > 500_000] = "NEFT"
    return ch
