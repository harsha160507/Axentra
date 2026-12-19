# Spine demo: a split ring rejoined by link edges

Planted ring **R172** (ground truth, used only to pick this example and to score the result): 13 accounts, evasions split_shared, shared traces exits, devices, onboarding. The operator cut it into 6 networks of two accounts and 1 network of one account that never pay each other.

## Links off (money edges only)

| pair | accounts | money between them | found ring (links off) |
|---|---|---|---|
| 1 | AC001489, AC007201 | AC001489→AC007201 Rs 78,242 (5×), AC007201→AC001489 Rs 58,090 (8×) | FR0081 |
| 2 | AC007341, AC019121 | AC007341→AC019121 Rs 51,151 (6×), AC019121→AC007341 Rs 112,128 (10×) | FR0274 |
| 3 | AC020569, AC027541 | AC020569→AC027541 Rs 78,302 (5×), AC027541→AC020569 Rs 109,433 (8×) | FR0506 |
| 4 | AC030139, AC030206 | AC030139→AC030206 Rs 157,055 (10×), AC030206→AC030139 Rs 126,999 (10×) | FR0626 |
| 5 | AC030593, AC031827 | AC030593→AC031827 Rs 193,545 (9×), AC031827→AC030593 Rs 141,161 (11×) | FR0631 |
| 6 | AC033491, AC035540 | AC033491→AC035540 Rs 309,760 (5×), AC035540→AC033491 Rs 141,834 (6×) | FR0659 |
| 7 | AC036491 | none | none |

With links off the 13 accounts land in **6 separate rings** (plus 1 account(s) in no ring): no money edge crosses a pair.

## Links on

All 13 accounts are in **one ring, FR0077** (13 accounts; 0 not in the planted ring). Ring score 0.813 (freeze): mean p 0.987, forwarded share 0.773, mean inner link strength 0.437. Banks B; exits bank_transfer, cash, merchant_qr, wallet; money still reachable Rs 1,114,059.

### The links that rejoin the pairs (each with its type and evidence)

