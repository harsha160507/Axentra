# Axentra: opening brief

## Thesis
Axentra hits every item in the official FIN06 brief at the largest scale in this field: a synthetic two-bank graph of 40,000 accounts and 2.4M transactions with 264 planted rings, 1,200 legit merchants and 40 colluding ones; risk scores with 3-6 reason codes that cite transaction IDs; ring views with links on and off; and precision, recall and FPR with Wilson intervals, including the target it missed. It goes past the brief where its rivals stop. It has link edges that rejoin rings whose fragments never pay each other, an adaptive attacker that rebuilds every ring under each evasion, and a cross-bank join that discloses 4.7% of customers rather than pooling all of them. Rivals either pool every bank's data (SENTRY, MuleGuard, MuleTrace, MND), detect almost nothing (CHAKRA: ROC-AUC 0.59), or test on 10 rings (MuleScope). Axentra is the only entry that is strong on fit, depth and honesty together.

## Case on each criterion

**Problem-statement fit.** I take the official items in order:
- *Cross-institution flow.* There are two banks: A has 24,000 accounts and B has 16,000 (`gen/config.yaml` `scales.full`). Cross-bank counterparties are tokenised in `xbank/join.py` `xbank_counterparties`. `results/crossbank_table.csv` compares each bank alone with the join.
- *Legit hubs vs anomalies.* There are 1,200 legit QR merchants and 40 colluding merchants, plus restaurants, payroll and wholesaler lookalikes (`results/p1_data_summary.md`). Of the 300 lookalike merchant-hub accounts, 0 reach freeze+ (0.0% [0.0-1.3], `results/attacker_table.csv` rows `merchant_hub_*`). Counter-evidence checks for business billing, repeat customers and salary live in `core/reasons.py`.
- *Planted patterns.* `gen/generator.py` and `gen/attacker.py` cover split, two-bank, multi-exit, slow (days/weeks/months), resize and a held-out trading-wash typology.
- *Risk scores with reason codes.* LightGBM `p_mule` is mapped to bands (`core/score.py`). `core/reasons.py` `_cite` attaches transaction IDs to each code.
- *Cluster visualisation.* `/ring/{ring_id}` with links on/off (`api/main.py`), rendered in `ui_web/app.js`. `results/spine_demo.md` shows ring R172 as 6 separate pairs with links off and as one 13-account ring (FR0077) with links on, with every link's evidence (for example "ATM0075, T00928664").
- *Precision / recall / FP.* `results/metrics.csv`: precision at freeze 96.7% [95.7-97.4], account recall 75.7%, ring detection 89.3% (225/252), FPR 2.6% (target 1%, **marked not met**), and 15 genuine customers touched per 10k.

**Novelty.**
- *Link edges.* Common victim, common exit, shared device, opening cohort and synchronised timing (`core/links.py`; `STRONG_LINK = 0.55` at line 20). They rejoin rings whose pieces exchange no money. No rival can, because their rings are built only from money edges (see attacks).
- *Disclosure budget curve.* `results/disclosure_curve.csv` expresses privacy as a number: 95.6% of rings at 4.7% of customers disclosed, with 0 honest accounts added.
- *Adaptive attacker table.* 15 scenarios, each with a Wilson interval (`results/attacker_table.csv`). "Slowed to months" still catches 86.5% [81.7-90.2].
- *Merchant passport as down-weighting, not a pass* (`xbank/passport.py`). Its measured effect is null; see concessions.

**Scalability.**
- The data generator produced 2,406,016 transactions in 65 s (`results/p1_data_summary.md`).
- Link discovery uses inverted indexes and caps rather than all-pairs comparison (`core/links.py` `_keyed_pairs`, `_cap`). Synchronised timing uses SciPy sparse matrices.
- `MatchingService.joined` merges any number of bank payloads (`xbank/join.py` lines 179-194).
- Every rival's headline world is ≤2,000 accounts, except CHAKRA (weak detection) and MND (no bank boundary).

