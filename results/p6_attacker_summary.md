# P6: attacker table (B8.3)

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
