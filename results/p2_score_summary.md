# P2 score summary

- Feature rows: 3,094,586 (78 scoring dates: weekly in months 1-4, daily in months 5-6), 34 model features
- Trained on 643,002 rows dated up to 2026-04-30 (months 1-4 only; test starts 2026-05-01)
- **Train AUC (months 1-4, account level): 0.997** (in-sample)
- Test-month AUC (months 5-6, account level, info only, nothing tuned on it): 0.986
- Runtime (score + reasons): 274s

## Bands (one row per account, strongest day)

| Band | All dates | Test months 5-6 |
|---|---|---|
| clear | 35,988 | 36,390 |
| monitor | 1,177 | 954 |
| freeze | 566 | 533 |
| escalate | 2,269 | 2,123 |

Alert budget K = 40/day. Test months: freeze+ accounts per day median 1290; newly flagged accounts per day median 20.

## Top features (split importance)

`account_age_days` 907, `shared_fp_undeclared_pct` 904, `cohort_size_pct` 792, `history_change` 557, `inflow_sources_pct_1h` 535, `repeat_counterparty_share` 497, `pass_through_90d` 456, `exit_diversity_pct` 444, `velocity_pct_30d` 433, `steady_history` 366

## Reason codes

- Accounts at freeze or above: 2,835; with 3-6 codes: 2,835
- Codes listed / fired at the B4.1 threshold (accounts): `FAST_FORWARD` 2031 / 1451, `PASS_THROUGH` 1331 / 276, `YOUNG_SHARED_ID` 1202 / 1040, `SHARED_FINGERPRINT` 1134 / 378, `YOUNG_IN_COHORT` 1008 / 850, `EXIT_DIVERSITY` 533 / 210, `MANY_IN_FEW_OUT` 506 / 73, `COHORT_OPENING` 462 / 68, `CASH_CRYPTO_EXIT` 444 / 245, `DORMANT_BURST` 9 / 7
- Flagged accounts with >= 3 codes fired at threshold: 541; the rest are filled to 3 with the strongest rules below threshold (marked)

## Top flag: AC004066 (bank B, p_mule 1.000, escalate, strongest day 2026-02-26)

| Code | Strength | Evidence | Transactions |
|---|---|---|---|
| `COHORT_OPENING` | 1.00 | 46 other accounts opened within 14 days at the same branch or agent, p100 | T00021098, T00179648, T00217265 |
| `SHARED_FINGERPRINT` | 1.00 | shares device/IP 223.165.196, 49.55.189, D868df7a4a5 with other accounts, p100 of peers | T00548861, T00618516, T00685446, T00698328, T00704940 |
| `FAST_FORWARD` | 0.99 | median in->out delay 0.4 h (30d window), p0 of peers (lower = faster) | T00698259, T00698328, T00434073, T00434270, T00415428, T00415445 |
| `YOUNG_IN_COHORT` | 0.98 | opened 94 days ago (p4 of same bank and type by age), 46 other accounts opened within 14 days at the same branch or agent (p100) | T00021098, T00179648, T00217265 |
| `YOUNG_SHARED_ID` | 0.98 | opened 94 days ago (p4 of same bank and type by age), shares device/IP 223.165.196, 49.55.189, D868df7a4a5 with other accounts (p100) | T00548861, T00618516, T00685446, T00698328, T00704940 |

Counter-evidence checked (`COUNTER_EVIDENCE_CHECKED`):

- billing_pattern: not fired (QR/card receipts 0% of 30-day inflow (business billing if >= 50%))
- repeat_counterparties: fired (85% of activity with repeat counterparties, p100 of peers (fires at >= p90))
- payroll_regular: not fired (no regular salary-like inflow)
- passport: not fired (no merchant passport (passports issued in P4))