| a | b | type | weight | evidence |
|---|---|---|---|---|
| AC001489 | AC007341 | common_exit | 0.35 | ATM0075, T00928664, T00929348 |
| AC001489 | AC007341 | opening_cohort | 0.15 | agent=B-AG0242, branch=B-BR024, opened=2026-01-14/2026-01-08 |
| AC001489 | AC007341 | shared_fingerprint | 0.30 | D698c6b101a, 106.176.8 |
| AC001489 | AC019121 | common_exit | 0.35 | ATM0075, T01632922, T01632953 |
| AC001489 | AC020569 | common_exit | 0.35 | ATM0075, T00928664, T00928734 |
| AC001489 | AC020569 | opening_cohort | 0.15 | agent=B-AG0242, branch=B-BR024, opened=2026-01-14/2026-01-03 |
| AC001489 | AC020569 | shared_fingerprint | 0.30 | D698c6b101a, 106.176.8 |
| AC001489 | AC027541 | common_exit | 0.35 | ATM0075, T00981272, T00982973 |
| AC001489 | AC030139 | common_exit | 0.35 | ATM0075, T01632922, T01649458 |
| AC001489 | AC030139 | opening_cohort | 0.15 | agent=B-AG0242, branch=B-BR024, opened=2026-01-14/2026-01-11 |
| AC001489 | AC030139 | shared_fingerprint | 0.30 | D698c6b101a, 106.176.8 |
| AC001489 | AC030206 | common_exit | 0.35 | ATM0075, T01632922, T01633523 |
| AC001489 | AC030206 | opening_cohort | 0.15 | agent=B-AG0242, branch=B-BR024, opened=2026-01-14/2026-01-07 |
| AC001489 | AC030593 | common_exit | 0.35 | ATM0075, T01218667, T01232297 |
| AC001489 | AC030593 | opening_cohort | 0.15 | agent=B-AG0242, branch=B-BR024, opened=2026-01-14/2026-01-11 |
| AC001489 | AC030593 | shared_fingerprint | 0.30 | D698c6b101a, 106.176.8 |
| AC001489 | AC033491 | common_exit | 0.35 | ATM0075, T01054540, T01055065 |
| AC001489 | AC033491 | opening_cohort | 0.15 | agent=B-AG0242, branch=B-BR024, opened=2026-01-14/2026-01-09 |
| AC001489 | AC033491 | shared_fingerprint | 0.30 | D698c6b101a, 106.176.8 |
| AC001489 | AC035540 | common_exit | 0.35 | ATM0075, T01414459, T01419124 |
| AC001489 | AC036491 | opening_cohort | 0.15 | agent=B-AG0242, branch=B-BR024, opened=2026-01-14/2026-01-11 |
| AC001489 | AC036491 | shared_fingerprint | 0.30 | D698c6b101a, 106.176.8 |
| AC007201 | AC007341 | common_exit | 0.35 | ATM0075, T01792644, T01792455 |
| AC007201 | AC019121 | common_exit | 0.35 | ATM0075, T01452639, T01456200 |
| AC007201 | AC027541 | common_exit | 0.35 | ATM0075, T01294943, T01294563 |
| AC007201 | AC030139 | common_exit | 0.35 | ATM0075, T01294943, T01296936 |
| AC007201 | AC031827 | common_exit | 0.35 | ATM0075, T01294943, T01301202 |
| AC007201 | AC036491 | common_exit | 0.35 | ATM0075, T01792644, T01780749 |
| AC007341 | AC020569 | common_exit | 0.35 | ATM0075, T00929348, T00928734 |
| AC007341 | AC020569 | opening_cohort | 0.15 | agent=B-AG0242, branch=B-BR024, opened=2026-01-08/2026-01-03 |
| AC007341 | AC020569 | shared_fingerprint | 0.30 | D698c6b101a, 106.176.8 |
| AC007341 | AC027541 | common_exit | 0.35 | ATM0075, T01301289, T01294563 |
| AC007341 | AC030139 | common_exit | 0.35 | ATM0075, T01301289, T01296936 |
| AC007341 | AC030139 | opening_cohort | 0.15 | agent=B-AG0242, branch=B-BR024, opened=2026-01-08/2026-01-11 |
| AC007341 | AC030139 | shared_fingerprint | 0.30 | D698c6b101a, 106.176.8 |
| AC007341 | AC030206 | common_exit | 0.35 | ATM0075, T01523547, T01523606 |
| AC007341 | AC030206 | opening_cohort | 0.15 | agent=B-AG0242, branch=B-BR024, opened=2026-01-08/2026-01-07 |
| AC007341 | AC030593 | common_exit | 0.35 | ATM0075, T01523547, T01535753 |
| AC007341 | AC030593 | opening_cohort | 0.15 | agent=B-AG0242, branch=B-BR024, opened=2026-01-08/2026-01-11 |
| AC007341 | AC030593 | shared_fingerprint | 0.30 | D698c6b101a, 106.176.8 |
| AC007341 | AC031827 | common_exit | 0.35 | ATM0075, T01301289, T01301202 |
| AC007341 | AC033491 | common_exit | 0.35 | ATM0075, T00969516, T00980369 |
| AC007341 | AC033491 | opening_cohort | 0.15 | agent=B-AG0242, branch=B-BR024, opened=2026-01-08/2026-01-09 |
| AC007341 | AC033491 | shared_fingerprint | 0.30 | D698c6b101a, 106.176.8 |
| AC007341 | AC035540 | common_exit | 0.35 | ATM0075, T01523547, T01511851 |
| AC007341 | AC036491 | common_exit | 0.35 | ATM0075, T01363282, T01363940 |
| AC007341 | AC036491 | opening_cohort | 0.15 | agent=B-AG0242, branch=B-BR024, opened=2026-01-08/2026-01-11 |
| AC007341 | AC036491 | shared_fingerprint | 0.30 | D698c6b101a, 106.176.8 |
| AC019121 | AC020569 | common_exit | 0.35 | ATM0075, T01028478, T01033792 |
| AC019121 | AC030139 | common_exit | 0.35 | ATM0075, T01456200, T01456675 |
| AC019121 | AC030206 | common_exit | 0.35 | ATM0075, T01632953, T01633523 |
| AC019121 | AC033491 | common_exit | 0.35 | ATM0075, T01133669, T01134292 |
| AC019121 | AC036491 | common_exit | 0.35 | ATM0075, T01133669, T01142694 |
| AC020569 | AC030139 | common_exit | 0.35 | ATM0075, T01474987, T01473905 |
| AC020569 | AC030139 | opening_cohort | 0.15 | agent=B-AG0242, branch=B-BR024, opened=2026-01-03/2026-01-11 |
| AC020569 | AC030139 | shared_fingerprint | 0.30 | D698c6b101a, 106.176.8 |
| AC020569 | AC030206 | opening_cohort | 0.15 | agent=B-AG0242, branch=B-BR024, opened=2026-01-03/2026-01-07 |
| AC020569 | AC030593 | common_exit | 0.35 | ATM0075, T01148941, T01160497 |
| AC020569 | AC030593 | opening_cohort | 0.15 | agent=B-AG0242, branch=B-BR024, opened=2026-01-03/2026-01-11 |
| AC020569 | AC030593 | shared_fingerprint | 0.30 | D698c6b101a, 106.176.8 |
| AC020569 | AC033491 | opening_cohort | 0.15 | agent=B-AG0242, branch=B-BR024, opened=2026-01-03/2026-01-09 |
| AC020569 | AC033491 | shared_fingerprint | 0.30 | D698c6b101a, 106.176.8 |
| AC020569 | AC036491 | common_exit | 0.35 | ATM0075, T01148941, T01142694 |
| AC020569 | AC036491 | opening_cohort | 0.15 | agent=B-AG0242, branch=B-BR024, opened=2026-01-03/2026-01-11 |
| AC020569 | AC036491 | shared_fingerprint | 0.30 | D698c6b101a, 106.176.8 |
| AC027541 | AC030139 | common_exit | 0.35 | ATM0075, T01294563, T01296936 |
| AC027541 | AC031827 | common_exit | 0.35 | ATM0075, T01294563, T01301202 |
| AC027541 | AC033491 | common_exit | 0.35 | ATM0075, T00982973, T00980369 |
| AC030139 | AC030593 | common_exit | 0.35 | ATM0075, T01536683, T01535753 |
| AC030139 | AC030593 | opening_cohort | 0.15 | agent=B-AG0242, branch=B-BR024, opened=2026-01-11/2026-01-11 |
| AC030139 | AC030593 | shared_fingerprint | 0.30 | D698c6b101a, 106.176.8 |
| AC030139 | AC031827 | common_exit | 0.35 | ATM0075, T01296936, T01301202 |
| AC030139 | AC033491 | opening_cohort | 0.15 | agent=B-AG0242, branch=B-BR024, opened=2026-01-11/2026-01-09 |
| AC030139 | AC033491 | shared_fingerprint | 0.30 | D698c6b101a, 106.176.8 |
| AC030139 | AC035540 | common_exit | 0.35 | ATM0075, T01512644, T01511851 |
| AC030139 | AC036491 | common_exit | 0.35 | ATM0075, T01536683, T01536806 |
| AC030139 | AC036491 | opening_cohort | 0.15 | agent=B-AG0242, branch=B-BR024, opened=2026-01-11/2026-01-11 |
| AC030139 | AC036491 | shared_fingerprint | 0.30 | D698c6b101a, 106.176.8 |
| AC030206 | AC030593 | common_exit | 0.35 | ATM0075, T01702024, T01709484 |
| AC030206 | AC030593 | opening_cohort | 0.15 | agent=B-AG0242, branch=B-BR024, opened=2026-01-07/2026-01-11 |
| AC030206 | AC031827 | common_exit | 0.35 | ATM0075, T01678863, T01679296 |
| AC030206 | AC033491 | opening_cohort | 0.15 | agent=B-AG0242, branch=B-BR024, opened=2026-01-07/2026-01-09 |
| AC030206 | AC035540 | common_exit | 0.35 | ATM0075, T01420548, T01419124 |
| AC030206 | AC036491 | common_exit | 0.35 | ATM0075, T01780209, T01780749 |
| AC030206 | AC036491 | opening_cohort | 0.15 | agent=B-AG0242, branch=B-BR024, opened=2026-01-07/2026-01-11 |
| AC030593 | AC033491 | opening_cohort | 0.15 | agent=B-AG0242, branch=B-BR024, opened=2026-01-11/2026-01-09 |
| AC030593 | AC033491 | shared_fingerprint | 0.30 | D698c6b101a, 106.176.8 |
| AC030593 | AC035540 | common_exit | 0.35 | ATM0075, T01240280, T01239909 |
| AC030593 | AC036491 | common_exit | 0.35 | ATM0075, T01535753, T01536806 |
| AC030593 | AC036491 | opening_cohort | 0.15 | agent=B-AG0242, branch=B-BR024, opened=2026-01-11/2026-01-11 |
| AC030593 | AC036491 | shared_fingerprint | 0.30 | D698c6b101a, 106.176.8 |
| AC031827 | AC035540 | common_exit | 0.35 | ATM0075, T01492691, T01503577 |
| AC031827 | AC036491 | common_exit | 0.35 | ATM0075, T01356017, T01355393 |
| AC033491 | AC036491 | common_exit | 0.35 | ATM0075, T01134292, T01142694 |
| AC033491 | AC036491 | opening_cohort | 0.15 | agent=B-AG0242, branch=B-BR024, opened=2026-01-09/2026-01-11 |
| AC033491 | AC036491 | shared_fingerprint | 0.30 | D698c6b101a, 106.176.8 |

