"""Per-account behavioural features at four windows, counts as peer percentiles (B2). Phase 2.

Design (all vectorised, no per-account loops):
- A scoring date `d` is a midnight timestamp; features at `d` use only transactions with `ts < d`
  (complete days before it), so nothing after the scoring date leaks in.
- Daily per-account totals live in dense (accounts x days) prefix-sum arrays, so any window
  [d - w, d) is one subtraction. The 1h window is the account's busiest hour of the day before `d`.
- Distinct counterparties and repeat shares come from a (pair, day) table masked per date.
- Counts become percentiles within the peer group (bank, type, income_band, age bucket) of the
  accounts open on that date.
"""
from __future__ import annotations

import time
from pathlib import Path

import numpy as np
import pandas as pd

WINDOWS = ("1h", "1d", "7d", "30d")
PASS_THROUGH_EXTRA_WINDOW = "90d"        # uses the synthetic pre-period
PASS_THROUGH_CAP = 1.5

# Windowed features: one column per window, named f"{base}_{window}".
WINDOWED = ("pass_through", "forwarded_share", "velocity_pct", "inflow_sources_pct")
# Single-value features.
SINGLE = (
    "retained_ratio", "dormancy_idle_days", "dormancy_burst_ratio", "sync_score",
    "exit_diversity_pct", "cash_crypto_share", "nonretail_merchant_share",
    "account_age_days", "cohort_size_pct", "history_change", "shared_fp_undeclared_pct",
    "xbank_ring_neighbours",
    # counter-evidence (lower the score)
    "steady_history", "repeat_counterparty_share", "business_like_flows", "payroll_regular",
    "passport_weight",
)
AGE_BUCKETS = ("<90d", "90d-1y", "1-3y", "3y+")
PEER_KEYS = ("bank", "type", "income_band", "age_bucket")

# Ground truth must never become a feature.
FORBIDDEN_COLUMNS = ("is_mule", "ring_id", "archetype", "mule_kind")

# Extra columns kept next to the model features (raw values the reason codes and later phases
# read). The model only ever sees `feature_columns()`.
EXTRA = ("in_30d", "out_30d", "outflow_cps_pct_30d", "exit_types_30d", "cohort_size",
         "shared_fp_undeclared")

EXIT_TYPES = ("bank_transfer", "merchant_qr", "cash", "wallet", "crypto")
WINDOW_DAYS = {"1d": 1, "7d": 7, "30d": 30, "90d": 90}
COHORT_DAYS = 14
BASELINE_FLOOR = 1000.0          # Rs per month: keeps ratios finite for accounts with no history
RATIO_CAP = 100.0
PRE_PERIOD_MONTHS = 6            # B1.5: the pre-period summary averages the prior 6 months
DATA_DIR = Path(__file__).resolve().parents[1] / "data"


def feature_columns() -> list[str]:
    cols = [f"{b}_{w}" for b in WINDOWED for w in WINDOWS]
    cols.append(f"pass_through_{PASS_THROUGH_EXTRA_WINDOW}")
    return cols + list(SINGLE)


def age_bucket(age_days: int) -> str:
    """<90 days, 90 days-1 year, 1-3 years, 3 years+."""
    if age_days < 90:
        return "<90d"
    if age_days < 365:
        return "90d-1y"
    if age_days < 1095:
        return "1-3y"
    return "3y+"


def _age_bucket_codes(age_days: np.ndarray) -> np.ndarray:
    """Vectorised `age_bucket` as codes 0..3 (same cut points)."""
    return np.searchsorted(np.array([90, 365, 1095]), age_days, side="right")


def _ratio(num: np.ndarray, den: np.ndarray, empty=np.nan) -> np.ndarray:
    safe = np.where(den > 0, den, 1.0)
    return np.where(den > 0, num / safe, empty)


# --------------------------------------------------------------------------------------------
# preparation


