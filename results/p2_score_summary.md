# P2 score summary

- Feature rows: 3,098,786 (78 scoring dates: weekly in months 1-4, daily in months 5-6), 34 model features
- Trained on 643,016 rows dated up to 2026-04-30 (months 1-4 only; test starts 2026-05-01)
- **Train AUC (months 1-4, account level): 0.985** (in-sample)
- Test-month AUC (months 5-6, account level, info only, nothing tuned on it): 0.976
- Runtime (score + reasons): 334s

## Bands (one row per account, strongest day)

| Band | All dates | Test months 5-6 |
|---|---|---|
| clear | 35,183 | 35,749 |
| monitor | 1,796 | 1,503 |
| freeze | 788 | 730 |
| escalate | 2,233 | 2,018 |

Alert budget K = 40/day. Test months: freeze+ accounts per day median 1147; newly flagged accounts per day median 25.

## Top features (split importance)

`account_age_days` 901, `shared_fp_undeclared_pct` 839, `cohort_size_pct` 709, `history_change` 587, `pass_through_90d` 530, `repeat_counterparty_share` 483, `velocity_pct_30d` 460, `exit_diversity_pct` 457, `inflow_sources_pct_30d` 380, `steady_history` 368

## Reason codes

- Accounts at freeze or above: 3,021; with 3-6 codes: 3,021
- Codes listed / fired at the B4.1 threshold (accounts): `FAST_FORWARD` 2474 / 1753, `PASS_THROUGH` 1792 / 310, `SHARED_FINGERPRINT` 1278 / 359, `MANY_IN_FEW_OUT` 879 / 106, `YOUNG_SHARED_ID` 815 / 659, `EXIT_DIVERSITY` 594 / 227, `YOUNG_IN_COHORT` 519 / 427, `COHORT_OPENING` 445 / 53, `CASH_CRYPTO_EXIT` 385 / 154, `DORMANT_BURST` 11 / 9
- Flagged accounts with >= 3 codes fired at threshold: 403; the rest are filled to 3 with the strongest rules below threshold (marked)

## Top flag: AC021171 (bank B, p_mule 1.000, escalate, strongest day 2026-04-16)

| Code | Strength | Evidence | Transactions |
|---|---|---|---|
| `EXIT_DIVERSITY` | 1.00 | 5 exit types in 30 days, p100 of peers | T01021565, T01026062, T01043078, T01122056, T01362123 |
| `PASS_THROUGH` | 1.00 | pass-through 1.11 (30d window), retained balance p0 of peers | T01142357, T01142682, T01305880, T01306446, T01140399, T01140425 |
| `SHARED_FINGERPRINT` | 0.99 | shares device/IP 157.217.100, 49.86.141, D763f9af3e0, De0463cb436 with other accounts, p99 of peers | T01140425, T01142682, T01306446, T01317809, T01362123 |
| `FAST_FORWARD` | 0.98 | median in->out delay 0.8 h (30d window), p2 of peers (lower = faster) | T01121919, T01122056, T01140399, T01140425, T01317762, T01317809 |
| `YOUNG_SHARED_ID` | 0.98 | opened 127 days ago (p4 of same bank and type by age), shares device/IP 157.217.100, 49.86.141, D763f9af3e0, De0463cb436 with other accounts (p99) | T01140425, T01142682, T01306446, T01317809, T01362123 |

Counter-evidence checked (`COUNTER_EVIDENCE_CHECKED`):

- billing_pattern: not fired (QR/card receipts 0% of 30-day inflow (business billing if >= 50%))
- repeat_counterparties: fired (76% of activity with repeat counterparties, p93 of peers (fires at >= p90))
- payroll_regular: fired (regular monthly salary-like inflow)
- passport: not fired (no merchant passport (passports issued in P4))