96 links between accounts of different pairs; combined per account pair (1 − Π(1 − w)): 54 pairs, **17 strong** (≥ 0.55), the ones growth follows.

| a | b | strength | types |
|---|---|---|---|
| AC001489 | AC007341 | 0.613 | common_exit, opening_cohort, shared_fingerprint |
| AC001489 | AC020569 | 0.613 | common_exit, opening_cohort, shared_fingerprint |
| AC001489 | AC030139 | 0.613 | common_exit, opening_cohort, shared_fingerprint |
| AC007341 | AC030139 | 0.613 | common_exit, opening_cohort, shared_fingerprint |
| AC001489 | AC033491 | 0.613 | common_exit, opening_cohort, shared_fingerprint |
| AC001489 | AC030593 | 0.613 | common_exit, opening_cohort, shared_fingerprint |
| AC007341 | AC030593 | 0.613 | common_exit, opening_cohort, shared_fingerprint |
| AC007341 | AC020569 | 0.613 | common_exit, opening_cohort, shared_fingerprint |
| AC030593 | AC036491 | 0.613 | common_exit, opening_cohort, shared_fingerprint |
| AC020569 | AC036491 | 0.613 | common_exit, opening_cohort, shared_fingerprint |
| AC020569 | AC030139 | 0.613 | common_exit, opening_cohort, shared_fingerprint |
| AC020569 | AC030593 | 0.613 | common_exit, opening_cohort, shared_fingerprint |
| AC007341 | AC036491 | 0.613 | common_exit, opening_cohort, shared_fingerprint |
| AC033491 | AC036491 | 0.613 | common_exit, opening_cohort, shared_fingerprint |
| AC030139 | AC030593 | 0.613 | common_exit, opening_cohort, shared_fingerprint |
| AC030139 | AC036491 | 0.613 | common_exit, opening_cohort, shared_fingerprint |
| AC007341 | AC033491 | 0.613 | common_exit, opening_cohort, shared_fingerprint |
| AC001489 | AC030206 | 0.448 | common_exit, opening_cohort |
| AC030206 | AC030593 | 0.448 | common_exit, opening_cohort |
| AC030206 | AC036491 | 0.448 | common_exit, opening_cohort |
| AC007341 | AC030206 | 0.448 | common_exit, opening_cohort |
| AC001489 | AC036491 | 0.405 | opening_cohort, shared_fingerprint |
| AC030139 | AC033491 | 0.405 | opening_cohort, shared_fingerprint |
| AC020569 | AC033491 | 0.405 | opening_cohort, shared_fingerprint |
| AC030593 | AC033491 | 0.405 | opening_cohort, shared_fingerprint |
| AC007201 | AC036491 | 0.350 | common_exit |
| AC007341 | AC031827 | 0.350 | common_exit |
| AC007201 | AC031827 | 0.350 | common_exit |
| AC007201 | AC027541 | 0.350 | common_exit |
| AC007201 | AC030139 | 0.350 | common_exit |
| AC001489 | AC035540 | 0.350 | common_exit |
| AC001489 | AC027541 | 0.350 | common_exit |
| AC001489 | AC019121 | 0.350 | common_exit |
| AC007341 | AC027541 | 0.350 | common_exit |
| AC007201 | AC007341 | 0.350 | common_exit |
| AC007201 | AC019121 | 0.350 | common_exit |
| AC007341 | AC035540 | 0.350 | common_exit |
| AC019121 | AC020569 | 0.350 | common_exit |
| AC030593 | AC035540 | 0.350 | common_exit |
| AC027541 | AC033491 | 0.350 | common_exit |
| AC027541 | AC030139 | 0.350 | common_exit |
| AC027541 | AC031827 | 0.350 | common_exit |
| AC019121 | AC030139 | 0.350 | common_exit |
| AC019121 | AC030206 | 0.350 | common_exit |
| AC019121 | AC033491 | 0.350 | common_exit |
| AC019121 | AC036491 | 0.350 | common_exit |
| AC031827 | AC035540 | 0.350 | common_exit |
| AC030206 | AC031827 | 0.350 | common_exit |
| AC030139 | AC031827 | 0.350 | common_exit |
| AC030139 | AC035540 | 0.350 | common_exit |
| AC031827 | AC036491 | 0.350 | common_exit |
| AC030206 | AC035540 | 0.350 | common_exit |
| AC020569 | AC030206 | 0.150 | opening_cohort |
| AC030206 | AC033491 | 0.150 | opening_cohort |

## Whole world (links off vs on)

| | links off | links on |
|---|---|---|
| rings found | 696 | 628 |
| planted rings recovered (Jaccard ≥ 0.5), all | 167 / 264 | 184 / 264 |
| planted rings recovered, active in test months | 162 / 252 | 177 / 252 |
| split_shared rings recovered | 8 / 59 | 22 / 59 |

Link edges by type: common_exit 163,519, common_source 102,736, opening_cohort 12,904, shared_fingerprint 1,075, sync_timing 4.