**Core idea.** Mule rings are detected from the operator's traces, not from money paths alone. Seed growth (`core/rings.py` `grow_regions`) stops at clear, passport or payroll accounts. Leiden then splits the grown regions into rings (`_leiden`), and the ring score is size-free (`ring_score`). This answers the brief's "funds flow through multiple accounts" even when the operator removes the money path between fragments.

**Viability.**
- 150 test functions across 9 phase-gated files (`tests/`).
- A key-checked HMAC token (`xbank/tokens.py` rejects keys under 32 bytes).
- A matching service that rejects any field outside `SHARED_FIELDS` and any non-token value (`_check_crossing`).
- A FastAPI desk with a no-build UI (`api/main.py`, `ui_web/`).
- The model is fixed on months 1-4 and tested on months 5-6, against a baseline at the same alert budget: +17.9 points on rings, alert precision 0.748 vs 0.380 (`results/metrics.csv` `baseline_gap`).

**Practical value.**
- Maker-checker holds: the same user gets a 409 (`api/cases.py` line 94).
- The customer can challenge a hold, and a reversal sends a notice to the other bank (`reverse`, line 106).
- The queue is ranked by money still reachable in the ring.
- The money cost of misses is reported: Rs 32.3 lakh per 1,000 accounts, and 108 victims still paying.

## Attacks on each rival

### SENTRY
1. **At the default threshold the detector misses most mules.** README "Performance evaluation" reports shared-view recall of 19.0% (19/100). DMR and RBF are 0/13 and 0/19 in both views. The better 56% recall comes from an in-sample threshold of 48, which SENTRY itself labels "optimistic in-sample".
2. **Its ring recovery is weak.** Only 6 of 23 planted rings are "structurally matched by a detected cluster" (README table). Axentra recovers 177/252 active rings at Jaccard ≥ 0.5 (`results/spine_demo.md`).
3. **The "shared view" is a central pool of all banks' transactions** (README cross-bank table: "Transactions: All banks' transactions"). The cross-bank lift is the lift from pooling. SENTRY has no disclosure budget, and its own note concedes that its pseudonyms are re-identifiable.
4. **It is small and has no attacker.** The headline is one seed, with 2,000 accounts and 23 rings. There are no slow-down or split evasion tests. Review identity is one configured analyst with no second approver (`backend/app/core/identity.py`: "SIMULATED IDENTITY - NOT AUTHENTICATION").

### MuleGuard
1. **It has no cross-bank boundary at all.** README line 362: "Not privacy-preserving. The prototype assumes one shared view of all banks' transactions."
2. **Its rings cannot survive a split.** `find_rings` joins "flagged accounts that transacted directly" plus one bridge (README "Rings"). Fragments that never pay each other stay separate. That is exactly the evasion Axentra's link edges defeat: split_shared catches 98.6% (`results/attacker_table.csv`).
3. **Its own baselines beat it.** On 20 worlds, gradient boosting reaches 0.988/0.844 against the scorecard's 0.929/0.794 on `hard` (README). R3 taint relies on a `reported` field, and recall falls to 0.869 at a 10% reporting rate.
4. **The worlds are toy-sized.** `muleguard/config.py` lines 41 and 44 set `n_accounts = 2000` and `n_days = 30`, so it cannot test "slow down to weeks/months". The README also admits that data and a detector change were made after it saw the held-out results.

### MuleScope
1. **Its "keyed-hash tokens" are not keyed.** The token is a 32-bit FNV-1a hash truncated to 6 hex characters, with salt `consortium-salt-${seed}` (`src/engine/generate.ts` lines 73 and 83). Anyone can derive it from the public seed.
2. **The sample is tiny.** There are 10 planted rings per world (`DEFAULT_CONFIG`, `rings: 10`), so "9 of 10" has no interval. The low-and-slow ring "never triggers an alert" (README "Golden hour").
3. **Sharing barely changes detection.** Its own silo table shows account recall of 0.90 for each bank alone against 0.92 shared. The 36%→100% figure is ring visibility under full pooling, not a privacy-bounded join.
4. **Rings are "flagged accounts that exchanged money"** (README step 5), so the same split-ring blind spot applies as for MuleGuard.

