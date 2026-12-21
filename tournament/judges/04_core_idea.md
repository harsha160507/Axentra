# Judge 4: Core Idea

Criterion: is there one clear central insight, is it right for FIN06 (cross-institution mule networks hidden among legitimate high-volume merchants), is it coherent end to end, and does the repo's own evidence show that the core idea is what produces the results? Where a repo has a strong idea that its own data does not vindicate, I score it below a modest idea that its data clearly proves.

I spot-checked the following directly: Axentra `results/crossbank_table.csv`, `disclosure_curve.csv`, `spine_demo.md`, `attacker_table.csv`; SENTRY README results table; MuleGuard `docs/results/v3_revised_scorecard/ablation.csv`, `v3_20_worlds/benchmark.txt`; MuleScope `scripts/silo.ts`, `src/engine/metrics.ts`; MuleTrace `data/eval_results.json` (all four cohorts, `modes`, `operational_modes`, `ablations`, `merchant_ablation`); CHAKRA `data/models/baseline_lr.json`, `docs/generated/evaluation/detection_metrics.json`; MND `src/aml/scoring.py`, `git ls-files docs`.

## Score table

| Repo | Score | Rank | One-line verdict |
|---|---|---|---|
| MuleTrace | 8 | 1 | The idea is "same detector, two visibilities, plus a multi-family gate against merchants", and both halves are vindicated on held-out cohorts with budget-matched baselines. The worlds are tiny. |
| MuleScope | 7 | 2 | "One detector, two visibilities" is honestly measured. Sharing buys whole rings rather than account flags, and the mitigation ablation proves the merchant handling. |
| Axentra | 6 | 3 | The most ambitious idea in the field and the right one against an adaptive operator. Link edges are proven, but the token join and passport add nothing measurable. |
| MuleGuard | 5 | 4 | A label-free scorecard proven over 60 worlds against rules. Its own ablations show the cross-bank signal and the merchant reductions do almost nothing; a simulator salary flag carries precision. |
| SENTRY | 4 | 5 | The cleanest causal sharing lift in the field (recall 7% to 19%, rings 1 to 6). The detector that idea rests on misses 81% of mules, and the figures come from one unbacked seed. |
| MND | 3 | 6 | Coherent leakage-free streaming features with a concentration fix for whales. It has no cross-institution idea, and its proof is a 2-in-10 to 6-in-10 claim with no result file. |
| CHAKRA-DPI | 2 | 7 | The core idea is pass-through detection on a PII-free relay, but its own model puts weight 0.0 on the pass-through feature. Detection rides on a local dormancy feature. |

## Per-repo reasoning

### MuleTrace: 8 (rank 1)
**Central idea.** One detector runs on the home-bank view and on the shared view under a single frozen policy (`policy.py::classify_risk`: score of 65 or more and at least 2 independent families). The family gate, not a merchant whitelist, is what keeps busy merchants out.

**What its own data shows.** I re-read `data/eval_results.json`.
- On `eval_heldout` at a matched budget of k=38, the shared arm reaches P/R 1.000/0.826. The local graph arm reaches 0.763/0.630. `eval_heldout_b` shows the same pattern.
- The merchant half is vindicated as well. Under `modes`, local rules flag 21/21, 24/24 and 23/23 merchants, and Isolation Forest flags 15-19. The engine flags 0 even ungated.

**Advocate arguments.** I accepted the rebuttal that the local arm is not starved (budget-matched rows exist).

**Caveats.**
- The advocate omitted one result, which I found myself. On `challenge_blind`, removing the cross-bank family *raises* F1 from 0.877 to 0.980 (precision 0.78 to 0.96). The cross-bank points cause the blind-set false positives.
- The merchant offset does nothing (`merchant_ablation` delta 0 on three of the four sets).
- Each cohort has about 230-295 accounts, and there is no ring metric.

It is still the field's most directly proven FIN06-shaped idea.

### MuleScope: 7 (rank 2)
**Central idea.** The same code runs on each bank's slice (`silo.ts::bankView`, where other banks' accounts become `OUTSIDE`) and on the shared view.

