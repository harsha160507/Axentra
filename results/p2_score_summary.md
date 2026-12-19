# P2 score summary

- Feature rows: 3,098,843 (78 scoring dates: weekly in months 1-4, daily in months 5-6), 34 model features
- Trained on 643,074 rows dated up to 2026-04-30 (months 1-4 only; test starts 2026-05-01)
- **Train AUC (months 1-4, account level): 0.980** (in-sample)
- Test-month AUC (months 5-6, account level, info only, nothing tuned on it): 0.977
- Runtime (score + reasons): 224s

## Bands (one row per account, strongest day)

| Band | All dates | Test months 5-6 |
|---|---|---|
| clear | 35,232 | 35,846 |
| monitor | 1,788 | 1,439 |
| freeze | 751 | 687 |
| escalate | 2,229 | 2,028 |

Alert budget K = 40/day. Test months: freeze+ accounts per day median 1118; newly flagged accounts per day median 25.

## Top features (split importance)

`account_age_days` 933, `shared_fp_undeclared_pct` 777, `cohort_size_pct` 688, `history_change` 572, `repeat_counterparty_share` 546, `pass_through_90d` 505, `velocity_pct_30d` 496, `exit_diversity_pct` 391, `inflow_sources_pct_30d` 384, `steady_history` 353

## Reason codes

- Accounts at freeze or above: 2,980; with 3-6 codes: 2,980
- Codes listed / fired at the B4.1 threshold (accounts): `FAST_FORWARD` 2416 / 1735, `PASS_THROUGH` 1677 / 235, `SHARED_FINGERPRINT` 1271 / 356, `MANY_IN_FEW_OUT` 838 / 120, `YOUNG_SHARED_ID` 788 / 662, `EXIT_DIVERSITY` 653 / 220, `YOUNG_IN_COHORT` 514 / 406, `CASH_CRYPTO_EXIT` 511 / 282, `COHORT_OPENING` 401 / 56, `DORMANT_BURST` 8 / 6
- Flagged accounts with >= 3 codes fired at threshold: 424; the rest are filled to 3 with the strongest rules below threshold (marked)

## Top flag: AC036611 (bank B, p_mule 1.000, escalate, strongest day 2026-04-30)

| Code | Strength | Evidence | Transactions |
|---|---|---|---|
| `FAST_FORWARD` | 1.00 | median in->out delay 0.2 h (7d window), p0 of peers (lower = faster) | T01152262, T01152276, T01433723, T01433740, T01543279, T01543359 |
| `CASH_CRYPTO_EXIT` | 1.00 | cash + crypto 100% of outflow, p100 of peers | T01367502, T01367571, T01368143, T01420483, T01420700 |
| `MANY_IN_FEW_OUT` | 0.97 | inflow sources p99 of peers, outflow counterparties p6, forwarded 0.98 | T01459004, T01525281, T01543279, T01459131, T01525983, T01543359 |
| `YOUNG_IN_COHORT` | 0.96 | opened 123 days ago (p4 of same bank and type by age), 21 other accounts opened within 14 days at the same branch or agent (p96) | T00435664, T00436891, T00437044 |
| `YOUNG_SHARED_ID` | 0.94 | opened 123 days ago (p4 of same bank and type by age), shares device/IP 49.191.9, D03cfd86eff with other accounts (p93) | T01433850, T01442257, T01459131, T01525983, T01543359 |

Counter-evidence checked (`COUNTER_EVIDENCE_CHECKED`):

- billing_pattern: not fired (QR/card receipts 0% of 30-day inflow (business billing if >= 50%))
- repeat_counterparties: fired (100% of activity with repeat counterparties, p100 of peers (fires at >= p90))
- payroll_regular: not fired (no regular salary-like inflow)
- passport: not fired (no merchant passport (passports issued in P4))