class _Prep:
    """Integer-coded transactions and dense daily arrays for one world."""

    def __init__(self, tables: dict, n_days: int):
        from eval.split import START
        self.start = pd.Timestamp(START)
        acc = tables["accounts"]
        self.acc_ids = acc.account_id.to_numpy()
        self.n = len(acc)
        self.D = D = n_days
        idx = pd.Index(self.acc_ids)
        self.open_day = ((acc.open_date.dt.floor("D") - self.start).dt.days).to_numpy().astype(np.int64)

        tx = tables["transactions"]
        day = ((tx.ts - self.start) // pd.Timedelta(days=1)).to_numpy()
        keep = (day >= 0) & (day < D)                  # rows after the last scoring date are never read
        tx = tx.loc[keep]
        day = day[keep].astype(np.int64)
        self.day = day
        self.hour = tx.ts.dt.hour.to_numpy().astype(np.int64)
        self.src = idx.get_indexer(tx.src_account)            # -1 when external
        self.dst = idx.get_indexer(tx.dst_account)
        self.amount = tx.amount.to_numpy(dtype=np.float64)
        self.exit_type = tx.exit_type.fillna("").to_numpy()
        self.exit_ref = tx.exit_ref.fillna("").to_numpy()
        self.channel = tx.channel.to_numpy()
        # counterparty codes over every id that appears (internal or external)
        cp_codes, cp_uni = pd.factorize(pd.concat([tx.src_account, tx.dst_account], ignore_index=True))
        self.src_cp = cp_codes[: len(tx)].astype(np.int64)
        self.dst_cp = cp_codes[len(tx):].astype(np.int64)
        self.n_cp = len(cp_uni)

        inn = self.dst >= 0
        out = self.src >= 0
        self.inn, self.out = inn, out
        # prefix sums: P[:, k] = total over days < k
        self.P_in = self._prefix(self.dst[inn], day[inn], self.amount[inn])
        self.P_out = self._prefix(self.src[out], day[out], self.amount[out])
        self.P_exit = {}
        self.P_exit_amt = {}
        for e in EXIT_TYPES:
            m = out & (self.exit_type == e)
            self.P_exit[e] = self._prefix(self.src[m], day[m], None, np.float32)
            if e in ("cash", "crypto"):
                self.P_exit_amt[e] = self._prefix(self.src[m], day[m], self.amount[m])
        qr = inn & np.isin(self.channel, ["QR", "CARD"])
        self.P_in_qr = self._prefix(self.dst[qr], day[qr], self.amount[qr])
        self._last_active()
        self._busiest_hour()
        self._pair_days()
        self._merchant_cache: dict = {}
        self._payroll_cache: dict = {}

    def _prefix(self, a, d, w, dtype=np.float64):
        flat = a.astype(np.int64) * self.D + d
        daily = np.bincount(flat, weights=w, minlength=self.n * self.D).reshape(self.n, self.D)
        P = np.zeros((self.n, self.D + 1), dtype=dtype)
        np.cumsum(daily, axis=1, out=P[:, 1:], dtype=dtype)
        return P

    def _last_active(self):
        """L[:, k] = last day < k with any activity, -1 if none."""
        a = np.concatenate([self.dst[self.inn], self.src[self.out]])
        d = np.concatenate([self.day[self.inn], self.day[self.out]])
        active = np.zeros((self.n, self.D), dtype=bool)
        active[a, d] = True
        days = np.where(active, np.arange(self.D, dtype=np.int32)[None, :], -1).astype(np.int32)
        L = np.full((self.n, self.D + 1), -1, dtype=np.int32)
        L[:, 1:] = np.maximum.accumulate(days, axis=1)
        self.L = L

    def _busiest_hour(self):
        """Per (account, day): inflow, outflow and distinct inflow sources in its busiest hour."""
        n_in, n_out = int(self.inn.sum()), int(self.out.sum())
        f = pd.DataFrame({
            "a": np.concatenate([self.dst[self.inn], self.src[self.out]]),
            "d": np.concatenate([self.day[self.inn], self.day[self.out]]),
            "h": np.concatenate([self.hour[self.inn], self.hour[self.out]]),
            "i": np.concatenate([self.amount[self.inn], np.zeros(n_out)]),
            "o": np.concatenate([np.zeros(n_in), self.amount[self.out]]),
            "cp": np.concatenate([self.src_cp[self.inn], np.full(n_out, -1)]),
        })
        f["k"] = (f.a.to_numpy() * self.D + f.d.to_numpy()) * 24 + f.h.to_numpy()
        g = f.groupby("k", sort=False).agg(i=("i", "sum"), o=("o", "sum"))
        srcs = f.loc[f.cp >= 0, ["k", "cp"]].drop_duplicates().groupby("k").size()
        g["s"] = srcs.reindex(g.index, fill_value=0)
        g["t"] = g.i + g.o
        g = g.sort_values("t").reset_index()
        g["ad"] = g.k // 24
        top = g.drop_duplicates("ad", keep="last")
        ai, di = (top.ad // self.D).to_numpy(), (top.ad % self.D).to_numpy()
        self.H_in = np.zeros((self.n, self.D))
        self.H_out = np.zeros((self.n, self.D))
        self.H_src = np.zeros((self.n, self.D), dtype=np.float32)
        self.H_in[ai, di] = top.i.to_numpy()
        self.H_out[ai, di] = top.o.to_numpy()
        self.H_src[ai, di] = top.s.to_numpy()

    def _pair_days(self):
        """(pair, day) tables: inflow pairs (account <- source), outflow pairs, all-direction pairs."""
        def table(acct, cp, day):
            key = acct.astype(np.int64) * self.n_cp + cp
            pid, _ = pd.factorize(key)
            pd_key = pid.astype(np.int64) * self.D + day
            _, first = np.unique(pd_key, return_index=True)
            n_pairs = int(pid.max()) + 1 if len(pid) else 0
            return acct[first], pid[first].astype(np.int64), day[first], n_pairs

        self.IP = table(self.dst[self.inn], self.src_cp[self.inn], self.day[self.inn])
        self.OP = table(self.src[self.out], self.dst_cp[self.out], self.day[self.out])
        self.AP = table(np.concatenate([self.dst[self.inn], self.src[self.out]]),
                        np.concatenate([self.src_cp[self.inn], self.dst_cp[self.out]]),
                        np.concatenate([self.day[self.inn], self.day[self.out]]))

    def window(self, P, dd, w):
        return P[:, dd] - P[:, max(dd - w, 0)]

    def distinct(self, table, dd, w):
        """Distinct counterparties per account over days [dd - w, dd)."""
        acct, pid, day, _ = table
        m = (day >= dd - w) & (day < dd)
        _, k = np.unique(pid[m], return_index=True)
        return np.bincount(acct[m][k], minlength=self.n).astype(np.float64)

    def repeat_share(self, dd, w):
        """Share of (counterparty, day) activity that is with a counterparty seen on >= 2 days."""
        acct, pid, day, n_pairs = self.AP
        m = (day >= dd - w) & (day < dd)
        sub = pid[m]
        cnt = np.bincount(sub, minlength=n_pairs)
        rep = (cnt[sub] >= 2).astype(np.float64)
        num = np.bincount(acct[m], weights=rep, minlength=self.n)
        den = np.bincount(acct[m], minlength=self.n).astype(np.float64)
        return _ratio(num, den)

    def nonretail_prefix(self, cutoff_day: int):
        """Prefix array of outflow to merchants without a repeat retail pattern, as judged from
        transactions before `cutoff_day` only (unseen merchants count as non-retail)."""
        if cutoff_day in self._merchant_cache:
            return self._merchant_cache[cutoff_day]
        mq = self.out & (self.exit_type == "merchant_qr")
        before = mq & (self.day < cutoff_day)
        retail: set = set()
        if before.any():
            f = pd.DataFrame({"m": self.exit_ref[before], "p": self.src[before], "d": self.day[before]})
            pdays = f.drop_duplicates().groupby(["m", "p"]).size()
            rep = (pdays >= 2).groupby(level=0).mean()
            payers = pdays.groupby(level=0).size()
            # retail = payers and repeat share both at or above the lower quartile of merchants
            ok = (payers >= payers.quantile(0.25)) & (rep >= rep.quantile(0.25))
            retail = set(payers.index[ok.to_numpy()])
        flag = mq & ~pd.Series(self.exit_ref).isin(retail).to_numpy()
        P = self._prefix(self.src[flag], self.day[flag], self.amount[flag])
        self._merchant_cache[cutoff_day] = P
        return P

    def payroll(self, month_first_day: int, months: list[tuple[int, int]]):
        """1 if some source paid the account exactly once in each of >= 2 of the last 3 complete
        months with amounts within 25% of each other (salary-like), else 0."""
        if month_first_day in self._payroll_cache:
            return self._payroll_cache[month_first_day]
        res = np.zeros(self.n)
        if months:
            inn = self.inn
            lo = months[0][0]
            m = inn & (self.day >= lo) & (self.day < month_first_day)
            edges = np.array([b for b, _ in months[1:]])
            f = pd.DataFrame({"a": self.dst[m], "s": self.src_cp[m], "x": self.amount[m],
                              "m": np.searchsorted(edges, self.day[m], side="right")})
            g = f.groupby(["a", "s", "m"]).x.agg(["size", "mean"]).reset_index()
            g = g[g["size"] == 1]
            pair = g.groupby(["a", "s"])["mean"].agg(["size", "min", "max"])
            reg = pair[(pair["size"] >= 2) & (pair["max"] <= 1.25 * pair["min"])]
            res[np.unique(reg.index.get_level_values(0).to_numpy())] = 1.0
        self._payroll_cache[month_first_day] = res
        return res


# --------------------------------------------------------------------------------------------
# identity sharing


def _identity_rows(acc: pd.DataFrame, idx: pd.Index):
    """Exploded (account, identifier, weight) rows for devices, phone and IP prefixes.

    Email patterns are left out: every pattern in the data is shared by hundreds of accounts.
    """
    parts = []
    dev = acc[["account_id", "device_ids"]].explode("device_ids").dropna()
    parts.append(pd.DataFrame({"a": dev.account_id, "k": "D:" + dev.device_ids.astype(str), "w": 1.0}))
    parts.append(pd.DataFrame({"a": acc.account_id, "k": "P:" + acc.phone_hash.astype(str), "w": 1.0}))
    ip = acc[["account_id", "ip_prefixes"]].explode("ip_prefixes").dropna()
    ip_k = "I:" + ip.ip_prefixes.astype(str)
    # an IP prefix is shared by a handful of households anyway: weigh it against the typical size
    typical = max(float(ip_k.value_counts().median()), 1.0) if len(ip_k) else 1.0
    parts.append(pd.DataFrame({"a": ip.account_id, "k": ip_k, "w": 1.0 / typical}))
    f = pd.concat(parts, ignore_index=True).drop_duplicates(["a", "k"])
    codes, _ = pd.factorize(f.k)
    return idx.get_indexer(f.a), codes.astype(np.int64), f.w.to_numpy(dtype=np.float64)


# --------------------------------------------------------------------------------------------
# main builder


def _peer_pct(frame: pd.DataFrame, cols: list[str], group: np.ndarray) -> None:
    """Replace each column by its percentile in (0, 1] within the peer group (ties take the
    lowest rank, so a zero count shared by most peers stays low)."""
    g = frame.groupby(group, sort=False)
    for c in cols:
        frame[c] = g[c].rank(pct=True, method="min").astype(np.float32)


def build_features(tables: dict, scoring_dates) -> "pd.DataFrame":  # noqa: F821
    """One row per (account_id, scoring_date) with `feature_columns()`.

    Uses only transactions at or before each scoring date. `xbank_ring_neighbours` is 0 here and
    filled by the join (phase 4). Accounts not yet open on a date get no row for it.
    """
    from eval.split import START, month_start
    start = pd.Timestamp(START)
    dates = pd.DatetimeIndex(pd.to_datetime(scoring_dates)).normalize().unique().sort_values()
    day_nums = np.asarray((dates - start).days)
    n_days = int(max(day_nums.max(), 1))
    prep = _Prep(tables, n_days)
    acc = tables["accounts"]
    n = prep.n

    pre_in = acc.pre_period_in.to_numpy(dtype=np.float64)
    pre_out = acc.pre_period_out.to_numpy(dtype=np.float64)
    pre_thr = pre_in + pre_out
    m3_day = (pd.Timestamp(month_start(3)) - start).days     # months 1-2 = own-history baseline

    bank_c = pd.factorize(acc.bank)[0].astype(np.int64)
    type_c = pd.factorize(acc.type)[0].astype(np.int64)
    inc_c = acc.income_band.to_numpy(dtype=np.int64)

    # opening cohorts: same branch / same agent within +-14 days (only accounts open by then)
    open_day = prep.open_day
    OFF = 1 << 21
    cohort_keys = []
    for col in ("branch_id", "onboarding_agent_id"):
        g = pd.factorize(acc[col])[0].astype(np.int64) * OFF + OFF // 2
        cohort_keys.append((g, np.sort(g + open_day)))

    id_acct, id_code, id_w = _identity_rows(acc, pd.Index(prep.acc_ids))
    n_codes = int(id_code.max()) + 1 if len(id_code) else 0

    month_starts = [(pd.Timestamp(month_start(m)) - start).days for m in range(1, 10)]

    frames = []
    for d, dd in zip(dates, day_nums):
        dd = int(dd)
        alive = open_day < dd
        if dd < 1 or not alive.any():
            continue
        cols: dict[str, np.ndarray] = {}
        # flow windows
        ins = {"1h": prep.H_in[:, dd - 1]}
        outs = {"1h": prep.H_out[:, dd - 1]}
        for w in ("1d", "7d", "30d"):
            ins[w] = prep.window(prep.P_in, dd, WINDOW_DAYS[w])
            outs[w] = prep.window(prep.P_out, dd, WINDOW_DAYS[w])
        # 90d pass-through: the part of the window before the data starts comes from the pre-period
        missing = max(90 - dd, 0) / 30.0
        ins["90d"] = prep.window(prep.P_in, dd, 90) + pre_in * missing
        outs["90d"] = prep.window(prep.P_out, dd, 90) + pre_out * missing
        for w in (*WINDOWS, "90d"):
            cols[f"pass_through_{w}"] = np.minimum(_ratio(outs[w], ins[w]), PASS_THROUGH_CAP)
        for w in WINDOWS:
            cols[f"forwarded_share_{w}"] = np.minimum(cols[f"pass_through_{w}"], 1.0)
            cols[f"velocity_pct_{w}"] = ins[w] + outs[w]
        cols["inflow_sources_pct_1h"] = prep.H_src[:, dd - 1].astype(np.float64)
        for w in ("1d", "7d", "30d"):
            cols[f"inflow_sources_pct_{w}"] = prep.distinct(prep.IP, dd, WINDOW_DAYS[w])
        cols["outflow_cps_pct_30d"] = prep.distinct(prep.OP, dd, 30)

        # retained ratio: mean running balance kept over the last 30 days / 30-day inflow
        lo = max(dd - 30, 0)
        net = (prep.P_in[:, lo + 1:dd + 1] - prep.P_out[:, lo + 1:dd + 1]) - \
              (prep.P_in[:, [lo]] - prep.P_out[:, [lo]])
        cols["retained_ratio"] = _ratio(np.maximum(net, 0).mean(axis=1), ins["30d"])

        # own baseline (monthly throughput): synthetic pre-period plus months 1-2 seen so far
        seen_hi = min(dd, m3_day)
        seen_months = (seen_hi - np.clip(open_day, 0, seen_hi)) / 30.0
        seen_thr = prep.P_in[:, seen_hi] + prep.P_out[:, seen_hi]
        pre_months = np.where(pre_thr > 0, PRE_PERIOD_MONTHS, 0)
        base = (pre_thr * pre_months + seen_thr) / np.maximum(pre_months + seen_months, 1.0)
        base = np.maximum(base, BASELINE_FLOOR)
        thr7 = ins["7d"] + outs["7d"]
        thr30 = ins["30d"] + outs["30d"]
        cols["history_change"] = np.minimum(thr30 / base, RATIO_CAP)
        cols["dormancy_burst_ratio"] = np.minimum(thr7 * (30 / 7) / base, RATIO_CAP)
        k = max(dd - 7, 0)
        last = prep.L[:, k].astype(np.int64)
        since = np.where(last >= 0, k - last, k - np.maximum(open_day, 0))
        cols["dormancy_idle_days"] = np.where(thr7 > 0, np.maximum(since, 0), 0).astype(np.float64)

        # exits
        exit_cnt = np.stack([prep.window(prep.P_exit[e], dd, 30) for e in EXIT_TYPES])
        cols["exit_types_30d"] = (exit_cnt > 0).sum(axis=0).astype(np.float64)
        cols["exit_diversity_pct"] = cols["exit_types_30d"].copy()
        o30 = outs["30d"]
        cc = prep.window(prep.P_exit_amt["cash"], dd, 30) + prep.window(prep.P_exit_amt["crypto"], dd, 30)
        cols["cash_crypto_share"] = _ratio(cc, o30, 0.0)
        this_month = max(i for i, s in enumerate(month_starts) if s <= dd - 1)
        cutoff = month_starts[this_month] if this_month > 0 else dd
        nr = prep.window(prep.nonretail_prefix(cutoff), dd, 30)
        cols["nonretail_merchant_share"] = _ratio(nr, o30, 0.0)

        # lifecycle
        age = dd - open_day
        cols["account_age_days"] = age.astype(np.float64)
        coh = np.zeros(n)
        for g, sk in cohort_keys:
            lo_k = g + open_day - COHORT_DAYS
            hi_k = g + np.minimum(open_day + COHORT_DAYS, dd - 1)
            c = np.searchsorted(sk, hi_k, side="right") - np.searchsorted(sk, lo_k, side="left") - 1
            coh = np.maximum(coh, c)
        cols["cohort_size"] = np.maximum(coh, 0).astype(np.float64)
        cols["cohort_size_pct"] = cols["cohort_size"].copy()

        # identity sharing among accounts open by now (no declared relationships in the data)
        sizes = np.bincount(id_code[alive[id_acct]], minlength=n_codes)
        share = np.bincount(id_acct, weights=np.maximum(sizes[id_code] - 1, 0) * id_w, minlength=n)
        cols["shared_fp_undeclared"] = share
        cols["shared_fp_undeclared_pct"] = share.copy()

        # counter-evidence
        weeks = np.stack([prep.window(prep.P_in, dd - 7 * i, 7) + prep.window(prep.P_out, dd - 7 * i, 7)
                          for i in range(12) if dd - 7 * i - 7 >= 0] or [np.zeros(n)])
        observed = (np.arange(len(weeks))[:, None] * 7 + 7) <= (dd - open_day)[None, :]
        n_obs = observed.sum(axis=0)
        mean = np.where(observed, weeks, 0).sum(axis=0) / np.maximum(n_obs, 1)
        var = np.where(observed, (weeks - mean) ** 2, 0).sum(axis=0) / np.maximum(n_obs, 1)
        cv = _ratio(np.sqrt(var), mean)
        cols["steady_history"] = np.where(n_obs >= 3, np.clip(1 - cv, 0, 1), np.nan)
        cols["repeat_counterparty_share"] = prep.repeat_share(dd, 90)
        cols["business_like_flows"] = _ratio(prep.window(prep.P_in_qr, dd, 30), ins["30d"], 0.0)
        back = [(month_starts[j], month_starts[j + 1]) for j in range(max(this_month - 3, 0), this_month)]
        cols["payroll_regular"] = prep.payroll(month_starts[this_month], back)
        cols["sync_score"] = np.zeros(n)              # filled for candidates with link edges (P3)
        cols["xbank_ring_neighbours"] = np.zeros(n)   # filled by the join (P4)
        cols["passport_weight"] = np.zeros(n)         # neutral until the passport (P4)
        cols["in_30d"] = ins["30d"]
        cols["out_30d"] = outs["30d"]

        frame = pd.DataFrame({k: v[alive].astype(np.float32) for k, v in cols.items()})
        group = ((bank_c[alive] * 16 + type_c[alive]) * 16 + inc_c[alive]) * 8 + _age_bucket_codes(age[alive])
        _peer_pct(frame, [c for c in frame.columns if c.endswith("_pct") or "_pct_" in c], group)
        frame.insert(0, "scoring_date", d)
        frame.insert(0, "account_id", prep.acc_ids[alive])
        frames.append(frame)

    out = pd.concat(frames, ignore_index=True)
    return out[["account_id", "scoring_date", *feature_columns(), *EXTRA]]


def scoring_dates() -> pd.DatetimeIndex:
    """Weekly in train months 1-4, daily in test months 5-6 (B2: daily in test months)."""
    from eval.split import TEST_MONTHS, TRAIN_MONTHS, month_start
    train = pd.date_range(month_start(TRAIN_MONTHS[0]), month_start(TRAIN_MONTHS[-1] + 1), freq="7D",
                          inclusive="left")
    test = pd.date_range(month_start(TEST_MONTHS[0]), month_start(TEST_MONTHS[-1] + 1), freq="D",
                         inclusive="left")
    return train.append(test)


def main() -> None:
    from gen.generator import read_tables
    t0 = time.perf_counter()
    tables = read_tables(DATA_DIR)
    feats = build_features(tables, scoring_dates())
    feats.to_parquet(DATA_DIR / "features.parquet", index=False)
    print(f"[features] {len(feats):,} rows x {len(feature_columns())} features "
          f"({feats.scoring_date.nunique()} scoring dates) in {time.perf_counter() - t0:.0f}s")
