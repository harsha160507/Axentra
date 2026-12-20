"""Hand-made frames for `Store.mock()`: same columns as the real parquet files, a few rows each.

One split ring MR01: bank A pair (AC900001, AC900002) and bank B pair (AC900003, AC900004) that never
pay each other, rejoined by a common_exit and a shared_fingerprint link. Plus two loose accounts.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

IDS = ["AC900001", "AC900002", "AC900003", "AC900004", "AC900005", "AC900006"]
BANKS = ["A", "A", "B", "B", "A", "B"]
ALONE = [0.72, 0.66, 0.91, 0.64, 0.88, 0.10]
JOINED = [0.90, 0.87, 0.95, 0.86, 0.88, 0.10]


def _band(p: float) -> str:
    return "clear" if p < 0.30 else "monitor" if p < 0.60 else "freeze" if p < 0.85 else "escalate"


def mock_frames() -> dict[str, pd.DataFrame]:
    scores = pd.DataFrame({
        "account_id": IDS, "bank": BANKS, "token": [f"{i:x}" * 32 for i in range(10, 16)],
        "score_alone": ALONE, "score_joined": JOINED,
        "band_alone": [_band(p) for p in ALONE], "band_joined": [_band(p) for p in JOINED],
        "xbank_ring_neighbours": [2, 2, 2, 2, 0, 0], "disclosed": [True] * 5 + [False],
    })
    day = pd.Timestamp("2026-06-10")
    acc = pd.DataFrame({"account_id": IDS, "scoring_date": [day] * 6, "p_mule": ALONE,
                        "band": [_band(p) for p in ALONE], "score_alone": ALONE})
    codes = ["PASS_THROUGH", "FAST_FORWARD", "CASH_CRYPTO_EXIT", NOT_REASON]
    reasons = pd.DataFrame([
        {"account_id": a, "code": c, "strength": 0.9 - 0.1 * k,
         "txn_ids": np.array([f"T9{j}{k}0001", f"T9{j}{k}0002"], dtype=object) if c != NOT_REASON
         else np.array([], dtype=object),
         "text": f"{c.lower().replace('_', ' ')} (mock)", "fired": c != NOT_REASON}
        for j, a in enumerate(IDS[:5]) for k, c in enumerate(codes)])
    checks = ["billing_pattern", "repeat_counterparties", "payroll_regular", "steady_history"]
    counter = pd.DataFrame([{"account_id": a, "check": c, "fired": False, "detail": f"{c} not seen (mock)"}
                            for a in IDS[:5] for c in checks])
    rings = pd.DataFrame({"ring_id": ["MR01"] * 4, "account_id": IDS[:4]})
    rings_off = pd.DataFrame({"ring_id": ["MR01"] * 2 + ["MR02"] * 2, "account_id": IDS[:4]})
    ts = pd.Timestamp("2026-05-03 10:00")
    money = pd.DataFrame({"src": ["AC900001", "AC900003", "AC900005"], "dst": ["AC900002", "AC900004", "AC900006"],
                          "amount": [52000.0, 61000.0, 900.0], "count": [5, 6, 1], "first_ts": [ts] * 3,
                          "last_ts": [ts] * 3, "median_delay_s": [1800.0] * 3})
    links = pd.DataFrame({"a": ["AC900001", "AC900002"], "b": ["AC900003", "AC900004"],
                          "type": ["common_exit", "shared_fingerprint"], "weight": [0.35, 0.30],
                          "evidence": [np.array(["ATM0075", "T9000001", "T9000002"], dtype=object),
                                       np.array(["D698c6b101a", "106.176.8"], dtype=object)]})
    stats = pd.DataFrame([{"ring_id": "MR01", "size": 4, "banks": np.array(["A", "B"], dtype=object),
                           "density": 0.5, "total_volume": 250000.0, "money_reachable": 113000.0,
                           "exit_types": np.array(["cash", "wallet"], dtype=object),
                           "first_inflow_ts": ts, "mean_p": 0.73, "forwarded_share": 0.8,
                           "mean_link_strength": 0.33, "ring_score": 0.67, "band": "freeze"}])
    features = pd.DataFrame({"account_id": IDS, "scoring_date": [day] * 6,
                             "pass_through_30d": [0.97, 0.95, 0.99, 0.9, 0.98, 0.2],
                             "account_age_days": [40, 55, 1200, 30, 400, 900],
                             "repeat_counterparty_share": [0.0, 0.1, 0.0, 0.0, 0.1, 0.8],
                             "steady_history": [0.0, 0.0, 0.0, 0.0, 0.0, 0.9],
                             "payroll_regular": [0, 0, 0, 0, 0, 0],
                             "business_like_flows": [0, 0, 0, 0, 0, 1]})
    accounts = pd.DataFrame({"account_id": IDS, "type": ["individual"] * 5 + ["merchant"]})
    passports = pd.DataFrame([{"merchant_id": "AC900006", "bank": "B", "token": "f" * 32,
                               "claim": "steady_retail_merchant", "issued": pd.Timestamp("2026-05-01"),
                               "withdrawn_at": pd.NaT, "withdraw_reason": None}])
    return {"joined_scores": scores, "account_scores": acc, "reasons": reasons,
            "counter_evidence": counter, "rings_found": rings, "rings_found_links_off": rings_off,
            "money_edges": money, "link_edges": links, "ring_stats": stats, "features": features,
            "accounts": accounts, "passports": passports}


NOT_REASON = "COUNTER_EVIDENCE_CHECKED"


def mock_tables() -> dict[str, list[dict]]:
    return {
        "metrics": [{"metric": "ring_detection", "value": 0.72, "lo": 0.66, "hi": 0.78, "n": 252}],
        "attacker": [{"scenario": "plain", "rings": 120, "detected": 100, "rate": 0.83, "lo": 0.76, "hi": 0.89},
                     {"scenario": "split_shared", "rings": 40, "detected": 25, "rate": 0.62, "lo": 0.47, "hi": 0.76}],
        "crossbank": [{"view": "alone", "two_bank_rings_detected": 10},
                      {"view": "joined", "two_bank_rings_detected": 14}],
        "disclosure": [{"threshold": 0.9, "pct_customers_disclosed": 4.7, "ring_detection": 0.956}],
    }


def _frame(scenario: str, n: int, k: int) -> dict:
    kind = "count" if n < 30 else "rate"
    return {"scenario": scenario, "n_rings": n, "kind": kind,
            "ring_detection_rate": None if kind == "count" else k / n, "lo": None if kind == "count" else 0.6,
            "hi": None if kind == "count" else 0.9, "detected": k, "precision": 0.8, "time_to_catch_hours": 30.0,
            "timeline": [{"date": "2026-05-01", "caught": 0}, {"date": "2026-06-01", "caught": k}]}


def mock_animation() -> dict:
    """Same schema as eval.attacker_table.frames()."""
    return {"eval_dates": ["2026-05-01", "2026-06-01"],
            "speed": [_frame(s, 100, 80 - 10 * i) for i, s in
                      enumerate(("plain", "slow_days", "slow_weeks", "slow_months"))],
            "size": [_frame("size_3_5", 120, 70), _frame("size_6_20", 120, 100), _frame("size_50_100", 4, 4)]}
