# P6: evaluation (B8), test months (1 May-30 Jun)

**Targets not met** (stated plainly; nothing was tuned on the test months):

- `precision_freeze` = 73.6% vs target >= 0.85: an account counts as actioned if it reaches freeze+ on **any one** of 61 daily scoring dates; 718 honest accounts do so at least once (regular 466, slow_saver 129, device_sharing 66, household 49).
- `false_positive_rate` = 5.4% vs target <= 0.01: the same any-day rule, at the lower monitor cut (0.30): one noisy day is enough.
- `genuine_touched_per_10k` = 190 per 10k vs target <= 20: same cause as precision: honest lookalikes reaching freeze+ on a single day.

Ring detection, account recall and the baseline gap are where the system is meant to win; the false-positive side is the cost of scoring every day without a persistence rule (a flag that must hold for 2+ days would cut it; not tried, it would be tuning after seeing the test months).

## Metric table

| metric | value | 95% interval | target | met |
|---|---|---|---|---|
| precision_freeze | 73.6% | 71.9%-75.2% | >= 0.85 | False |
| ring_detection_rate | 95.6% | 92.4%-97.5% | >= 0.7 | True |
| account_recall | 89.9% | 88.6%-91.1% | >= 0.7 | True |
| false_positive_rate | 5.4% | 5.2%-5.7% | <= 0.01 | False |
| genuine_touched_per_10k | 190 |  | <= 20 | False |
| time_to_catch_hours | 20.1 h (n = 59 rings) |  | reported |  |
| money_not_recovered_per_1k | Rs 30.0 lakh per 1,000 accounts |  | reported |  |
| victims_still_paying | 46 |  | reported |  |
| analyst_hours_saved | 317.6 h |  | reported |  |
| baseline_gap | 17.9% |  | > 0.0 | True |

- Baseline at the same alert budget (K = 40 new alerts/day, 61 days): ours reaches 240/252 active rings, the baseline 195/252; alert precision ours 0.748 vs baseline 0.380.
- Same freeze threshold (0.60, secondary): ours 241 rings with 2,715 accounts flagged; baseline 52 rings with 156 accounts flagged.
- Time to catch over 59 rings that started in May-Jun and were caught after their first inflow (daily scores; 43 more were already at freeze+ before it, counted apart); median money still reachable at catch (inflow - outflow of the ring) Rs 2,871.
- Analyst load: 2,715 account alerts -> 1,127 cases (one per found ring with an actioned member + actioned accounts outside rings), 12 min per review.

## Cross-bank table (B8.5)

| row | ring detection | 95% interval | precision | honest accounts added | % customers disclosed |
|---|---|---|---|---|---|
| bank_a_alone | 97.4% (187/192) | 94.0%-98.9% | 0.716 | 0 | 0.0 |
| bank_b_alone | 93.5% (144/154) | 88.5%-96.4% | 0.761 | 0 | 0.0 |
| joined_passports_off | 95.6% (241/252) | 92.3%-97.5% | 0.736 | 0 | 4.7 |
| joined_passports_on | 95.6% (241/252) | 92.3%-97.5% | 0.736 | 0 | 4.7 |

- A bank alone: denominator = active rings with a member in that bank; detected when one of its own members is at freeze+ on its own scores. It shares nothing, so 0 honest accounts added and 0% disclosed by definition.
- **Passports changed no outcome on this data**: the links they down-weight (x0.4) are not the ones that lift any account across the 0.55 strong-link rule, so off and on are identical (also on the P4 curve).
- The joined row reaches the same rings as the two banks' own scores combined: the join adds the cross-bank evidence and the whole-ring view, not extra rings under the B8.1 metric.

## Attacker table (B8.3)

Every world scored the same way: P2 model as trained, features on 16 dates (every 4 days, 1 May-30 Jun). Units: rings eligible for the scenario and active in the test months.

**The `plain` row is the reference for the other attacker rows, not the headline.** It is every planted ring rebuilt with no evasion and scored on the eval dates above; the headline numbers (real data with its mixed evasions, daily scores) are in the metric table: that is why plain shows a higher detection rate.

| scenario | unit | detection [95% Wilson] | precision | median hours to catch (n) | caught before first inflow |
|---|---|---|---|---|---|
| plain | rings | 98.8% [96.6-99.6] (249/252) | 0.819 | 65 (70) | 40 |
| split_shared | rings | 98.6% [95.9-99.5] (209/212) | 0.829 | 60 (49) | 48 |
| split_clean | rings | 97.6% [94.6-99.0] (207/212) | 0.732 | 64 (96) | 1 |
| two_banks | rings | 98.6% [95.9-99.5] (209/212) | 0.818 | 65 (55) | 42 |
| multi_exit | rings | 98.8% [96.6-99.6] (249/252) | 0.820 | 79 (71) | 39 |
| slow_days | rings | 97.2% [94.4-98.6] (245/252) | 0.810 | 210 (65) | 41 |
| slow_weeks | rings | 92.5% [88.5-95.1] (233/252) | 0.798 | 410 (53) | 41 |
| slow_months | rings | 86.5% [81.7-90.2] (218/252) | 0.736 | 351 (38) | 41 |
| size_3_5 | rings | 98.4% [94.3-99.6] (122/124) | 0.819 | 71 (50) | 10 |
| size_6_20 | rings | 99.2% [95.6-99.9] (124/125) | 0.819 | 58 (20) | 30 |
| size_50_100 | rings | 3 of 3 (count) | 0.819 |  | 0 |
| held_out_trading_wash | rings | 100.0% [88.6-100.0] (30/30) | 0.819 | 110 (18) | 12 |
| merchant_hub_passports_off | hub accounts at freeze+ (lower is better) | 0.0% [0.0-1.3] (0/300) |  |  |  |
| merchant_hub_passports_on | hub accounts at freeze+ (lower is better) | 0.0% [0.0-1.3] (0/300) |  |  |  |
| all_evasions | rings | 93.9% [89.8-96.4] (199/212) | 0.809 | 262 (41) | 45 |
| plain_without_identity_features | rings | 98.4% [96.0-99.4] (248/252) | 0.862 | 84 (109) | 1 |

- Time to catch: rings that started in May-Jun and were caught after their first inflow, in hours from the first inflow to the first eval date with a member at freeze+ (resolution 4 days, so values below ~96 h mean 'by the next eval date'). Rings already flagged before their first inflow (fresh members flagged on identity traces) are counted in the last column, not as 0 hours.
- The ring set per row uses the planted activity dates (`last_active_ts >= 1 May`, not recomputed after the rebuild), so every row is measured on the same rings. Side effect: a slowed ring whose rebuilt flow first reaches May-Jun is not counted (12 in slow_months), and a few counted rings have no rebuilt flow in May-Jun.
- `size_50_100` = 3 rings, not the 4 large ones: one of them ended before 1 May (count only).
- Merchant-hub rows count the 300 lookalike merchant-hub accounts put at freeze+ on the joined bands (P4 operating point), passports off / on; lower is better. Passports change no band on this data (P4).
- `plain_without_identity_features`: plain world with account_age_days, shared_fp_undeclared_pct, cohort_size_pct set to their median (ablation on the same model, not a retrain): how much detection rests on identity traces.

