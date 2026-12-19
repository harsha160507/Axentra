"""Synthetic world: two banks, accounts, transactions, rings, victims (DETAILS.md B1).

Phase 1. `load_config` is real (phase 0); everything else is the phase 1 contract.
"""
from __future__ import annotations

import copy
from pathlib import Path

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
