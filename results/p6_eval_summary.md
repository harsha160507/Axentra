# P6: evaluation (B8), test months (1 May-30 Jun)

## Metric table

| metric | value | 95% interval | target | met |
|---|---|---|---|---|
| precision_freeze | 73.6% | 71.9%-75.2% | >= 0.85 | False |
| ring_detection_rate | 95.6% | 92.4%-97.5% | >= 0.7 | True |
| account_recall | 89.9% | 88.6%-91.1% | >= 0.7 | True |
| false_positive_rate | 5.4% | 5.2%-5.7% | <= 0.01 | False |
| genuine_touched_per_10k | 190.4 |  | <= 20 | False |
| time_to_catch_hours | 5.323 |  | reported |  |
| money_not_recovered_per_1k | 5.238e+06 |  | reported |  |
| victims_still_paying | 46 |  | reported |  |
| analyst_hours_saved | 303.8 |  | reported |  |
| baseline_gap | 17.9% |  | > 0.0 | True |

- Baseline at the same alert budget (K = 40 new alerts/day, 61 days): ours reaches 240/252 active rings, the baseline 195/252; alert precision ours 0.748 vs baseline 0.380.
- Same freeze threshold (0.60, secondary): ours 241 rings with 2,715 accounts flagged; baseline 52 rings with 156 accounts flagged.
- Time to catch over 102 rings that started in May-Jun; median money still reachable at catch (inflow - outflow of the ring) Rs 281,532.
- Analyst load: 2,715 account alerts -> 1,196 cases (one per found ring + accounts outside rings), 12 min per review.

## Cross-bank table (B8.5)

| row | ring detection | 95% interval | precision | honest accounts added | % customers disclosed |
|---|---|---|---|---|---|
| bank_a_alone | 97.4% (187/192) | 94.0%-98.9% | 0.716 | 0 | 0.0 |
| bank_b_alone | 93.5% (144/154) | 88.5%-96.4% | 0.761 | 0 | 0.0 |
| joined_passports_off | 95.6% (241/252) | 92.3%-97.5% | 0.736 | 0 | 4.7 |
| joined_passports_on | 95.6% (241/252) | 92.3%-97.5% | 0.736 | 0 | 4.7 |

A bank alone: denominator = active rings with a member in that bank; detected when one of its own members is at freeze+ on its own scores.

## Attacker table (B8.3)

Every world scored the same way: P2 model as trained, features on 16 dates (every 4 days, 1 May-30 Jun). Units: rings eligible for the scenario and active in the test months. Merchant-hub rows: lookalike merchant-hub accounts at freeze+ on the joined bands (lower is better).

| scenario | detection [95% Wilson] | precision | median hours to catch (rings starting May-Jun) |
|---|---|---|---|
| plain | 98.8% [96.6-99.6] (249/252) | 0.819 | 31 |
| split_shared | 98.6% [95.9-99.5] (209/212) | 0.829 | 4 |
| split_clean | 97.6% [94.6-99.0] (207/212) | 0.732 | 63 |
| two_banks | 98.6% [95.9-99.5] (209/212) | 0.818 | 12 |
| multi_exit | 98.8% [96.6-99.6] (249/252) | 0.820 | 40 |
| slow_days | 97.2% [94.4-98.6] (245/252) | 0.810 | 137 |
| slow_weeks | 92.5% [88.5-95.1] (233/252) | 0.798 | 142 |
| slow_months | 86.5% [81.7-90.2] (218/252) | 0.736 | 0 |
| size_3_5 | 98.4% [94.3-99.6] (122/124) | 0.819 | 51 |
| size_6_20 | 99.2% [95.6-99.9] (124/125) | 0.819 | 0 |
| size_50_100 | 3 of 3 (count) | 0.819 |  |
| held_out_trading_wash | 100.0% [88.6-100.0] (30/30) | 0.819 | 49 |
| merchant_hub_passports_off | 0.0% [0.0-1.3] (0/300) |  |  |
| merchant_hub_passports_on | 0.0% [0.0-1.3] (0/300) |  |  |
| all_evasions | 93.9% [89.8-96.4] (199/212) | 0.809 | 0 |
| plain_without_identity_features | 98.4% [96.0-99.4] (248/252) | 0.862 | 83 |

`plain_without_identity_features`: plain world with account_age_days, shared_fp_undeclared_pct, cohort_size_pct set to their median (ablation on the same model, not a retrain): how much detection rests on identity traces.

