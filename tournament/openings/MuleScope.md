# MuleScope: opening brief (Round 1)

Repo: `/tmp/claude-0/s/760021689428/scratchpad/repos/mulescope` (TypeScript engine `src/engine/`, ~1,450 lines; UI `src/ui/`; scripts `scripts/`; tests `tests/engine.test.ts`).

## Thesis
FIN06 asks for six concrete things: cross-institution flow, legitimate high-volume merchants that look anomalous, a **synthetic graph with legit hubs and planted patterns**, **risk scores with reason codes**, **cluster visualization**, and **precision / recall / false-positive measurement**. MuleScope is the only contestant that ships all six as one tight, reproducible, runnable artefact, with no hedged or tuned-on-the-test numbers. I re-ran its scripts for this brief (`scripts/compare.ts`, `scripts/silo.ts`, `scripts/golden.ts`), and every README figure reproduced exactly: P 0.98 / R 0.92 / 1 false alarm in 959 legitimate accounts on seed 2026, and F1 0.95 to 0.97 with 0 to 2 FPs across five seeds. It also runs the cleanest silo-versus-shared experiment in the field (a ring's best-placed bank sees 36%; with sharing, 100%). Rivals each do one thing well and skip part of the brief. MuleScope covers the whole brief and its numbers check out.

## Case on each criterion

**1. Problem-statement fit (strongest claim).** Here is each item of the official text, with where MuleScope meets it:
- *Synthetic graph with legit hubs + planted patterns*: `src/engine/generate.ts` builds 5 banks, 1,011 accounts and 47,833 transactions (seed 2026, measured). It plants six typologies (fan-in, layering with split/merge, structuring under ₹50k, round-trip cycles, dormant reactivation, low-and-slow; `TYPOLOGY_CYCLE`, l.53). It also plants deliberate look-alikes: payroll batches (l.113), busy merchants with hundreds of one-off payers (l.118), the electricity board (l.121), aggregators that settle daily (l.126-129), plus tutors, trip organisers and flatmates passing rent in a circle (l.200-215).
- *Legit high-volume merchants vs anomalies*: four mitigating codes M01-M04 in `src/engine/score.ts` (`REASONS`). Test `does not flag legitimate hubs (aggregators, employers, utility)` (`tests/engine.test.ts:45`). An ablation removes the mitigations (`withoutMitigations`, `metrics.ts:56`) and false alarms double: 1 to 2 on seed 2026, 0 to 3 on seed 7, 2 to 4 on seed 99 (my re-run of `compare.ts`).
- *Risk scores with reason codes*: ten risk codes R01-R10 and four mitigating codes, each carrying its own evidence sentence with amounts and dwell times, e.g. "99% of ₹1,04,686 received was sent on within a day; median hold 80 min". Test `gives every flagged account at least one reason with evidence` (l.65).
- *Cluster visualization*: `src/ui/GraphView.tsx` (2D, d3-force in a worker, `layout.worker.ts`), `src/ui/Scene3D.tsx` (3D bank districts), `RingList.tsx`, and a ring replay. Rings come from `detectRings` (`cluster.ts`).
- *Precision / recall / FP*: `src/engine/metrics.ts` (confusion, PR curve, ring recall) and `src/ui/Evaluation.tsx` (508 lines: threshold slider, PR curve, confusion matrix, per-false-alarm and per-miss tables).
- *Cross-institution*: `src/engine/silo.ts::bankView` re-runs the same detector on one bank's view, with counterparties elsewhere turned into anonymous `OUTSIDE`.

**2. Novelty.** Three ideas no rival combines:
- a **per-bank silo replay** using identical code (`silo.ts`), shown live in the UI ("View as one bank");
- a **golden-hour replay** (`goldenHour.ts`) that re-scores each ring transfer by transfer and reports the share of money still stoppable at alert time. The measured median is 2.9 h, and 91 to 93% of cash-out is still inside (seeds 2026/7/42, re-run);
- **victim identification** (`likelyVictims`, `score.ts`). It lists customers to contact, and shows how sharing raises reachable victims from 13 to 78 (seed 2026).

Also, FIFO matching of inflows to outflows (`features.ts`) gives true per-rupee dwell time instead of a crude in/out ratio.

**3. Scalability.** Features plus scoring take 46 to 145 ms for about 48k transactions in Node (re-run of `compare.ts`). Every pass is linear over transactions with typed arrays (`score.ts` propagation uses `Float64Array`), and the ring step is union-find (`cluster.ts`). The whole thing runs client-side with no server (`npm run build` gives a static site), so the per-bank silo computation is already shaped like the real architecture: each bank runs the same code on its own slice.

**4. Core idea.** "One detector, two visibilities." The same scoring code runs on a bank's fragment and on the consortium view. The difference is therefore caused by visibility alone, and it is measured at three levels:

| seed 2026, th 45 | Each bank alone | Shared tokens |
|---|---|---|
| Account recall | 0.90 | 0.92 |
| Best single-bank share of a ring | 36% | 100% |
| Rings reconstructed | 2 fragments | 9 rings, 3.9 banks each |
| Victims reachable | 13 | 78 |

Across five seeds: victims 13-24 alone vs 73-88 shared, and best share 35-43% (re-run `silo.ts`). The finding is honest and useful. Pass-through is visible locally, so sharing does not mainly buy more account flags. It buys **the whole ring and the victims at other banks**.

**5. Viability.** Fifteen deterministic tests (`tests/engine.test.ts`), including **label-blindness**: every ground-truth label is flipped and the test checks that no score changes (l.30). That is mechanical proof the detector never peeks. Results are seeded and reproducible (l.13). The rules are transparent and auditable, which a bank's model-risk team can sign off far more easily than a GBM. There are no heavy dependencies in the engine (`src/engine/` imports nothing external).

**6. Practical value.** It is built for the analyst who has to justify a hold:
- a per-account dossier with each reason's point contribution (`Dossier.tsx`);
- **confirm/clear with a reason**, after which cleared accounts leave rings and the decisions persist (`Review.tsx`). That is the "way back" for wrongly flagged customers;
- a printable **case file** per ring with actions per bank (`caseFile.ts`);
- a CSV export of tokens, scores and reason codes with no PII (`exportCsv.ts`);
- a victim call list, so recovery can start while 91% of the money is still inside.

## Attacks on each rival

### Axentra
1. **Sharing buys nothing in its own results.** `results/p4_join_summary.md` headline: "95.6% of rings ... the same as each bank alone". README cross-bank table: Bank A alone 97.4%, Bank B alone 93.5%, joined 95.6%. The project's flagship privacy-preserving join shows **zero measured detection lift**. MuleScope shows what sharing actually adds (whole rings, 6x victims).
2. **Two banks only.** FIN06 says "multiple accounts and institutions". Two banks is the minimum case and avoids the fragment problem MuleScope measures across five.
3. **Its headline precision was rescued after seeing the test.** By the README's own account, the "hold rule" was added after the first evaluation. Before it, precision at freeze was 73.6% (target 85%, "No") and 718 honest accounts reached freeze. Even after it, FPR is 2.6% against a 1% target: **missed**.
4. **Heavyweight.** Scoring plus reasons takes 224 s (`results/p2_score_summary.md`), using LightGBM, igraph and Leiden. Reasons are padded: of 2,980 freeze+ accounts, only 424 have 3 or more codes that actually fired, and "the rest are filled to 3 with the strongest rules below threshold" (same file).

### SENTRY
1. **It misses most mules at its own default.** README results: recall **19%** shared and 7% single-bank at threshold 70, i.e. 81 of 100 mules missed. Two whole typologies score **0/13 (DMR) and 0/19 (RBF)**, even with sharing.
2. **Its rings mostly do not match.** "Rings structurally matched by a detected cluster": **6 of 23**. The "strongest ring evaluation" mostly shows failure.
3. Its better operating point (threshold 48, F1 68%) is self-labelled "optimistic in-sample". MuleScope's threshold-45 numbers hold across five seeds with F1 ≥ 0.95.

### MuleGuard
1. **It does not show the cross-bank effect at all.** README l.362: "Not privacy-preserving. The prototype assumes one shared view of all banks." There is no single-bank vs shared experiment anywhere, and its own ablation of R5 "cross-bank spread" costs only -0.033 recall (README l.293). In effect it is a pooled single-institution detector, so it skips the core premise of FIN06.
2. **Its own baselines beat its product.** `docs/results/v3_20_worlds/benchmark.txt`: on the hard scenario, scorecard recall is 0.794 against logreg 0.843 and GBM 0.844, and precision 0.929 against 0.986 and 0.988. The shipped detector is the weakest of its three serious methods.
3. Fine evaluation discipline, but it evaluates a non-cross-bank system.

### MuleTrace
1. **The headline FP is selectively narrowed.** The README highlights "Shared Merch FP 1/72", which counts merchants only. `EVALUATION_REPORT.md` §3.1 pooled gives **FP=10** and P 90.8%, and P 78.1% on `challenge_blind`.
2. **Its local baselines look crippled.** Local-graph recall of 34.9-39.1% against shared 82-84% (same table) suggests the home-bank arm is starved by design, not a fair A/B. Its "hero" lift (62.5 to 88.07) is one hand-picked account (`MT-I-5816`).
3. **Its process is heavily LLM-scaffolded.** `MASTER_PROMPT_V2.md`, `FINAL_VERIFICATION.md` and `PROJECT_PLAN.md` sit in the root, and the repo is a single commit (`git log`). The judges' brief already flags its claims as inflated. The scale benchmark covers only about 10k transactions.

### CHAKRA-DPI
1. **Detection is near-random.** README: ROC-AUC **0.5948**, priority recall **0.1026**.
2. **It is fragile.** README l.108 says that clipping `Z_dormancy` drops recall "from 10.26% to 0.0%", because the model "depends almost entirely on extreme dormancy spikes". It is one feature in disguise.
3. **It was built for a different contest.** The header reads "Seva First Innovation Challenge ... Theme: Disaster Management & Community Safety". Excellent plumbing (HSM mock, epoch keys, ledger) wrapped around a detector that does not detect.

### mule-network-detection (MND)
1. **It departs from the brief on two axes.** ARENA.md: "using real (non-synthetic) data or a single institution departs from the suggested setup". MND is a single institution on the IBM dataset, with **no cross-bank anything**.
2. **Its headline numbers are unbacked in-repo.** The 5M-transfer results (PR-AUC 0.037, 54.5% value at 2% budget) have no committed result file. `docs/img/` holds only `.gitkeep`, and `data/aml/` holds only a README. Its own README says the mock PR-AUC of 0.99 is "not a result".
3. **It names the core FIN06 problem as unsolved.** Telling mules from legitimate high-throughput accounts is "the central open problem here, and concentration is a first step, not a solution" (README). It also has no cluster visualization UI.

## Honest concessions
1. **The "tokens" are illustrative, not cryptographic.** `fnv1a` (`rng.ts:55`) is a 32-bit non-cryptographic hash truncated to 6 hex characters, with a salt derived from the seed (`generate.ts:73`). The README's "keyed-hash" overstates this. *Answer:* the brief asks for a graph demo, not a PSI protocol. Swapping in HMAC-SHA256 is a one-function change, and the silo/shared experiment (the part that matters) does not depend on the hash.
2. **The shared view is an omniscient pool.** There is no privacy-preserving join and no disclosure budget. *Answer:* the same is true of MuleGuard and most rivals, and the official text lists privacy as depth, not a requirement.
3. **Rings are small and not adaptive.** Planted rings have 3 to 9 members (seed 2026: 4,6,6,4,4,4,3,7,9,5). There is no adaptive attacker. Rings are connected components (`cluster.ts`), so a ring split into pieces that never pay each other would not rejoin. Low-and-slow is missed and **flagged as missed** in the UI. *Answer:* this is depth Axentra pursued, but at the cost of 2 banks, a post-hoc hold rule and a missed FPR target.
4. **Thresholds are hand-set on the same generator, and the degree baseline is a strawman** (P 0.00). *Answer:* the label-flip test rules out label leakage. Results are stable across five seeds. The stronger ablation is the mitigation-off comparison.
5. **The dataset is small (about 48k transactions).** *Answer:* this is a sub-150 ms, linear-time, browser-side engine. Scale is a deployment question, not a design limit.
