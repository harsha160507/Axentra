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


class _World:
    """Mutable world under construction. Account attributes live in parallel numpy arrays."""

    def __init__(self, cfg: dict) -> None:
        self.cfg = cfg
        self.seed = int(cfg["seed"])
        self.rng = np.random.default_rng(self.seed)
        self.start = pd.Timestamp(cfg["start_date"])
        self.months = int(cfg["months"])
        self.mb = _month_bounds(self.start, self.months)
        self.T = int(self.mb[-1])
        self.n_bank = {b: int(cfg["banks"][b]) for b in BANKS}
        self.N = sum(self.n_bank.values())
        self.f = self.N / FULL_ACCOUNTS
        self.tx = _Tx()
        self._roster()
        self._exits()

    # ---- accounts -------------------------------------------------------------------------

    def _roster(self) -> None:
        rng, N = self.rng, self.N
        self.ids = np.array([f"AC{i:06d}" for i in range(N)], dtype=object)
        bank = np.array(["A"] * self.n_bank["A"] + ["B"] * self.n_bank["B"], dtype=object)
        rng.shuffle(bank)
        self.bank = bank
        self.idx = {a: i for i, a in enumerate(self.ids)}
        self.arch = np.full(N, "regular", dtype=object)
        self.atype = np.full(N, "individual", dtype=object)
        self.ring_of = np.full(N, -1, dtype=np.int64)
        self.group = np.full(N, -1, dtype=np.int64)       # lookalike entity index within its archetype
        # free pools per bank (shuffled); roles are taken from the end
        self.pool = {b: list(rng.permutation(np.flatnonzero(bank == b))) for b in BANKS}

        # onboarding: branches and agents per bank
        self.branches = {b: max(4, int(round((60 if b == "A" else 40) * self.f))) for b in BANKS}
        br = np.array([rng.integers(0, self.branches[b]) for b in bank])
        self.branch = np.array([f"{b}-BR{x:03d}" for b, x in zip(bank, br)], dtype=object)
        self.agent = np.array([f"{b}-AG{x:03d}{rng.integers(0, 3)}" for b, x in zip(bank, br)], dtype=object)
        # open dates in seconds from month-1 start: most accounts predate month 1 by up to 5 years
        five_y = 5 * 365 * DAY
        self.open_s = -rng.integers(30 * DAY, five_y, size=N)
        new = rng.random(N) < 0.04
        self.open_s[new] = rng.integers(0, int(self.T * 0.8), size=new.sum())
        self.income = rng.choice([1, 2, 3, 4, 5], size=N, p=[0.2, 0.3, 0.28, 0.15, 0.07])
        self.kyc = rng.random(N) < 0.97

        # fingerprints: own devices, ip prefixes from a shared ISP pool, phone, email pattern
        dev = _hex(rng, N)
        dev2 = _hex(rng, N)
        has2 = rng.random(N) < 0.35
        self.devices = [[f"D{d}"] + ([f"D{e}"] if h else []) for d, e, h in zip(dev, dev2, has2)]
        n_ip = max(50, N // 4)
        ip_pool = np.array([f"{a}.{b}.{c}" for a, b, c in zip(rng.choice([49, 103, 106, 117, 122, 157, 182, 223], n_ip),
                                                               rng.integers(0, 256, n_ip), rng.integers(0, 256, n_ip))],
                           dtype=object)
        ip1 = rng.integers(0, n_ip, N)
        ip2 = rng.integers(0, n_ip, N)
        has_ip2 = rng.random(N) < 0.5
        self.ip_pool = ip_pool
        self.ips = [[ip_pool[a]] + ([ip_pool[b]] if h and b != a else []) for a, b, h in zip(ip1, ip2, has_ip2)]
        self.phone = np.array([f"P{h}" for h in _hex(rng, N, 12)], dtype=object)
        w = 1.0 / np.arange(1, len(EMAIL_PATTERNS) + 1)
        self.email = rng.choice(np.array(EMAIL_PATTERNS, dtype=object), size=N, p=w / w.sum())
        # personal payment habits
        self.wallet_user = rng.random(N) < 0.35
        self.crypto_user = rng.random(N) < 0.08

    def take(self, n: int, bank: str | None = None) -> np.ndarray:
        """Take `n` free accounts (one bank, or each drawn by bank share when `bank` is None)."""
        out = []
        for _ in range(n):
            b = bank or ("A" if self.rng.random() < self.n_bank["A"] / self.N else "B")
            if not self.pool[b]:
                b = "B" if b == "A" else "A"
            out.append(self.pool[b].pop())
        return np.array(out, dtype=np.int64)

    def open_before(self, idx: np.ndarray, latest_s: int) -> None:
        """Make sure accounts `idx` were open at least a week before `latest_s`."""
        late = self.open_s[idx] > latest_s - 7 * DAY
        self.open_s[idx[late]] = latest_s - self.rng.integers(7 * DAY, 120 * DAY, size=late.sum())

    # ---- exits and external parties ---------------------------------------------------------

    def _exits(self) -> None:
        rng, ex = self.rng, self.cfg["exits"]
        self.atms = np.array([f"ATM{i:04d}" for i in range(ex["atm_locations"])], dtype=object)
        self.exchanges = np.array([f"EX{i}" for i in range(ex["crypto_exchanges"])], dtype=object)
        self.wallets = np.array([f"WAL{i}" for i in range(ex["wallets"])], dtype=object)
        n_cm = int(self.cfg["merchants"]["colluding"])
        self.colluding = np.array([f"CM{h}" for h in _hex(rng, n_cm, 8)], dtype=object)
        # habits pointing at the real exit pools
        self.wallet_id = np.array([f"{self.wallets[rng.integers(0, len(self.wallets))]}-{h}"
                                   for h in _hex(rng, self.N, 8)], dtype=object)
        self.crypto_ref = np.array([f"{self.exchanges[rng.integers(0, len(self.exchanges))]}-{h}"
                                    for h in _hex(rng, self.N, 12)], dtype=object)
        self.home_atm = rng.integers(0, len(self.atms), size=(self.N, 2))
        self.billers = np.array([f"BILL{i:03d}" for i in range(60)], dtype=object)
        self.ext_people = np.array([f"XP{h}" for h in _hex(rng, max(2000, self.N // 2), 9)], dtype=object)
        self.ext_suppliers = np.array([f"SUP{h}" for h in _hex(rng, max(300, self.N // 40), 8)], dtype=object)
        self.ext_clients = np.array([f"CLI{h}" for h in _hex(rng, max(300, self.N // 40), 8)], dtype=object)
        self.ext_employers = np.array([f"EMP{h}" for h in _hex(rng, max(100, self.N // 100), 8)], dtype=object)