**The honest finding.** The README states it plainly: account recall barely moves (0.90 to 0.92). What sharing buys is ring assembly: 2 fragments alone against 9 complete rings shared, and 13 reachable victims against 78.

**What I reject.** The "36% to 100%" figure is partly arithmetic: pooling sees 100% of a ring by definition. I accept the attacks on this point from SENTRY, MuleGuard and MND.

**The merchant half is proven.** `metrics.ts::withoutMitigations` strips the negative points only, and false positives double on every seed (1 to 2, 0 to 3, 2 to 4). The counts are tiny, but the direction is consistent across 5 seeds.

**Coherence.** The idea is coherent end to end: from features through rings and victims to the UI. The token hash is irrelevant to the metrics, and I accept the advocate on that point (no metric reads it).

**Caveats.** Each world has 10 rings, the threshold of 45 has no documented tuning split, and I could not re-run the scripts (no `node_modules`). I take the advocate's claim that it reproduced exactly on trust.

### Axentra: 6 (rank 3)
**Central idea.** Rings are found from the operator's traces (link edges), so fragments that never pay each other can be rejoined, and banks share only tokens through a bounded join. This is the most original idea in the field and the best fit to an adaptive operator.

**The link half is vindicated.** `results/spine_demo.md`, links off vs on:
- all planted rings at Jaccard 0.5 or above: 167 to 184 of 264;
- split_shared rings: 8 to 22 of 59.

That recovery is still only 37%.

**The join half is not.** `crossbank_table.csv` and `disclosure_curve.csv` stay flat at 0.9563 from 4.7% to 19.5% disclosed. I accept Axentra's rebuttal that 0.974 vs 0.956 compares different denominators, so rivals overplayed "worse than Bank A". The concession stands, though: the join adds zero rings.

**The passport is inert,** and the advocate admits it.

**Merchant safety is not attributed.** 0 of 300 hubs reach freeze+, but no ablation ties that to `core/reasons.py`.

**The headline does not come from the core idea.** The 98.6% split_shared catch rate comes from per-account LightGBM. Precision at freeze needed a post-hoc hold rule.

### MuleGuard: 5 (rank 4)
**Central idea.** An explainable, label-free scorecard that subtracts named innocent shapes. It is clearly what produces the results.

**What its data shows.** `v3_20_worlds/benchmark.txt`, scenario `hard`:
- scorecard: precision 0.929 and 86% of rings caught;
- pass-through rule: precision 0.220;
- busiest-account baseline: precision 0.016.

That is strong evidence against the volume confound.

**What its own ablations show** (`v3_revised_scorecard/ablation.csv`), which no advocate raised:
- Disabling M1 (retail hub) changes precision by -0.006. Disabling M2 (payroll) changes it by 0.000.
- The precision lever is M3, the simulator-written salary marker: precision falls 0.946 to 0.890 without it.
- Disabling R5 (cross-bank spread) *raises* precision to 0.984 and costs only 0.033 recall.

So neither FIN06-specific part of the idea (cross-institution, merchant reductions) is shown to matter. Supervised baselines also beat it. I accept MuleGuard's disclosure of that, but it does weaken the "label-free is enough" thesis.

### SENTRY: 4 (rank 5)
**Central idea.** "What does a bank miss when it sees only its own customers?" It is perfectly framed, and the README table shows it works directionally on the same 2,000 accounts:
- recall 7% to 19%;
- ROC-AUC 0.892 to 0.931;
- rings matched one-to-one 1 to 6;
- CAL 1 to 5 and CBL 0 to 2, the cross-bank typologies.

This is the clearest account-level sharing lift in the field, and I accept the advocate's point that the strict Hungarian metric makes the 1-to-6 figure meaningful.

**But the idea is not coherent end to end.**
- RBF has a dedicated graph detector (README l.306), yet scores 0/19 in both views. DMR scores 0/13.
- At the shipped threshold, 81 of 100 mules are missed.
- The merchant claim (0/180) is vacuous when so little fires. At threshold 48 there are 8 false positives, with no breakdown by type in the README.

