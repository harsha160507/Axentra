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


    # ---- legit lookalikes (B1.3), assigned before anything else -------------------------------

    def assign_lookalikes(self) -> None:
        rng, f, la = self.rng, self.f, self.cfg["lookalikes"]
        ent, acc = int(la["min_entities"]), int(la["min_accounts"])

        def mark(idx, arch, atype="individual", group=-1):
            self.arch[idx] = arch
            self.atype[idx] = atype
            self.group[idx] = group

        # merchants: retail with repeat customers, dense cliques, and plain merchants
        n_legit = int(self.cfg["merchants"]["legit"])
        n_retail = max(acc, int(round(n_legit * 0.375)))
        n_clique = max(acc, int(round(n_legit * 0.25)))
        self.merch_retail = self.take(n_retail)
        mark(self.merch_retail, "merchant_retail", "merchant")
        self.cliques = []
        left = n_clique
        while left > 0:
            k = int(min(left, rng.integers(6, 13)))
            if left - k < 6 and self.cliques:          # never leave a clique smaller than 6
                k = left
            members = self.take(k)
            mark(members, "merchant_clique", "merchant", len(self.cliques))
            self.cliques.append(members)
            left -= k
        self.merch_generic = self.take(max(0, n_legit - n_retail - n_clique))
        mark(self.merch_generic, "merchant", "merchant")
        self.merchants = np.concatenate([self.merch_retail, *self.cliques, self.merch_generic])

        # payroll employers (employees are picked from regular accounts later)
        self.employers = self.take(_scaled(40, f, ent))
        mark(self.employers, "payroll", "business")

        # household expense sharing: 2-5 members, first member holds the shared pot
        self.households = []
        for g in range(_scaled(120, f, ent)):
            members = self.take(int(rng.integers(2, 6)))
            mark(members, "household", group=g)
            home_ip = self.ip_pool[rng.integers(0, len(self.ip_pool))]
            for i in members:
                self.ips[i] = [home_ip] + self.ips[i][1:]
            if rng.random() < 0.3:                       # a family tablet used by everyone
                shared = f"D{_hex(rng, 1)[0]}"
                for i in members:
                    self.devices[i] = self.devices[i] + [shared]
            self.households.append(members)

        # payment aggregators connect unrelated merchants across banks
        self.aggregators = self.take(_scaled(40, f, ent))
        mark(self.aggregators, "aggregator", "business")
        self.agg_clients = [rng.choice(self.merchants, size=int(rng.integers(8, 21)), replace=False)
                            for _ in self.aggregators]

        # innocent device sharing: families or shops sharing one phone and one connection
        self.device_groups = []
        for g in range(_scaled(150, f, ent)):
            members = self.take(int(rng.integers(2, 5)))
            mark(members, "device_sharing", group=g)
            shared = f"D{_hex(rng, 1)[0]}"
            ip = self.ip_pool[rng.integers(0, len(self.ip_pool))]
            for i in members:
                self.devices[i] = [shared] + self.devices[i][1:]
                self.ips[i] = [ip] + self.ips[i][1:]
            self.device_groups.append(members)

        # slow savers: money in once or twice a month, out over the following weeks
        self.savers = self.take(_scaled(500, f, acc))
        mark(self.savers, "slow_saver")
        self.saver_sources = [rng.choice(self.ext_people, size=int(rng.integers(1, 9)), replace=False)
                              for _ in self.savers]

        # small businesses paying suppliers and a few workers
        self.small_biz = self.take(_scaled(400, f, acc))
        mark(self.small_biz, "small_business", "business")

    # ---- planted rings (B1.4) -------------------------------------------------------------------

    def plan_rings(self) -> None:
        """Ring sizes, archetypes, evasion flags and timing. Members are placed in `place_rings`."""
        rng, cfg, f = self.rng, self.cfg, self.f
        specs = []
        for bucket in ("small", "medium", "large"):
            lo, hi = cfg["rings"][bucket]["size"]
            sizes = np.arange(lo, hi + 1)
            w = np.exp(-(sizes - lo) / 14.0) if bucket == "medium" else np.ones(len(sizes))
            for s in rng.choice(sizes, size=int(cfg["rings"][bucket]["count"]), p=w / w.sum()):
                specs.append({"bucket": bucket, "size": int(s), "archetype": str(rng.choice(RING_PATTERNS)),
                              "evasions": [], "slow_level": None, "shared_traces": []})
        n = len(specs)
        min_size = cfg["evasions"]["min_ring_size"]
        not_large = [i for i in range(n) if specs[i]["bucket"] != "large"]

        # held out: the trading_wash archetype and the split_clean evasion, months 5-6 only
        tw = rng.choice(not_large, size=min(len(not_large), _scaled(30, f, 1)), replace=False)
        for i in tw:
            specs[i]["archetype"] = "trading_wash"
        cand = [i for i in not_large if specs[i]["size"] >= min_size["split_clean"] and i not in set(tw.tolist())]
        for i in rng.choice(cand, size=min(len(cand), _scaled(30, f, 1)), replace=False):
            specs[i]["evasions"].append("split_clean")

        # the other evasions, as independent flags
        for s in specs:
            big = s["size"] >= min_size["split_shared"]
            if big and "split_clean" not in s["evasions"] and rng.random() < 0.3:
                s["evasions"].append("split_shared")
            if s["size"] >= min_size["two_banks"] and rng.random() < 0.35:
                s["evasions"].append("two_banks")
            if rng.random() < 0.35:
                s["evasions"].append("multi_exit")
            if rng.random() < 0.3:
                s["evasions"].append("slow")
        # every spine scenario must exist even in a tiny world
        for ev in ("split_shared", "two_banks", "multi_exit", "slow"):
            if not any(ev in s["evasions"] for s in specs):
                ok = [s for s in specs if s["size"] >= min_size.get(ev, 0) and "split_clean" not in s["evasions"]
                      and s["archetype"] != "trading_wash"]
                ok[0]["evasions"].append(ev)

        held_arch = set(cfg["held_out"]["archetypes"])
        held_ev = set(cfg["held_out"]["evasions"])
        from_month = int(cfg["held_out"]["from_month"])
        for i, s in enumerate(specs):
            s["evasions"] = [e for e in EVASIONS_ORDER if e in s["evasions"]]
            if "slow" in s["evasions"]:
                s["slow_level"] = str(rng.choice(SLOW_LEVELS))
            if "split_shared" in s["evasions"]:
                k = int(rng.integers(2, 5))
                s["shared_traces"] = sorted(rng.choice(SPLIT_TRACES, size=k, replace=False).tolist(),
                                            key=SPLIT_TRACES.index)
            s["held_out"] = s["archetype"] in held_arch or bool(held_ev & set(s["evasions"]))
            if s["held_out"]:
                m = int(rng.choice(np.arange(from_month, self.months + 1)))
            elif s["bucket"] == "large":
                m = int(rng.integers(1, 4))
            else:
                m = int(rng.choice(np.arange(1, self.months + 1), p=[0.24, 0.2, 0.18, 0.16, 0.12, 0.10][: self.months]))
            s["month_introduced"] = m
            s["first_inflow_s"] = int(self.mb[m - 1] + rng.integers(0, 20 * DAY))
            stop = rng.random() < 0.25 and m <= self.months - 2
            s["end_s"] = int(min(self.T, s["first_inflow_s"] + rng.integers(60, 120) * DAY)) if stop else self.T
            s["ring_id"] = f"R{i:03d}"
            s["index"] = i
        self.rings = specs


    def place_rings(self) -> None:
        """Pick member accounts (by bank plan) and give mules their traits: cohorts, shared devices."""
        rng = self.rng
        mule_income = [0.35, 0.35, 0.2, 0.08, 0.02]
        # a few honest people use the same throwaway mail providers rings like
        rare = rng.random(self.N) < 0.01
        self.email[rare] = rng.choice(np.array(RARE_EMAIL_PATTERNS, dtype=object), size=rare.sum())
        for s in self.rings:
            k, evs = s["size"], s["evasions"]
            if "two_banks" in evs:
                first = "A" if rng.random() < 0.5 else "B"
                plan = [first if j % 2 == 0 else ("B" if first == "A" else "A") for j in range(k)]
            else:
                home = "A" if rng.random() < 0.6 else "B"
                other = "B" if home == "A" else "A"
                plan = [home] * k
                if s["bucket"] == "large":
                    plan = [other if rng.random() < 0.2 else home for _ in range(k)]
                elif k >= 6 and rng.random() < 0.15:
                    plan[int(rng.integers(0, k))] = other
            members = np.array([self.take(1, b)[0] for b in plan], dtype=np.int64)
            s["members"] = members
            self.ring_of[members] = s["index"]
            self.arch[members] = s["archetype"]
            self.atype[members] = "individual"
            if s["archetype"] == "trading_wash":
                self.atype[members[: max(1, k // 5)]] = "business"
            self.income[members] = rng.choice([1, 2, 3, 4, 5], size=k, p=mule_income)
            self.kyc[members] = rng.random(k) < 0.95
            self._mule_traits(s)
            self.open_before(members, s["first_inflow_s"])

    def networks(self, s: dict) -> list[np.ndarray]:
        """Split rings are cut into networks of two (consecutive members); others are one network."""
        m = s["members"]
        if set(s["evasions"]) & {"split_shared", "split_clean"}:
            return [m[j:j + 2] for j in range(0, len(m), 2)]
        return [m]

    def _cohort(self, idx: np.ndarray, around_s: int) -> None:
        """Open `idx` within 14 days of each other at one branch/agent per bank, before `around_s`."""
        rng = self.rng
        start = around_s - int(rng.integers(21, 70)) * DAY
        for b in BANKS:
            sel = idx[self.bank[idx] == b]
            if len(sel) == 0:
                continue
            br = int(rng.integers(0, self.branches[b]))
            self.branch[sel] = f"{b}-BR{br:03d}"
            self.agent[sel] = f"{b}-AG{br:03d}{rng.integers(0, 3)}"
            self.open_s[sel] = start + rng.integers(0, 14 * DAY, size=len(sel))

    def _share_device(self, idx: np.ndarray, device: str | None = None, ip: str | None = None) -> None:
        device = device or f"D{_hex(self.rng, 1)[0]}"
        ip = ip or self.ip_pool[self.rng.integers(0, len(self.ip_pool))]
        for i in idx:
            self.devices[i] = [device] + self.devices[i]
            self.ips[i] = [ip] + self.ips[i]

    def _mule_traits(self, s: dict) -> None:
        """Traces one operator leaves: opening cohort, shared phones, an email template.

        split_shared keeps the traces named in `shared_traces` across its pairs; split_clean keeps
        none across pairs (each pair has only its own)."""
        rng, m, evs = self.rng, s["members"], s["evasions"]
        split = bool(set(evs) & {"split_shared", "split_clean"})
        traces = set(s["shared_traces"]) if "split_shared" in evs else set()
        if not split:
            if rng.random() < 0.7:
                self._cohort(m[rng.random(len(m)) < 0.75], s["first_inflow_s"])
            n_op = max(1, len(m) // 6)
            ops = [(f"D{d}", self.ip_pool[rng.integers(0, len(self.ip_pool))]) for d in _hex(rng, n_op)]
            for i in m:
                if rng.random() < 0.6:
                    d, ip = ops[int(rng.integers(0, n_op))]
                    self._share_device(np.array([i]), d, ip)
            if rng.random() < 0.5:
                self.email[m[rng.random(len(m)) < 0.5]] = str(rng.choice(RARE_EMAIL_PATTERNS))
            return
        nets = self.networks(s)
        if "onboarding" in traces:
            self._cohort(m, s["first_inflow_s"])
        if "devices" in traces:
            d = f"D{_hex(rng, 1)[0]}"
            ip = self.ip_pool[rng.integers(0, len(self.ip_pool))]
            for net in nets:
                self._share_device(net[:1], d, ip)        # one member of every pair on the operator phone
        for net in nets:                                   # each pair always shares its own phone
            if len(net) == 2 and rng.random() < 0.7:
                self._share_device(net)


EVASIONS_ORDER = ("split_shared", "split_clean", "two_banks", "multi_exit", "slow")
RARE_EMAIL_PATTERNS = ("first####@protonmail", "rand######@tempmail", "name.####@yandex", "xx#####@mailfence")