### MuleTrace
1. **Its pseudonyms are unkeyed SHA-256.** `backend/app/novelties.py` `_account_token` hashes `tok:{scenario_id}:{account_id}` with no secret, so a dictionary attack reverses it.
2. **The worlds are very small.** The pooled confusion matrix is TP 99, FP 10, TN 686, FN 15, which is 810 accounts across three cohorts, about 270 accounts each (README / `EVALUATION_REPORT.md` §3.1). The "scale" benchmark is 1,006 accounts and 10,285 transactions.
3. **It has thin testing and no adaptive evasion.** `backend/tests/test_engine.py` has 15 tests, and there is no slow-down or split test. Its "shared" mode pools every bank's data.

### CHAKRA-DPI
1. **The detector is close to random.** `docs/generated/eval_report.md` reports ROC-AUC 0.5948 and recall 0.1026 at the priority band (0.1218 at the review band). It misses about 88-90% of mules.
2. **It has no ring or cluster detection.** Grepping `src/` for louvain, leiden, community or connected_components finds only a generator comment about merchant customer groups. The brief's "visualize clusters" is unmet.
3. **It was built for a different brief.** README line 2 names the "Seva First Innovation Challenge (SFIC) 2026", theme "Disaster Management", not FIN06.
4. **Every edge crosses to the central relay.** The README architecture shows each pseudonymous edge (Token A, Token B, log amount, dt) sent to `risk_relay.db`. The full transaction graph is disclosed, against Axentra's 4.7% of customers.

### mule-network-detection (MND)
1. **It has no cross-bank model.** Bank appears only as an ID prefix (`src/aml/aml_data.py` lines 34-42). All banks form one graph, with no boundary, token or join.
2. **It builds no graph of its own with planted legit hubs.** It uses IBM's dataset. The README calls separating mules from legitimate processors "the central open problem" and leaves it unsolved: 6 in 10 at the top of the queue.
3. **The scores are weak.** Transaction PR-AUC is 0.037 (README). Typology recall is 27-51% at a 2% budget.
4. **It has no cluster visualisation.** The only figures are `docs/img/value_vs_budget.png` and `typology_recall.png`. The whole source is 703 lines and has no analyst workflow.

## Honest concessions
- **The data is synthetic**, as it is for every FIN06 entry. The brief asks for a synthetic graph, so this is fit, not a flaw.
- **One rule was added after evaluation.** The hold rule came after the first test-month run, and the first-run numbers sit beside it in the README: precision 73.6%, FPR 5.4%, 190 genuine customers touched per 10k. FPR is still missed at 2.6%. We publish the miss rather than tune it away.
- **The join added no extra rings.** Joined detection is 95.6%, the same as both banks' own scores combined (`crossbank_table.csv`). Its value is the cross-bank evidence and the whole-ring view, not extra rings.
- **The passport had no measured effect.** Curves with passports on and off are identical.
- **Structural ring recovery is partial.** It is 177/252 at Jaccard ≥ 0.5, and split_shared rings are rejoined in only 22/59 cases (`spine_demo.md`). Links lift these from 162 and 8. That is a real gain, not a solved problem.
- **HMAC with a shared key is pseudonymisation, not private set intersection.** The partner bank could tokenise IDs it already knows. The matching service never holds the key, and the README lists PSI as future work.
- **The demo runs as one process with two banks.** Cases are held in memory. The 50-100 size bucket has only 3 active rings, reported as a count, and no ring sizes of 21-49 are planted.
- **Link discovery is the main extra cost**, at 280,238 links. Synchronised timing barely fires: 4 links.
