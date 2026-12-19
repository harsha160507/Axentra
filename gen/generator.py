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
    "mule_kind",                                 # ground truth: "rented" / "fresh" for mules, else None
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
GROUND_TRUTH_COLUMNS = ("is_mule", "ring_id", "archetype", "mule_kind")
MULE_KINDS = ("rented", "fresh")
RENTED_MIN_AGE_DAYS = 365          # a rented account is an ordinary customer's, open 1-5 years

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
    w = _World(cfg)
    w.assign_lookalikes()          # legit lookalikes first (B1.3)
    w.plan_rings()
    w.place_rings()
    w.make_victims()
    w.salaries()
    w.lookalike_flows()
    w.ring_flows()
    w.everyday_spend()
    w.merchant_settlements()
    return w.tables()


def write_tables(tables: dict, out_dir: Path = DATA_DIR) -> None:
    """Write each table as `<name>.parquet` into `out_dir`."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for name in TABLES:
        tables[name].to_parquet(out_dir / f"{name}.parquet", index=False)


def read_tables(in_dir: Path = DATA_DIR) -> dict:
    """Read the four parquet tables back."""
    in_dir = Path(in_dir)
    out = {name: pd.read_parquet(in_dir / f"{name}.parquet") for name in TABLES}
    for name, cols in (("accounts", ("device_ids", "ip_prefixes")), ("rings", ("evasions", "shared_traces", "txn_ids"))):
        for c in cols:
            out[name][c] = out[name][c].map(lambda x: list(x) if x is not None else [])
    return out


SUMMARY_PATH = ROOT / "results" / "p1_data_summary.md"
SAMPLE_DIR = DATA_DIR / "sample"                    # `tasks.py data --small` never overwrites the full data
SAMPLE_SUMMARY_PATH = ROOT / "results" / "p1_data_summary_small.md"


def main(scale: str = "full") -> None:
    import time
    cfg = load_config(scale)
    t0 = time.perf_counter()
    tables = generate(cfg)
    runtime = time.perf_counter() - t0
    out_dir, summary = (DATA_DIR, SUMMARY_PATH) if scale == "full" else (SAMPLE_DIR, SAMPLE_SUMMARY_PATH)
    write_tables(tables, out_dir)
    print(f"[data] {scale}: {len(tables['accounts']):,} accounts, {len(tables['transactions']):,} transactions, "
          f"{len(tables['rings'])} rings in {runtime:.0f}s -> {out_dir.relative_to(ROOT)}")
    text = data_summary(tables, cfg, runtime)
    summary.parent.mkdir(parents=True, exist_ok=True)
    summary.write_text(text, encoding="utf-8")
    print(f"[data] wrote {summary.relative_to(ROOT)}")


def _md(df: pd.DataFrame) -> str:
    cols = [str(c) for c in df.columns]
    lines = ["| " + " | ".join(cols) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    for row in df.itertuples(index=False):
        lines.append("| " + " | ".join(f"{v:,.2f}" if isinstance(v, float) else
                                       (f"{v:,}" if isinstance(v, (int, np.integer)) and not isinstance(v, bool) else str(v))
                                       for v in row) + " |")
    return "\n".join(lines)


def data_summary(tables: dict, cfg: dict, runtime_s: float) -> str:
    """Markdown report for the P1 gate: counts vs B1.1, rings per bucket/evasion, volume, baseline."""
    from eval.baseline import TOO_EASY_AUC, baseline_auc, baseline_features
    acc, tx, rings, vic = (tables[t] for t in TABLES)
    months = int(cfg["months"])
    n_acc, n_tx = len(acc), len(tx)
    full = load_config("full")
    exp_mules = "about 2,380"
    q = tx.dst_bank.eq("external")
    rows = [
        ("Bank A accounts", f"{full['banks']['A']:,}", f"{(acc.bank == 'A').sum():,}"),
        ("Bank B accounts", f"{full['banks']['B']:,}", f"{(acc.bank == 'B').sum():,}"),
        ("Accounts", "40,000", f"{n_acc:,}"),
        ("Period", "6 months", f"{months} months ({tx.ts.min():%Y-%m-%d} to {tx.ts.max():%Y-%m-%d})"),
        ("Transactions", "about 2.4M", f"{n_tx:,}"),
        ("Transactions per account per month", "about 10", f"{n_tx / n_acc / months:.2f}"),
        ("Planted rings", "264", f"{len(rings)}"),
        ("Rings of size 3-5", "130", f"{(rings.bucket == 'small').sum()}"),
        ("Rings of size 6-20", "130", f"{(rings.bucket == 'medium').sum()}"),
        ("Rings of size 50-100", "4", f"{(rings.bucket == 'large').sum()}"),
        ("Mule accounts", exp_mules, f"{int(acc.is_mule.sum()):,}"),
        ("Legitimate accounts", "about 37,600", f"{int((~acc.is_mule).sum()):,}"),
        ("Legit merchants (QR)", f"{full['merchants']['legit']:,}", f"{int((acc.type == 'merchant').sum()):,}"),
        ("Colluding / fake merchants", f"{full['merchants']['colluding']}",
         f"{tx.loc[tx.channel.eq('QR') & q, 'dst_account'].nunique()}"),
        ("ATM locations", f"{full['exits']['atm_locations']}", f"{tx.loc[tx.channel == 'ATM', 'dst_account'].nunique()}"),
        ("Crypto exchanges", f"{full['exits']['crypto_exchanges']}", f"{tx.loc[tx.channel == 'CRYPTO', 'dst_account'].nunique()}"),
        ("Crypto deposit references", "many per exchange", f"{tx.loc[tx.channel == 'CRYPTO', 'exit_ref'].nunique():,}"),
        ("Wallets", f"{full['exits']['wallets']}", f"{tx.loc[tx.channel == 'WALLET', 'dst_account'].nunique()}"),
        ("Victims", "-", f"{len(vic):,} ({int(vic.still_paying.sum()):,} still paying at the end)"),
        ("Seed", "fixed", f"{cfg['seed']}"),
    ]
    counts = pd.DataFrame(rows, columns=["Quantity", "B1.1", "Generated"])

    # rings per bucket x evasion
    ev_names = ["(none)", *EVASIONS_ORDER]
    grid = []
    for b, label in (("small", "3-5"), ("medium", "6-20"), ("large", "50-100")):
        r = rings[rings.bucket == b]
        row = {"bucket": label, "rings": len(r)}
        for e in ev_names:
            row[e] = int(r.evasions.map(lambda x: len(x) == 0).sum()) if e == "(none)" else \
                int(r.evasions.map(lambda x, e=e: e in list(x)).sum())
        row["trading_wash"] = int((r.archetype == "trading_wash").sum())
        row["held_out"] = int(r.held_out.sum())
        grid.append(row)
    tot = {"bucket": "all", **{k: sum(g[k] for g in grid) for k in grid[0] if k != "bucket"}}
    grid = pd.DataFrame(grid + [tot])
    slow = rings[rings.evasions.map(lambda x: "slow" in list(x))].slow_level.value_counts()
    arch = rings.archetype.value_counts().rename_axis("archetype").reset_index(name="rings")
    intro = rings.groupby("month_introduced").agg(rings=("ring_id", "size"), held_out=("held_out", "sum")).reset_index()
    intro["held_out"] = intro.held_out.astype(int)

    # rules
    def min_size(ev):
        r = rings[rings.evasions.map(lambda x: ev in list(x))]
        return int(r["size"].min()) if len(r) else None
    ho = rings[rings.held_out]
    rules = pd.DataFrame([
        *[(f"`{ev}` only on rings of size >= {n}", f"smallest ring with it: {min_size(ev)}",
           "PASS" if (min_size(ev) or n) >= n else "FAIL")
          for ev, n in cfg["evasions"]["min_ring_size"].items()],
        ("Held-out rings (`trading_wash`, `split_clean`) only from month 5",
         f"{len(ho)} rings, earliest month {int(ho.month_introduced.min()) if len(ho) else '-'}",
         "PASS" if (ho.month_introduced >= cfg["held_out"]["from_month"]).all() else "FAIL"),
        ("`is_mule` exactly the ring members", f"{int(acc.is_mule.sum()):,} mules = sum of ring sizes {int(rings['size'].sum()):,}",
         "PASS" if int(acc.is_mule.sum()) == int(rings["size"].sum()) else "FAIL"),
    ], columns=["Rule", "Observed", "Check"])

    # volume per month and per archetype
    mon = ((tx.ts.dt.year - tx.ts.min().year) * 12 + tx.ts.dt.month - tx.ts.min().month + 1)
    per_month = mon.value_counts().sort_index().rename_axis("month").reset_index(name="transactions")
    per_month["per account"] = (per_month.transactions / n_acc).round(2)
    side = pd.concat([tx.src_account, tx.dst_account[tx.dst_bank != "external"]], ignore_index=True)
    per_acc = side.value_counts().reindex(acc.account_id).fillna(0) / months
    by_arch = (pd.DataFrame({"archetype": np.where(acc.is_mule, "mule (all ring archetypes)", acc.archetype),
                             "n": per_acc.to_numpy()})
               .groupby("archetype").n.agg(accounts="size", median="median", mean="mean").round(1).reset_index()
               .sort_values("accounts", ascending=False))
    reg = per_acc[(acc.archetype == "regular").to_numpy()]
    share_3_15 = float(((reg >= 3) & (reg <= 15)).mean())

    # matching rule: degree, volume and channel mix, months 1-4, mules of started rings vs lookalikes
    train = tuple(cfg["split"]["train_months"])
    feats = baseline_features(tables, train).set_index("account_id")
    started = acc.ring_id.map(rings.set_index("ring_id").first_inflow_ts) < (pd.Timestamp(cfg["start_date"]) + pd.DateOffset(months=len(train)))
    grp = np.where(acc.is_mule & started.fillna(False), "mule (ring active by month 4)",
                   np.where(acc.is_mule, "mule (ring not started)", acc.archetype))
    feats["group"] = pd.Series(grp, index=acc.account_id.to_numpy()).reindex(feats.index)
    feats["exit_share"] = feats[["share_ATM", "share_CRYPTO", "share_WALLET"]].sum(axis=1)
    match = feats.groupby("group").agg(
        accounts=("in_degree", "size"), in_degree=("in_degree", "median"), out_degree=("out_degree", "median"),
        total_in=("total_in", "median"), total_out=("total_out", "median"),
        share_UPI=("share_UPI", "mean"), share_QR=("share_QR", "mean"), cash_crypto_wallet=("exit_share", "mean"),
    ).reset_index().sort_values("total_in", ascending=False)
    for c in ("in_degree", "out_degree", "total_in", "total_out"):
        match[c] = match[c].round(0).astype(int)
    for c in ("share_UPI", "share_QR", "cash_crypto_wallet"):
        match[c] = match[c].round(2)

    auc = baseline_auc(tables, months=train)
    verdict = "PASS" if auc < TOO_EASY_AUC else "FAIL (generator too easy: make lookalikes harder)"

    look = acc[acc.archetype.isin(LOOKALIKE_ARCHETYPES)].archetype.value_counts().reindex(LOOKALIKE_ARCHETYPES).fillna(0)
    look = look.astype(int).rename_axis("lookalike").reset_index(name="accounts")
    look["minimum"] = f"{cfg['lookalikes']['min_accounts']} accounts or {cfg['lookalikes']['min_entities']} entities"

    out = [
        f"# P1 data summary ({cfg['scale']} scale)",
        "",
        f"Generated by `python tasks.py data` in **{runtime_s:.0f} s** (seed {cfg['seed']}). "
        f"{n_acc:,} accounts, {n_tx:,} transactions ({n_tx / n_acc / months:.2f} per account per month), "
        f"{len(rings)} rings with {int(acc.is_mule.sum()):,} mule accounts, {len(vic):,} victims.",
        "",
        f"**Baseline AUC (months {train[0]}-{train[-1]}): {auc:.3f}** (must be < {TOO_EASY_AUC}): **{verdict}**.",
        "",
        "## Counts vs B1.1", "", _md(counts), "",
        "## Rings per size bucket and evasion", "",
        "A ring can carry several evasions, so a row's evasion counts may add to more than its rings.", "",
        _md(grid), "",
        "Slow rings by delay level: " + ", ".join(f"{k} {v}" for k, v in slow.items()) + ".", "",
        _md(arch), "",
        "Rings introduced per month (held-out rings only from month 5):", "", _md(intro), "",
        "## Evasion and held-out rules", "", _md(rules), "",
        "## Transactions per account per month", "",
        f"Overall **{n_tx / n_acc / months:.2f}** (target about {cfg['txns_per_account_month']}). "
        f"{share_3_15:.0%} of regular accounts are between 3 and 15 a month (either side of a transaction counts for "
        "internal accounts, so the per-archetype figures add up to more than the overall rate).", "",
        _md(per_month), "", _md(by_arch), "",
        "## Legit lookalikes (B1.3)", "", _md(look), "",
        "## Matching rule: degree, volume and channel mix (months 1-4)", "",
        "Medians of degree and volume (INR), mean channel shares, per group. Mules overlap the lookalikes, so the "
        "baseline below cannot separate them cleanly; only relational and behavioural signals can.", "",
        _md(match), "",
        "## Baseline (B8.4)", "",
        f"Logistic regression (standardised; log1p on degrees and volumes) on {len(feats.columns) - 2} features: "
        "in/out degree, total in/out, share of each of the 8 channels. 5-fold stratified cross-validation on "
        f"months {train[0]}-{train[-1]}. Mules of rings whose first inflow is after month {train[-1]} are left out "
        "(no one can detect a ring before it exists; including them would flatter the check).", "",
        f"- ROC AUC: **{auc:.3f}**; threshold {TOO_EASY_AUC}: **{verdict}**",
        "",
    ]
    return "\n".join(out)


# --------------------------------------------------------------------------------------------
# Building blocks (phase 1)
# --------------------------------------------------------------------------------------------

DAY = 86_400
HOUR = 3_600
FULL_ACCOUNTS = 40_000          # lookalike plan below is written for the full scale
SLOW_LEVELS = ("days", "weeks", "months")
OPEN_DATE_DROP_ALLOWANCE = 1.026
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
        self.kind = np.full(N, None, dtype=object)        # mules: "rented" or "fresh" (ground truth)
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
            w = np.exp(-(sizes - lo) / 20.0) if bucket == "medium" else np.ones(len(sizes))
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
            # in account-id order, like the attacker's rebuild, so a ring's pairs can be named from the tables
            members = np.sort(np.array([self.take(1, b)[0] for b in plan], dtype=np.int64))
            s["members"] = members
            self.ring_of[members] = s["index"]
            self.arch[members] = s["archetype"]
            self.atype[members] = "individual"
            if s["archetype"] == "trading_wash":
                self.atype[members[: max(1, k // 5)]] = "business"
            # rented: an ordinary customer's existing account (honest open date, income, KYC);
            # fresh: opened for the ring (cohorts, young, shared phones)
            rented = rng.random(k) < float(self.cfg.get("rented_share", 0.5))
            if "split_shared" in evs:                  # every pair keeps a fresh member for the shared traces
                for j in range(0, k, 2):
                    if rented[j:j + 2].all():
                        rented[j] = False
            self.kind[members] = np.where(rented, "rented", "fresh")
            fresh = members[~rented]
            self.income[fresh] = rng.choice([1, 2, 3, 4, 5], size=len(fresh), p=mule_income)
            self.kyc[fresh] = rng.random(len(fresh)) < 0.95
            self.open_s[members[rented]] = -rng.integers(RENTED_MIN_AGE_DAYS * DAY, 5 * 365 * DAY, size=int(rented.sum()))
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
        fresh = self.kind[m] == "fresh"                    # rented members: no cohort, no rare email
        split = bool(set(evs) & {"split_shared", "split_clean"})
        traces = set(s["shared_traces"]) if "split_shared" in evs else set()
        if not split:
            if rng.random() < 0.7:
                self._cohort(m[fresh & (rng.random(len(m)) < 0.75)], s["first_inflow_s"])
            n_op = max(1, len(m) // 6)
            ops = [(f"D{d}", self.ip_pool[rng.integers(0, len(self.ip_pool))]) for d in _hex(rng, n_op)]
            for i, fr in zip(m, fresh):
                if rng.random() < (0.6 if fr else 0.2):    # a rented account is on the operator phone less often
                    d, ip = ops[int(rng.integers(0, n_op))]
                    self._share_device(np.array([i]), d, ip)
            if rng.random() < 0.5:
                self.email[m[fresh & (rng.random(len(m)) < 0.5)]] = str(rng.choice(RARE_EMAIL_PATTERNS))
            return
        nets = self.networks(s)
        if "onboarding" in traces:
            self._cohort(m[fresh], s["first_inflow_s"])
        if "devices" in traces:
            d = f"D{_hex(rng, 1)[0]}"
            ip = self.ip_pool[rng.integers(0, len(self.ip_pool))]
            for net in nets:                               # one (fresh) member of every pair on the operator phone
                self._share_device(np.array([operator_member(net, self.kind)]), d, ip)
        for net in nets:                                   # each pair always shares its own phone
            if len(net) == 2 and rng.random() < 0.7:
                self._share_device(net)
        if "split_clean" in evs:                           # nothing left in common across pairs
            separate_pairs(nets, self.devices, self.ips, self.email, self.ip_pool, rng)


    # ---- victims ----------------------------------------------------------------------------

    def make_victims(self) -> None:
        """Victims pay a ring on a fixed schedule (equal amounts, equal spacing), so the attacker
        can rebuild the same payments under a new ring structure."""
        rng, rows, vid = self.rng, [], 0
        for s in self.rings:
            k = s["size"]
            first, end = s["first_inflow_s"], s["end_s"]
            n_v = max(2, int(round(k * rng.uniform(1.2, 2.5))))
            lockstep = "timing" in s["shared_traces"]
            pulses = first + rng.integers(0, max(1, (end - first) // 2), size=3)
            ring_interval = int(rng.integers(3, 15)) * DAY + int(rng.integers(0, DAY))
            for j in range(n_v):
                if j == 0:
                    t0 = first
                elif lockstep:
                    t0 = int(pulses[rng.integers(0, 3)] + rng.integers(0, 1800))
                else:
                    t0 = int(first + rng.integers(0, max(1, int((end - first) * 0.6))))
                interval = ring_interval if lockstep else int(rng.integers(3, 15)) * DAY + int(rng.integers(0, DAY))
                planned = int(rng.integers(1, 9))
                per = float(np.clip(round(rng.lognormal(np.log(15_000), 0.9), -2), 1_000, 300_000))
                made = sum(1 for q in range(planned) if t0 + q * interval < end)
                made = max(made, 1)
                rows.append({"victim_id": f"V{vid:06d}", "ring_id": s["ring_id"], "first_s": t0,
                             "interval_s": interval, "n_payments": made, "amount_per_payment": per,
                             "total_amount": per * made,
                             "still_paying": bool(planned > made and end >= self.T)})
                vid += 1
        v = pd.DataFrame(rows)
        v["last_s"] = v.first_s + (v.n_payments - 1) * v.interval_s
        self.victims = v


    # ---- background activity ---------------------------------------------------------------

    def events(self, idx, rate) -> tuple[np.ndarray, np.ndarray]:
        """Poisson(`rate` per month) event times for each account in `idx`, after it was opened."""
        rng = self.rng
        idx = np.asarray(idx, dtype=np.int64)
        rate = np.broadcast_to(np.asarray(rate, dtype=float), idx.shape)
        acc, ts = [], []
        for m in range(self.months):
            a0, a1 = int(self.mb[m]), int(self.mb[m + 1])
            lo = np.maximum(a0, self.open_s[idx] + DAY)
            frac = np.clip((a1 - lo) / (a1 - a0), 0, 1)
            n = rng.poisson(rate * frac)
            rep = np.repeat(np.arange(len(idx)), n)
            if len(rep) == 0:
                continue
            lo_r = lo[rep]
            day0 = lo_r + (rng.random(len(rep)) * (a1 - lo_r)).astype(np.int64)
            t = day0 // DAY * DAY + _diurnal_seconds(rng, len(rep))
            acc.append(idx[rep])
            ts.append(np.clip(t, lo_r, a1 - 1))
        if not acc:
            return np.array([], dtype=np.int64), np.array([], dtype=np.int64)
        return np.concatenate(acc), np.concatenate(ts)

    def monthly(self, idx, day_lo=1, day_hi=3, hour_lo=9, hour_hi=13) -> tuple[np.ndarray, np.ndarray]:
        """One event per account per month on a fixed-ish day (salary, rent), after opening."""
        rng = self.rng
        idx = np.asarray(idx, dtype=np.int64)
        acc, ts = [], []
        for m in range(self.months):
            t = (self.mb[m] + rng.integers(day_lo - 1, day_hi, size=len(idx)) * DAY
                 + rng.integers(hour_lo * HOUR, hour_hi * HOUR, size=len(idx)))
            ok = t > self.open_s[idx] + DAY
            acc.append(idx[ok])
            ts.append(t[ok])
        return np.concatenate(acc), np.concatenate(ts)

    def individuals(self) -> np.ndarray:
        return np.flatnonzero(self.atype == "individual")

    def honest_individuals(self) -> np.ndarray:
        return np.flatnonzero((self.atype == "individual") & (self.ring_of < 0))

    def monthly_income(self, idx) -> np.ndarray:
        med = np.array([0, 12_000, 25_000, 45_000, 80_000, 150_000], dtype=float)
        return med[self.income[idx]]

    def salaries(self) -> None:
        """Payroll employers pay their staff on the same days (an innocent lockstep); others are paid
        by outside employers or live on small UPI receipts."""
        rng, tx = self.rng, self.tx
        # staff come from regular customers, rented mule accounts included (they are ordinary
        # people's accounts); fresh mule accounts are opened for the ring and are nobody's staff
        ind_all = self.individuals()
        free = ind_all[((self.ring_of[ind_all] < 0) & (self.arch[ind_all] == "regular"))
                       | (self.kind[ind_all] == "rented")]
        free = rng.permutation(free)
        self.employee_of = np.full(self.N, -1, dtype=np.int64)
        pos = 0
        self.staff = []
        for e in self.employers:
            n = int(rng.integers(8, 26))
            staff = free[pos:pos + n]
            pos += n
            self.employee_of[staff] = e
            # salary-account drive: half the staff opened together at one branch through one agent
            drive = staff[(rng.random(len(staff)) < 0.5) & (self.kind[staff] != "rented")]   # rented stay old
            day = -int(rng.integers(30, 900)) * DAY
            for b in BANKS:
                sel = drive[self.bank[drive] == b]
                if len(sel):
                    br = int(rng.integers(0, self.branches[b]))
                    self.branch[sel] = f"{b}-BR{br:03d}"
                    self.agent[sel] = f"{b}-AG{br:03d}0"
                    self.open_s[sel] = day + rng.integers(0, 2 * DAY, size=len(sel))
            self.staff.append(staff)

        ind = self.individuals()
        ind = ind[self.arch[ind] != "slow_saver"]
        mule = self.kind[ind] == "fresh"               # rented accounts keep the honest income mix
        u = rng.random(len(ind))
        employee = self.employee_of[ind] >= 0
        outside = ~employee & np.where(mule, u < 0.45, u < 0.6)
        selfemp = ~employee & ~outside & np.where(mule, u < 0.65, u < 0.85)

        # staff salaries: same day for one employer, NEFT
        a, t = self.monthly(ind[employee], 1, 2, 10, 12)
        amt = self.monthly_income(a) * rng.lognormal(0, 0.15, len(a))
        tx.emit(self.ids[self.employee_of[a]], self.ids[a], t, np.round(amt, 0), "NEFT", "bank_transfer", self.ids[a])
        # outside employers
        a, t = self.monthly(ind[outside], 1, 5, 9, 18)
        amt = self.monthly_income(a) * rng.lognormal(0, 0.2, len(a))
        tx.emit(rng.choice(self.ext_employers, len(a)), self.ids[a], t, np.round(amt, 0), "NEFT")
        # self-employed: several small receipts from outside people
        a, t = self.events(ind[selfemp], 4.0)
        amt = self.monthly_income(a) / 4 * rng.lognormal(0, 0.6, len(a))
        tx.emit(rng.choice(self.ext_people, len(a)), self.ids[a], t, np.round(amt, 0),
                _upi_or_imps(amt, rng))

        # employers: revenue in from clients, salaries out (above), vendors out
        payroll = np.array([self.monthly_income(st).sum() for st in self.staff])
        for e, pay in zip(self.employers, payroll):
            a, t = self.events(np.full(int(rng.integers(2, 7)), e), 1.0)
            if len(a):
                amt = pay * 1.15 / max(1, len(a) / self.months) * rng.lognormal(0, 0.3, len(a))
                tx.emit(rng.choice(self.ext_clients, len(a)), self.ids[a], t, np.round(amt, 0), "NEFT")
            a, t = self.events(np.array([e]), 4.0)
            amt = pay * 0.1 * rng.lognormal(0, 0.5, len(a))
            dst = rng.choice(self.ext_suppliers, len(a))
            tx.emit(self.ids[a], dst, t, np.round(amt, 0), "NEFT", "bank_transfer", dst)


    def _transfer(self, a, dst_ids, t, amt) -> None:
        """Internal or outside bank transfer from accounts `a` (indices) to ids `dst_ids`."""
        amt = np.round(np.asarray(amt, dtype=float), 0)
        self.tx.emit(self.ids[a], dst_ids, t, amt, _upi_or_imps(amt, self.rng), "bank_transfer", dst_ids)

    def _cash(self, a, t, amt) -> None:
        atm = self.atms[self.home_atm[a, self.rng.integers(0, 2, len(a))]]
        self.tx.emit(self.ids[a], atm, t, np.maximum(500, np.round(np.asarray(amt) / 500) * 500), "ATM", "cash", atm)

    def lookalike_flows(self) -> None:
        rng, tx = self.rng, self.tx
        honest = self.honest_individuals()

        # households: members chip in to the shared pot; the pot pays rent, cash and bills
        for hh in self.households:
            pot, rest = hh[0], hh[1:]
            a, t = self.events(rest, 2.0)
            self._transfer(a, np.full(len(a), self.ids[pot], dtype=object), t, rng.uniform(3_000, 20_000, len(a)))
            a, t = self.monthly(np.array([pot]), 3, 6, 9, 20)
            rent = self.ext_people[rng.integers(0, len(self.ext_people))]
            self._transfer(a, np.full(len(a), rent, dtype=object), t, rng.uniform(8_000, 25_000, len(a)))
            a, t = self.events(np.array([pot]), 3.0)
            self._cash(a, t, rng.uniform(2_000, 15_000, len(a)))

        # device sharing: the people on one phone pay each other now and then
        for g in self.device_groups:
            a, t = self.events(g, 1.5)
            dst = self.ids[g[rng.integers(0, len(g), len(a))]]
            keep = dst != self.ids[a]
            self._transfer(a[keep], dst[keep], t[keep], rng.lognormal(np.log(2_500), 0.8, keep.sum()))

        # aggregators: many small customer payments in, next-day settlements to client merchants
        for agg, clients in zip(self.aggregators, self.agg_clients):
            a, t = self.events(np.array([agg]), float(rng.integers(80, 180)))
            n = len(a)
            amt = np.round(rng.lognormal(np.log(900), 0.8, n), 0)
            internal = rng.random(n) < 0.6
            src = np.where(internal, self.ids[honest[rng.integers(0, len(honest), n)]],
                           self.ext_people[rng.integers(0, len(self.ext_people), n)])
            tx.emit(src, self.ids[a], t, amt, np.where(rng.random(n) < 0.7, "UPI", "QR").astype(object),
                    np.where(internal, "merchant_qr", None), np.where(internal, self.ids[a], None))
            merch = clients[rng.integers(0, len(clients), n)]
            day = t // DAY
            g = pd.DataFrame({"m": merch, "day": day, "amt": amt}).groupby(["m", "day"], sort=True).amt.sum().reset_index()
            st = g.day.to_numpy() * DAY + DAY + rng.integers(10 * HOUR, 15 * HOUR, len(g))
            ok = st < self.T
            dst = self.ids[g.m.to_numpy()[ok]]
            tx.emit(np.full(ok.sum(), self.ids[agg], dtype=object), dst, st[ok],
                    np.round(g.amt.to_numpy()[ok] * 0.985, 2),
                    np.where(g.amt.to_numpy()[ok] > 100_000, "NEFT", "IMPS").astype(object), "bank_transfer", dst)

        # slow savers: a lump or two in each month, out over the following weeks in cash, wallet,
        # transfers and (for some) crypto
        for sv, sources in zip(self.savers, self.saver_sources):
            a, t = self.events(np.array([sv]), 1.0 + min(len(sources), 4) * 0.4)
            if len(a) == 0:
                continue
            lump = np.round(rng.lognormal(np.log(45_000), 0.7, len(a)), -2)
            tx.emit(sources[rng.integers(0, len(sources), len(a))], self.ids[a], t, lump, _upi_or_imps(lump, rng))
            for tt, L in zip(t, lump):
                n_out = int(rng.integers(3, 8))
                when = tt + np.sort(rng.integers(2 * DAY, 40 * DAY, n_out))
                share = np.maximum(rng.dirichlet(np.ones(n_out)) * L * rng.uniform(0.85, 1.0), 1.0)   # >= Rs 1
                kinds = rng.choice(["cash", "wallet", "transfer", "crypto"], n_out, p=[0.4, 0.2, 0.25, 0.15])
                if not self.crypto_user[sv]:
                    kinds[kinds == "crypto"] = "transfer"
                for kd, w_, amt in zip(kinds, when, share):
                    if w_ >= self.T:
                        continue
                    if kd == "cash":
                        self._cash(np.array([sv]), np.array([w_]), np.array([amt]))
                    elif kd == "wallet":
                        tx.emit(self.ids[[sv]], self.wallet_id[sv].split("-")[0], np.array([w_]), np.array([round(amt, 0)]),
                                "WALLET", "wallet", self.wallet_id[sv])
                    elif kd == "crypto":
                        tx.emit(self.ids[[sv]], self.crypto_ref[sv].split("-")[0], np.array([w_]),
                                np.array([round(amt, 0)]), "CRYPTO", "crypto", self.crypto_ref[sv])
                    else:
                        d = np.array([sources[rng.integers(0, len(sources))] if rng.random() < 0.5
                                      else self.ext_people[rng.integers(0, len(self.ext_people))]], dtype=object)
                        self._transfer(np.array([sv]), d, np.array([w_]), np.array([amt]))

        # small businesses: client receipts in; suppliers weekly, wages monthly, petty cash out
        for b in self.small_biz:
            a, t = self.events(np.array([b]), float(rng.integers(15, 40)))
            n = len(a)
            if n == 0:
                continue
            amt = np.round(rng.lognormal(np.log(4_000), 1.0, n), 0)
            internal = rng.random(n) < 0.5
            src = np.where(internal, self.ids[honest[rng.integers(0, len(honest), n)]],
                           self.ext_clients[rng.integers(0, len(self.ext_clients), n)])
            tx.emit(src, self.ids[a], t, amt, _upi_or_imps(amt, rng),
                    np.where(internal, "bank_transfer", None), np.where(internal, self.ids[a], None))
            sup = np.concatenate([rng.choice(self.ext_suppliers, int(rng.integers(2, 5))),
                                  self.ids[rng.choice(np.concatenate([self.merchants, self.small_biz]), int(rng.integers(1, 3)))]])
            week = t // (7 * DAY)
            g = pd.DataFrame({"w": week, "amt": amt}).groupby("w").amt.sum()
            for wk, tot in g.items():
                for _ in range(int(rng.integers(1, 3))):
                    ts_ = int(wk * 7 * DAY + 7 * DAY + rng.integers(9 * HOUR, 18 * HOUR))
                    if ts_ < self.T:
                        d = np.array([sup[rng.integers(0, len(sup))]], dtype=object)
                        self._transfer(np.array([b]), d, np.array([ts_]), np.array([tot * rng.uniform(0.25, 0.4)]))
            workers = honest[rng.integers(0, len(honest), int(rng.integers(2, 6)))]
            per = amt.sum() / self.months * 0.2 / len(workers)
            for wkr in workers:
                a2, t2 = self.monthly(np.array([b]), 1, 7, 10, 19)
                self._transfer(a2, np.full(len(a2), self.ids[wkr], dtype=object), t2, np.full(len(a2), per))
            a3, t3 = self.events(np.array([b]), 2.0)
            self._cash(a3, t3, amt.sum() / self.months * 0.04 * rng.lognormal(0, 0.3, len(a3)))

        # merchant cliques: wholesalers in a dense circle paying each other
        for cl in self.cliques:
            a, t = self.events(cl, 5.0)
            dst = cl[rng.integers(0, len(cl), len(a))]
            keep = dst != a
            amt = np.round(rng.lognormal(np.log(15_000), 0.8, keep.sum()), 0)
            d = self.ids[dst[keep]]
            tx.emit(self.ids[a[keep]], d, t[keep], amt, np.where(amt > 50_000, "NEFT", "IMPS").astype(object),
                    "bank_transfer", d)


    def ring_flows(self) -> None:
        by_ring = {rid: g for rid, g in self.victims.groupby("ring_id", sort=True)}
        for s in self.rings:
            ring_flow(self, s, self.ids[s["members"]], by_ring[s["ring_id"]], self.rng, self.tx)

    def everyday_spend(self) -> None:
        """Shops, cards, friends, cash, bills, wallets, crypto. Sized so the whole world averages
        `txns_per_account_month` (most people 3-15 a month; merchants and payroll many more)."""
        rng, cfg = self.rng, self.cfg
        ind = self.individuals()
        n = len(ind)
        base = rng.gamma(2.0, 1.0, n) * (0.6 + 0.15 * self.income[ind])
        base[self.kind[ind] == "fresh"] *= 0.8          # fresh accounts spend less; rented ones as honest
        base[self.arch[ind] == "slow_saver"] *= 0.5
        active = np.zeros(n)
        for m in range(self.months):
            a0, a1 = self.mb[m], self.mb[m + 1]
            lo = np.maximum(a0, self.open_s[ind] + DAY)
            active += np.clip((a1 - lo) / (a1 - a0), 0, 1)
        # about 2.5% of drawn honest payments touch an account before it opened and are dropped
        # when the tables are assembled; draw that much more so the kept volume hits the target
        target = self.N * self.months * float(cfg["txns_per_account_month"]) * OPEN_DATE_DROP_ALLOWANCE
        weeks = self.T / (7 * DAY)
        reserve = len(self.merchants) * weeks * 1.9          # merchant settlements added afterwards
        left = max(0.0, target - self.tx.count() - reserve)
        lam = base * left / max(1e-9, (base * active).sum())
        a_pos, t = self.events(np.arange(n), lam)
        a = ind[a_pos]
        m = len(a)
        kinds = np.array(["qr", "card", "p2p", "atm", "bill", "wallet", "crypto", "ext"], dtype=object)
        k = rng.choice(kinds, m, p=[0.30, 0.12, 0.22, 0.12, 0.10, 0.07, 0.03, 0.04])
        k[(k == "wallet") & ~self.wallet_user[a]] = "qr"
        k[(k == "crypto") & ~self.crypto_user[a]] = "p2p"
        per = self.monthly_income(a) * 0.8 / np.maximum(lam[a_pos], 1.0)
        amt = per * rng.lognormal(-0.3, 0.8, m)
        amt = np.where(np.isin(k, ["qr", "card"]), amt * 0.5, amt)
        amt = np.clip(np.round(amt, 0), 10, 400_000)

        # favourite shops (repeat customers, mostly retail) and friends
        n_ret = len(self.merch_retail)
        fav = np.where(rng.random((self.N, 3)) < 0.6,
                       self.merch_retail[rng.integers(0, n_ret, (self.N, 3))],
                       self.merchants[rng.integers(0, len(self.merchants), (self.N, 3))])
        # friends: anyone (mules have friends too), but a mule never pays another mule, so ring
        # members only ever pay each other through the planted ring flow
        honest = self.honest_individuals()
        friends = ind[rng.integers(0, n, (self.N, 3))]
        bad = (self.ring_of[:, None] >= 0) & (self.ring_of[friends] >= 0)
        friends[bad] = honest[rng.integers(0, len(honest), bad.sum())]
        slot = rng.integers(0, 3, m)

        dst = np.empty(m, dtype=object)
        ch = np.empty(m, dtype=object)
        et = np.empty(m, dtype=object)
        ref = np.empty(m, dtype=object)
        sel = k == "qr"
        shop = np.where(rng.random(m) < 0.7, fav[a, slot], self.merchants[rng.integers(0, len(self.merchants), m)])
        dst[sel] = self.ids[shop[sel]]
        fake = sel & (rng.random(m) < 0.02)                  # fake shops take a few honest payments too
        dst[fake] = self.colluding[rng.integers(0, len(self.colluding), fake.sum())]
        ch[sel], et[sel] = "QR", "merchant_qr"
        ref[sel] = dst[sel]
        sel = k == "card"
        dst[sel] = self.ids[np.where(rng.random(sel.sum()) < 0.5, fav[a[sel], slot[sel]],
                                     self.merchants[rng.integers(0, len(self.merchants), sel.sum())])]
        ch[sel], et[sel] = "CARD", "merchant_qr"
        ref[sel] = dst[sel]
        sel = k == "p2p"
        fr = friends[a[sel], slot[sel]]
        fr = np.where(fr == a[sel], honest[rng.integers(0, len(honest), sel.sum())], fr)
        dst[sel] = self.ids[fr]
        ch[sel], et[sel] = _upi_or_imps(amt[sel], rng), "bank_transfer"
        ref[sel] = dst[sel]
        sel = k == "atm"
        amt[sel] = np.maximum(500, np.round(amt[sel] * 3 / 500) * 500)
        dst[sel] = self.atms[self.home_atm[a[sel], rng.integers(0, 2, sel.sum())]]
        ch[sel], et[sel] = "ATM", "cash"
        ref[sel] = dst[sel]
        sel = k == "bill"
        dst[sel] = self.billers[rng.integers(0, len(self.billers), sel.sum())]
        ch[sel], et[sel] = np.where(rng.random(sel.sum()) < 0.7, "UPI", "NEFT"), "bank_transfer"
        ref[sel] = dst[sel]
        sel = k == "wallet"
        ref[sel] = self.wallet_id[a[sel]]
        dst[sel] = np.array([r.split("-")[0] for r in ref[sel]], dtype=object)
        ch[sel], et[sel] = "WALLET", "wallet"
        sel = k == "crypto"
        ref[sel] = self.crypto_ref[a[sel]]
        dst[sel] = np.array([r.split("-")[0] for r in ref[sel]], dtype=object)
        ch[sel], et[sel] = "CRYPTO", "crypto"
        sel = k == "ext"
        dst[sel] = self.ext_people[rng.integers(0, len(self.ext_people), sel.sum())]
        ch[sel], et[sel] = "IMPS", "bank_transfer"
        ref[sel] = dst[sel]
        self.tx.emit(self.ids[a], dst, t, amt, ch, et, ref)

    def merchant_settlements(self) -> None:
        """Each week a shop pays its suppliers and moves part of the takings to its owner."""
        rng = self.rng
        df = self.tx.frame()
        is_m = np.zeros(self.N, dtype=bool)
        is_m[self.merchants] = True
        dst_idx = df.dst.map(self.idx)
        ok = dst_idx.notna().to_numpy().copy()
        ok[ok] = is_m[dst_idx[ok].astype(np.int64).to_numpy()]
        g = pd.DataFrame({"m": dst_idx[ok].astype(np.int64).to_numpy(), "w": df.ts.to_numpy()[ok] // (7 * DAY),
                          "amt": df.amount.to_numpy()[ok]}).groupby(["m", "w"], sort=True).amt.sum().reset_index()
        m, w, tot = g.m.to_numpy(), g.w.to_numpy(), g.amt.to_numpy()
        t = w * 7 * DAY + 7 * DAY + rng.integers(10 * HOUR, 19 * HOUR, len(g))
        keep = t < self.T
        sup = self.ext_suppliers[(m * 7919) % len(self.ext_suppliers)]       # each shop has its own supplier
        self.tx.emit(self.ids[m[keep]], sup[keep], t[keep], np.round(tot[keep] * rng.uniform(0.5, 0.7, keep.sum()), 0),
                     "NEFT", "bank_transfer", sup[keep])
        owner = self.ext_people[(m * 104729) % len(self.ext_people)]
        t2 = t + rng.integers(HOUR, 6 * HOUR, len(g))
        keep = t2 < self.T
        amt = np.round(tot[keep] * rng.uniform(0.15, 0.3, keep.sum()), 0)
        self.tx.emit(self.ids[m[keep]], owner[keep], t2[keep], amt, _upi_or_imps(amt, rng), "bank_transfer", owner[keep])


    # ---- tables ---------------------------------------------------------------------------------

    def transactions(self) -> pd.DataFrame:
        df = self.tx.frame()
        df = df[(df.ts >= 0) & (df.ts < self.T)]
        # never move money through an account before it was opened
        for col in ("src", "dst"):
            i = df[col].map(self.idx)
            known = i.notna()
            opened = np.full(len(df), -10 ** 12, dtype=np.int64)
            opened[known.to_numpy()] = self.open_s[i[known].astype(np.int64).to_numpy()]
            df = df[df.ts.to_numpy() >= opened]
        df = df.sort_values(["ts", "src", "dst", "amount"], kind="mergesort").reset_index(drop=True)
        return _finish_transactions(df, self.ids, self.bank, self.devices, self.ips, self.rng, self.start)

    def tables(self) -> dict:
        tx = self.transactions()
        start = self.start
        acc = pd.DataFrame({
            "account_id": self.ids, "bank": self.bank,
            "open_date": (start + pd.to_timedelta(self.open_s // DAY * DAY, unit="s")).astype("datetime64[ns]"),
            "branch_id": self.branch, "onboarding_agent_id": self.agent, "type": self.atype,
            "income_band": self.income.astype(np.int64), "kyc_verified": self.kyc,
            "device_ids": pd.Series(self.devices, dtype=object), "ip_prefixes": pd.Series(self.ips, dtype=object),
            "phone_hash": self.phone, "email_pattern": self.email,
        })
        acc["pre_period_in"], acc["pre_period_out"] = self.pre_period(tx)
        acc["is_mule"] = self.ring_of >= 0
        acc["ring_id"] = pd.Series([self.rings[r]["ring_id"] if r >= 0 else None for r in self.ring_of], dtype=object)
        acc["archetype"] = self.arch
        acc["mule_kind"] = pd.Series(self.kind, dtype=object)

        ring_txns = tx[tx.ring >= 0].groupby("ring").txn_id.apply(list)
        rings = pd.DataFrame([{
            "ring_id": s["ring_id"], "size": s["size"], "archetype": s["archetype"],
            "evasions": list(s["evasions"]),
            "first_inflow_ts": start + pd.Timedelta(seconds=s["first_inflow_s"]),
            "month_introduced": s["month_introduced"], "held_out": s["held_out"],
            "bucket": s["bucket"], "slow_level": s["slow_level"], "shared_traces": list(s["shared_traces"]),
            "last_active_ts": start + pd.Timedelta(seconds=s["end_s"] - 1),
            "txn_ids": list(ring_txns.get(s["index"], [])),
        } for s in self.rings])
        rings["first_inflow_ts"] = rings.first_inflow_ts.astype("datetime64[ns]")
        rings["last_active_ts"] = rings.last_active_ts.astype("datetime64[ns]")

        v = self.victims
        victims = pd.DataFrame({
            "victim_id": v.victim_id, "ring_id": v.ring_id,
            "first_payment_ts": (start + pd.to_timedelta(v.first_s, unit="s")).astype("datetime64[ns]"),
            "last_payment_ts": (start + pd.to_timedelta(v.last_s, unit="s")).astype("datetime64[ns]"),
            "n_payments": v.n_payments.astype(np.int64), "total_amount": v.total_amount.astype(float),
            "amount_per_payment": v.amount_per_payment.astype(float),
            "interval_days": v.interval_s / DAY, "still_paying": v.still_paying.astype(bool),
        })
        return {"accounts": acc, "transactions": tx.drop(columns="ring"), "rings": rings, "victims": victims}

    def pre_period(self, tx: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
        """Synthetic 6-month pre-period (B1.5): average monthly in/out, taken from the account's
        ordinary (non-ring) activity in months 1-2 with a little noise, scaled by how long the
        account was open before month 1."""
        rng = self.rng
        m2 = int(self.mb[min(2, self.months)])
        base = tx[(tx.ring < 0) & (tx.ts < self.start + pd.Timedelta(seconds=m2))]
        out_ = base.groupby("src_account").amount.sum().reindex(self.ids).fillna(0).to_numpy()
        in_ = base.groupby("dst_account").amount.sum().reindex(self.ids).fillna(0).to_numpy()
        open_frac = np.clip(-self.open_s / (182 * DAY), 0, 1)
        months = m2 / (self.mb[1] - self.mb[0])
        noise = rng.lognormal(0, 0.1, (2, self.N))
        return (np.round(in_ / months * open_frac * noise[0], 2), np.round(out_ / months * open_frac * noise[1], 2))


def _finish_transactions(df: pd.DataFrame, ids, bank, devices, ips, rng, start, id_offset: int = 0) -> pd.DataFrame:
    """Add txn ids, banks and the paying device / IP prefix (internal payers only)."""
    bank_of = pd.Series(bank, index=ids)
    pos = pd.Series(np.arange(len(ids)), index=ids)
    n = len(df)
    src_i = df.src.map(pos)
    internal = src_i.notna().to_numpy()
    si = src_i[internal].astype(np.int64).to_numpy()
    first = rng.random(n) < 0.9
    dev = np.full(n, None, dtype=object)
    ip = np.full(n, None, dtype=object)
    d0 = np.array([d[0] for d in devices], dtype=object)
    d1 = np.array([d[-1] for d in devices], dtype=object)
    i0 = np.array([x[0] for x in ips], dtype=object)
    i1 = np.array([x[-1] for x in ips], dtype=object)
    dev[internal] = np.where(first[internal], d0[si], d1[si])
    ip[internal] = np.where(first[internal], i0[si], i1[si])
    out = pd.DataFrame({
        "txn_id": [f"T{i:08d}" for i in range(id_offset, id_offset + n)],
        "ts": (start + pd.to_timedelta(df.ts.to_numpy(), unit="s")).astype("datetime64[ns]"),
        "src_account": df.src.to_numpy(), "dst_account": df.dst.to_numpy(),
        "src_bank": df.src.map(bank_of).fillna("external").to_numpy(),
        "dst_bank": df.dst.map(bank_of).fillna("external").to_numpy(),
        "amount": df.amount.to_numpy(dtype=float), "channel": df.channel.to_numpy(),
        "exit_type": df.exit_type.to_numpy(), "exit_ref": df.exit_ref.to_numpy(),
        "device_id": dev, "ip_prefix": ip, "ring": df.ring.to_numpy(dtype=np.int64),
    })
    out.loc[~internal, "exit_type"] = None              # only outflows from a bank account are exits
    out.loc[~internal, "exit_ref"] = None
    return out


EVASIONS_ORDER = ("split_shared", "split_clean", "two_banks", "multi_exit", "slow")
RARE_EMAIL_PATTERNS = ("first####@protonmail", "rand######@tempmail", "name.####@yandex", "xx#####@mailfence")


def common_email(rng: np.random.Generator) -> str:
    """An everyday email pattern, drawn like a regular customer's."""
    w = 1.0 / np.arange(1, len(EMAIL_PATTERNS) + 1)
    return str(rng.choice(np.array(EMAIL_PATTERNS, dtype=object), p=w / w.sum()))