**The evidence base is thin.** Everything comes from one seed, with no committed result file. CHAKRA's charge that the figures are "unbacked" under Arena rule 1 lands. SENTRY's own concession confirms it.

### MND: 3 (rank 6)
**Central idea.** Strictly-before streaming structural features (fan-in and fan-out bursts, u-turns), rolled up to accounts, plus burst concentration (`scoring.account_queue`: `risk * log1p(value) * concentration`) to push down whales.

**What holds.** The idea is coherent, and the leakage test (`test_prior_features_use_no_future_info`) proves the streaming claim.

**What is missing.**
- It has no cross-institution insight. Banks are an ID prefix, and there is no visibility experiment. I reject MND's rebuttal that `cross_bank_flow` (one SQL aggregate) is a cross-bank idea.
- The merchant half is evidenced only by "two in ten to six in ten" at the top of the queue (README l.83). That is n=10, with no result file, and the author calls it "a first step, not a solution".
- The figures are committed (`git ls-files` confirms; the MuleGuard and MuleScope `.gitkeep` attacks were false and were retracted). They are pictures, though, and PR-AUC 0.037 cannot be re-derived here.

### CHAKRA-DPI: 2 (rank 7)
**Central idea.** Detect cross-bank pass-through on a relay that sees only tokens, with banks computing sensitive features locally.

**Its own model refutes the idea.** `data/models/baseline_lr.json` gives these coefficients: `v_p` (pass-through velocity) **0.0**, `h_out` 0.012, `z_dormancy` 0.475. That means:
- detection rides on a feature computed inside the bank's own vault;
- the cross-bank graph contributes nothing;
- `detection_metrics.json` `unjoined_bank_comparison` shows a "systemic recall degradation" of only 0.0015 when two banks are excluded.

So sharing measurably does nothing.

**The merchant "0 alerts" is vacuous** at 10-12% recall. The model was trained on 14 positives.

**What I accept, and why it does not lift the score.** The rebuttal's PR-AUC point (0.188, against 0.0196 for random) is fair against "near random". It does not rescue the core idea. The advocate conceded V_p in full. The plumbing is real, but it is not this criterion.

## Debate notes

**The attacks that landed hardest:**
1. **CHAKRA's V_p = 0.0.** Its own model card confirms it, and it is fatal to a pass-through relay thesis.
2. **"Sharing adds no detection", against Axentra and MuleScope.** It is true in both cases, conceded by both, and both moved their claim to ring-level value. MuleScope's ring evidence (2 fragments to 9 rings) supports that shift. Axentra's join shows no ring-level gain either; only its links do.
3. **SENTRY: 19% recall, with DMR and RBF at 0.** It shows the sharing lift is measured on a detector that mostly does not fire.
4. **MuleGuard: no silo A/B.** This is fair, and its own R5 ablation (which I found) makes it worse.

**Advocates who lost credibility:**
- **MuleGuard and MuleScope** asserted that MND's `docs/img/` held only `.gitkeep`. That was false, and both retracted it.
- **MND** claimed to be the "only contestant at bank scale" (Axentra has 2.4M transactions). It also titles IBM's synthetic data "real".
- **MuleTrace** quoted the no-cross-bank ablation on `eval_heldout` (recall falls to 52%) but not the `challenge_blind` reversal, where the cross-bank family *lowers* F1 by 0.10. It also called a blind generator in the same `simulator.py` "independently written" (caught by SENTRY).
- **CHAKRA's** opening claimed it "does each" FIN06 item, then conceded there is no cluster view. Its eval report labels ROC-AUC 0.59 a "PASS".
- **Axentra** was stretched rather than dishonest. Its rebuttal on the different denominators was correct, and rivals' "join is worse than Bank A" was overplayed. But its thesis ("Spread it across banks. Still caught") credits a join that its own data shows adds nothing.
- **Several rivals** treated MuleScope's "36% to 100%" as a detection result. MuleScope's own README never claims that, so I did not penalise it for others' misreading. I did discount the figure.

SCORES_JSON: {"Axentra":6,"SENTRY":4,"MuleGuard":5,"MuleScope":7,"MuleTrace":8,"CHAKRA-DPI":2,"MND":3}