def separate_pairs(nets, devices: list, ips: list, email: np.ndarray, ip_pool, rng: np.random.Generator) -> None:
    """split_clean: no device, IP prefix or rare email pattern is shared across a ring's pairs (B1.4).

    Walks the pairs in order; a value a pair shares with an earlier pair is replaced by a fresh one
    (a new phone, another ISP prefix from `ip_pool`, an everyday email pattern). Sharing inside a
    pair stays. `nets` hold positions into `devices`, `ips` and `email`, which change in place."""
    used_dev: set = set()
    used_ip: set = set()
    used_mail: set = set()
    for net in nets:
        new_dev: dict = {}
        new_ip: dict = {}
        for j in net:
            devs = [new_dev.setdefault(d, f"D{_hex(rng, 1)[0]}") if d in used_dev else d for d in devices[j]]
            row = []
            for x in ips[j]:
                if x in used_ip:
                    if x not in new_ip:
                        y = ip_pool[int(rng.integers(0, len(ip_pool)))]
                        while y in used_ip:
                            y = ip_pool[int(rng.integers(0, len(ip_pool)))]
                        new_ip[x] = y
                    x = new_ip[x]
                row.append(x)
            devices[j] = list(dict.fromkeys(devs))
            ips[j] = list(dict.fromkeys(row))
            if email[j] in RARE_EMAIL_PATTERNS and email[j] in used_mail:
                email[j] = common_email(rng)
        for j in net:
            used_dev.update(devices[j])
            used_ip.update(ips[j])
            if email[j] in RARE_EMAIL_PATTERNS:
                used_mail.add(email[j])


# --------------------------------------------------------------------------------------------
# Ring money flow (shared by the generator and the attacker)
# --------------------------------------------------------------------------------------------

_DELAY_RANGES = {"days": (1 * DAY, 7 * DAY), "weeks": (7 * DAY, 28 * DAY), "months": (28 * DAY, 75 * DAY)}
EXIT_KINDS = ("bank_transfer", "cash", "crypto", "merchant_qr", "wallet")


def operator_member(net, kind) -> int:
    """The pair member that carries a split_shared ring's operator phone: its first fresh member
    (the generator makes sure every split_shared pair has one), else its first member."""
    for j in net:
        if kind[j] == "fresh":
            return int(j)
    return int(net[0])


def ring_networks(members, evasions) -> list:
    """Split rings are cut into networks of two consecutive members; others form one network."""
    if set(evasions) & {"split_shared", "split_clean"}:
        return [members[j:j + 2] for j in range(0, len(members), 2)]
    return [members]


def ring_flow(env, spec: dict, member_ids, victims: pd.DataFrame, rng: np.random.Generator, tx: _Tx) -> None:
    """Emit one ring's money flow: victim payments in, forwarding along the ring's pattern, exits out.

    `env` needs T, atms, exchanges, wallets, colluding. `spec` needs index, archetype, evasions,
    slow_level, shared_traces. `victims` are this ring's victims (fixed schedules)."""
    T, ri = int(env.T), int(spec["index"])
    evs, arch = set(spec["evasions"]), spec["archetype"]
    traces = set(spec.get("shared_traces") or [])
    members = list(member_ids)
    k = len(members)
    split = bool(evs & {"split_shared", "split_clean"})
    nets = ring_networks(members, evs)
    out: dict[str, list] = {c: [] for c in ("src", "dst", "ts", "amount", "channel", "exit_type", "exit_ref")}

    def put(src, dst, ts, amount, channel, exit_type, exit_ref):
        if ts < T and amount >= 1:
            out["src"].append(src); out["dst"].append(dst); out["ts"].append(int(ts))
            out["amount"].append(round(float(amount), 2)); out["channel"].append(channel)
            out["exit_type"].append(exit_type); out["exit_ref"].append(exit_ref)

    # exits: one main kind (+ sometimes a second) or, under multi_exit, QR + cash + crypto + wallet
    if "multi_exit" in evs:
        kinds = ["merchant_qr", "cash", "crypto", "wallet"]
    else:
        kinds = [str(rng.choice(EXIT_KINDS, p=[0.3, 0.3, 0.2, 0.1, 0.1]))]
        if rng.random() < 0.3:
            kinds.append(str(rng.choice([x for x in EXIT_KINDS if x != kinds[0]])))

    shared_exits = (not split) or "exits" in traces
    # pairs that do not share exits draw ATMs and colluding merchants no other pair of the ring uses
    # (crypto, wallet and operator refs are fresh random ids already)
    taken: set = set()

    def pick(pool, want):
        free = pool if not taken else np.array([x for x in pool if x not in taken], dtype=object)
        got = list(rng.choice(free, size=min(len(free), want), replace=False)) if len(free) else []
        if not shared_exits:
            taken.update(got)
        return got

    def make_refs():
        return {
            "atm": pick(env.atms, int(rng.integers(1, 4))),
            "crypto": [f"{rng.choice(env.exchanges)}-{h}" for h in _hex(rng, int(rng.integers(1, 3)), 12)],
            "wallet": [f"{rng.choice(env.wallets)}-{h}" for h in _hex(rng, int(rng.integers(1, 3)), 8)],
            "qr": pick(env.colluding, int(rng.integers(1, 3))),
            "op": [f"XO{h}" for h in _hex(rng, int(rng.integers(1, 4)), 9)],
        }

    ring_refs = make_refs() if shared_exits else None
    net_refs = [ring_refs if shared_exits else make_refs() for _ in nets]

    level = spec.get("slow_level") if "slow" in evs else None
    lockstep_delay = None
    if "timing" in traces:
        lockstep_delay = int(rng.integers(*_DELAY_RANGES[level])) if level else int(rng.integers(600, 4 * HOUR))

    def delay() -> int:
        if lockstep_delay is not None:
            return lockstep_delay + int(rng.integers(0, 900))
        if level:
            return int(rng.integers(*_DELAY_RANGES[level]))
        return int(np.clip(rng.lognormal(np.log(1800), 1.0), 60, 2 * DAY))

    def skim(a):
        return a * (1 - rng.uniform(0.01, 0.04))

    def hop(src, dst, ts, amount, channel=None):
        put(src, dst, ts, amount, channel or ("NEFT" if arch == "trading_wash" else
                                              _upi_or_imps(np.array([amount]), rng)[0]), "bank_transfer", dst)

    def exit_from(acc, ts, amount, refs):
        kind = kinds[int(rng.integers(0, len(kinds)))]
        if (kind == "cash" and not refs["atm"]) or (kind == "merchant_qr" and not refs["qr"]):
            kind = "bank_transfer"                    # pool used up by the ring's other pairs
        ts += delay()
        if kind == "cash":
            c = int(min(math.ceil(amount / 20_000), 6))
            atm = refs["atm"][int(rng.integers(0, len(refs["atm"])))]
            for q in range(c):
                put(acc, atm, ts + q * int(rng.integers(300, 3 * HOUR)), round(amount / c, -2), "ATM", "cash", atm)
        elif kind == "crypto":
            ref = refs["crypto"][int(rng.integers(0, len(refs["crypto"])))]
            put(acc, ref.split("-")[0], ts, amount, "CRYPTO", "crypto", ref)
        elif kind == "wallet":
            ref = refs["wallet"][int(rng.integers(0, len(refs["wallet"])))]
            c = 2 if amount > 10_000 else 1
            for q in range(c):
                put(acc, ref.split("-")[0], ts + q * int(rng.integers(60, HOUR)), amount / c, "WALLET", "wallet", ref)
        elif kind == "merchant_qr":
            m = refs["qr"][int(rng.integers(0, len(refs["qr"])))]
            c = 2 if amount > 50_000 else 1
            for q in range(c):
                put(acc, m, ts + q * int(rng.integers(60, HOUR)), amount / c, "QR", "merchant_qr", m)
        else:
            op = refs["op"][int(rng.integers(0, len(refs["op"])))]
            put(acc, op, ts, amount, "IMPS" if amount <= 500_000 else "NEFT", "bank_transfer", op)

    def route(net, ts, amount, refs):
        """Forward a received amount from the network's entry to its exits."""
        n = len(net)
        if n <= 2:
            path = list(net) if rng.random() < 0.5 else list(net[::-1])
        elif arch == "hub_and_spoke":
            hubs = net[: max(1, n // 8)]
            path = [net[int(rng.integers(len(hubs), n))], hubs[int(rng.integers(0, len(hubs)))]]
        elif arch == "fan_out":
            srcs = net[: max(1, n // 8)]
            smurfs = net[len(srcs):]
            src = srcs[int(rng.integers(0, len(srcs)))]
            yield_entry(src)
            parts = rng.choice(smurfs, size=min(len(smurfs), int(rng.integers(2, 6))), replace=False)
            amount = skim(amount)
            for sm in parts:
                t = ts + delay()
                hop(src, sm, t, amount / len(parts))
                exit_from(sm, t, skim(amount / len(parts)), refs)
            return
        elif arch == "trading_wash":
            fronts = net[: max(1, n // 5)]
            suppliers = net[len(fronts):]
            front = fronts[int(rng.integers(0, len(fronts)))]
            yield_entry(front)
            t = ts + delay()
            stock = amount * rng.uniform(0.08, 0.18)       # real-looking stock purchase
            ext = env_supplier()
            put(front, ext, t, stock, "NEFT", "bank_transfer", ext)
            sup = suppliers[int(rng.integers(0, len(suppliers)))]
            t += int(rng.integers(HOUR, 3 * DAY))
            amount = skim(amount - stock)
            hop(front, sup, t, amount, "NEFT")
            exit_from(sup, t, skim(amount), refs)
            return
        elif arch == "circular":
            i = int(rng.integers(0, n))
            h = int(min(n - 1, rng.integers(2, 5)))
            path = [net[(i + j) % n] for j in range(h + 1)]
        else:                                             # chain
            i = int(rng.integers(0, n - 1))
            h = int(rng.integers(1, 4))
            path = list(net[i: min(n, i + h + 1)])
        yield_entry(path[0])
        for a, b in zip(path, path[1:]):
            ts += delay()
            amount = skim(amount)
            hop(a, b, ts, amount)
        exit_from(path[-1], ts, skim(amount), refs)

    entry_box: list = []

    def yield_entry(acc):
        entry_box.append(acc)

    def env_supplier():
        return f"SUP{_hex(rng, 1, 8)[0]}"

    for vi, v in enumerate(victims.itertuples(index=False)):
        own_net = vi % len(nets)
        for q in range(int(v.n_payments)):
            t = int(v.first_s + q * v.interval_s)
            ni = int(rng.integers(0, len(nets))) if (split and "victims" in traces) else own_net
            net = nets[ni]
            # the victim pays the network's entry; route() names the entry before forwarding
            entry_box.clear()
            mark = len(out["src"])
            route(net, t + int(rng.integers(60, 1800)), v.amount_per_payment, net_refs[ni])
            entry = entry_box[0] if entry_box else net[0]
            ch = "NEFT" if arch == "trading_wash" and v.amount_per_payment > 50_000 else \
                _upi_or_imps(np.array([v.amount_per_payment]), rng)[0]
            for c in out:                                 # victim payment goes before its forwarding
                out[c].insert(mark, None)
            out["src"][mark], out["dst"][mark], out["ts"][mark] = v.victim_id, entry, t
            out["amount"][mark], out["channel"][mark] = float(v.amount_per_payment), ch
            out["exit_type"][mark], out["exit_ref"][mark] = None, None
            if t >= T:
                for c in out:
                    del out[c][mark]
    if out["src"]:
        tx.emit(out["src"], out["dst"], np.array(out["ts"], dtype=np.int64), np.array(out["amount"], dtype=float),
                np.array(out["channel"], dtype=object), np.array(out["exit_type"], dtype=object),
                np.array(out["exit_ref"], dtype=object), ri)
