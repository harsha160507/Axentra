# Judge 1: Problem-Statement Fit (FIN06)

Yardstick: how literally and completely each repo answers the official FIN06 text. The six items are (a) flow across accounts AND institutions, (b) legitimate high-volume merchants handled explicitly, (c) a synthetic graph with legit hubs and planted patterns, (d) risk scores with reason codes, (e) cluster visualisation, (f) measured precision, recall and false positives. Extras (privacy plumbing, attackers, workflow) count only as tie-breakers. Detection quality matters here only where it decides whether "score risks" and "measure P/R/FP" are actually met, not merely attempted.

## Score table

| Repo | Score (1-10) | Rank | One-line verdict |
|---|---|---|---|
| Axentra | 9.0 | 1 | Meets all six items with code and committed result files: a real bank boundary, 300 measured lookalike hubs, a ring SVG view, and P/R/FPR with intervals. Only 2 banks, and reason codes are padded. |
| MuleScope | 8.5 | 2 | Tight end-to-end answer: 5 banks, deliberate lookalikes plus a mitigation ablation, 2D/3D cluster views, P/R/FP over 5 seeds. Toy scale, and results are terminal output rather than committed files. |
| MuleTrace | 8.0 | 3 | Every item present: 4 banks with settlement hubs, a merchant-FP column and a home-vs-shared A/B, all in a committed JSON I verified. Tiny cohorts and no ring metric. |
| SENTRY | 7.5 | 4 | Every item is built, including FP by account type and a silo A/B. But the shipped scorer catches 19% of mules, and 2 of 6 planted typologies score 0%. |
| MuleGuard | 7.0 | 5 | Best measurement of P/R/FP and strong legit-role modelling. "Institutions" are only labels in one pooled view, with no single-bank comparison. |
| CHAKRA-DPI | 5.0 | 6 | Synthetic 5-bank ledger, merchant surge cohort and RC_* codes, but no cluster detection or visualisation (the subgraph is shown as a table), and recall is about 10%. It was written for a different brief. |
| MND | 3.5 | 7 | Third-party IBM data in one pooled graph. It plants no legit hubs of its own, has no cluster view and no merchant-FP breakdown, and calls the merchant problem "open". |

## Per-repo reasoning

### Axentra: 9.0
**(a) Cross-institution flow.** Two banks with a real boundary (`xbank/join.py`). `results/crossbank_table.csv` compares each bank alone against the join.

**(b) Legit merchants.** Explicit: 0/300 lookalike merchant hubs reach freeze+ (`results/attacker_table.csv`, `merchant_hub_*`). Counter-evidence checks live in `core/reasons.py`.

**(c) Planted patterns.** `gen/generator.py` plants multiple typologies, including a held-out one.

**(d) Reason codes.** `_cite` (`core/reasons.py:233`) attaches transaction IDs to each code.

**(e) Clusters.** A real SVG ring view (`ui_web/app.js` `loadRing`, `#ring-svg`) with links on and off. `results/spine_demo.md` shows R172 rejoined as FR0077.

**(f) P/R/FP.** `results/metrics.csv` has precision, recall and FPR with intervals, and marks the FPR target as missed.

**Advocate arguments.**
- I accept the rebuttal's denominator point: `p6_eval_summary.md:54` defines each "alone" row over that bank's own rings. That makes "joined is worse than Bank A alone" a mis-reading by five rivals.
- I accept MuleScope's attack on reason codes: only 424 of 2,980 flags have 3 or more codes that actually fired (`results/p2_score_summary.md:28`). The rest are filled up to 3, although they are marked.
- Two banks is the minimum case of "institutions".
- The inert passport is irrelevant here, because merchant safety is measured without it.

### MuleScope: 8.5
**(a) and (c).** `src/engine/generate.ts` builds 5 banks. It plants six typologies alongside payroll, utility, aggregator and flatmate-cycle lookalikes, which is the most deliberate (c) in the field.

**(b) Legit merchants.** Mitigating codes M01-M04 (`src/engine/score.ts:31-64`). The `withoutMitigations` ablation measures the merchant clause directly: false alarms double when mitigations are removed.

**(d) Reason codes.** R01-R10, each with an evidence sentence.

**(e) Clusters.** 2D and 3D cluster views (`src/ui/GraphView.tsx`, `Scene3D.tsx`, `RingList.tsx`).

**(f) P/R/FP.** `metrics.ts` and `Evaluation.tsx`.

**Cross-institution.** `silo.ts` turns other banks' accounts into `OUTSIDE`, so the silo-versus-shared comparison really is per bank.

**Advocate arguments.**
- I accept its rebuttal that the tokens do not affect any metric.
- I reject "no tuned-on-the-test numbers": TH=45 is hand-set on the same generator.
- Weaknesses: 10 rings per world, and no committed result file. `node_modules` is absent here, so I could not re-run the numbers myself. I rely on the advocate's re-run and the README.

### MuleTrace: 8.0
**(c) Planted hubs and patterns.** `backend/app/simulator.py` places a `settlement_hub` in each of 4 banks (lines 460 and 631), along with `hard_legit_*` merchants and planted fan, loop and low-signal patterns. That is the brief's "legit hubs" taken literally.

**(f) and (b) measured.** I verified `data/eval_results.json` myself. The shared, gated mode gives P 0.946/1.000/0.923/0.781, and `merchant_false_positives` is 0, 0, 0 and 1 across the four cohorts. A home-bank versus shared A/B is also reported, budget-matched.

**(d) Reason codes.** Typed codes carry evidence transaction IDs, including a negative `MERCHANT_CONTEXT_OFFSET`.

**(e) Clusters.** `NetworkExplorerView.tsx` provides force and swimlane layouts, and screenshots are committed.

**Advocate arguments.**
- I accept the attacks on size (231-294 accounts) and on the lack of a ring-recovery metric.
- I accept that "1/72" frames the false positives narrowly, though FP=10 was shown in the same line.
- I reject "the local arm is starved": the rebuttal's budget-matched local graph reaches P 0.763, which is a fair arm.
- SENTRY is right that the "independent blind generator" is the same author's function.

### SENTRY: 7.5
**Structurally the most literal mapping.**
- Six typologies, with CAL and CBL hopping banks (`backend/app/generator/mule_patterns.py`).
- Payroll, merchant and remittance hubs (`legitimate_patterns.py`).
- 13 reason codes.
- Louvain clusters drawn in Cytoscape (`frontend/src/components/comparison/ClusterGraph.tsx`).
- False positives broken down by account type (`services/evaluation_service.py:493`), with merchants at 0/180. That is clause (b) measured exactly.
- A single-bank versus shared A/B.

**Where it falls short of "score risks".** The README results table (lines ~425-450) shows recall of 19% at the shipped threshold. DMR and RBF score 0/13 and 0/19 even with sharing, and 6 of 23 rings are structurally matched. Planted patterns the scorer cannot see weaken (c) and (d) in practice.

**Evidence.** Everything comes from one seed, and there is no committed result file.

**Advocate arguments.**
- I accept "strictest ring metric" as a statement about the metric, not about performance.
- I reject the opening's "only contestant that builds every one", since Axentra, MuleScope and MuleTrace also do.
- I reject "the 2,000-account cap" as a scale argument here (it is a demo setting), but it has no bearing on fit.

### MuleGuard: 7.0
**What it delivers.**
- Strong on (b) and (c): eight legit roles with lognormal busy merchants (`muleguard/generator.py:28,248`), six ring kinds, and explicit reductions M1 and M2.
- (d): R1-R8 and M0-M3 come with plain-English text.
- (e): a flow-ordered ring graph (`dashboard/graph.py`, `docs/images/network.png`).
- (f): the best measurement in the field. `docs/results/v3_20_worlds/benchmark.csv` covers 20 worlds against budget-matched baselines, and `fp_by_role` is at `evaluate.py:310`.

**Where it falls short on (a).** Five banks exist (`config.py:42-43`) and rings report `bank_list`, but this is one pooled view. No experiment shows what a single institution misses, and dropping R5 "cross-bank spread" costs only 0.033 recall. I accept the rivals' attack that cross-institution is cosmetic to its results.

**Advocate arguments.**
- I reject "the brief does not require a silo". The brief's opening problem sentence is cross-institution flow, and MuleGuard treats it most thinly of the synthetic entries.
- The advocate earned credibility by correcting its own `.gitkeep` claim.

### CHAKRA-DPI: 5.0
**What it delivers.**
- (a) and (c) are real: a 5-bank synthetic ledger with 74.1% cross-bank transactions (`docs/generated/sim_summary.md`) and planted layering and dormancy scenarios (`src/simulator/scenarios.py`).
- (b) is explicit and measured: a kirana Durga-Puja surge cohort with 0 alerts (`docs/generated/eval_report.md` §3).
- (d) is good, with exculpatory codes (`src/risk_service/explainer.py:173-242`).

**Where it fails.**
- (e): there is no ring or community detection. The "2-Hop Graph Neighborhood" is an HTML table (`ui/views/view2_war_room.py:212-235`).
- SENTRY's catch is confirmed: the "CRITICAL ILLICIT MULE RING" badge is hard-coded scenario text (`ui/data_service.py:159-172`).
- (f) is measured, but recall of 10-12% and ROC-AUC 0.5948 mean the "score risks" item is barely met.
- The cohort size is reported three different ways (433, 267 and "350+"). The README header targets SFIC "Disaster Management", not FIN06.

**Advocate arguments.** I credit the honest concession on (e). I reject the opening thesis line that it "does each of these", which its own concession contradicts.

### MND: 3.5
**On data.** I accept the rebuttal that IBM HI-Small is synthetic, with planted typologies, so it is not "real data". It is, however, someone else's graph. MND plants no legit hubs of its own, and its mock lacks them, as the rebuttal admits.

**(a) Cross-institution.** Banks are key prefixes in one pooled graph (`src/aml/aml_data.py`). `cross_bank_flow` is a reporting aggregate (`sql/investigation.sql:121-130`), not detection under an institution boundary.

**(b) Legit merchants.** No merchant-FP measurement. The README calls the merchant/mule separation "the central open problem"; the concentration term in `scoring.account_queue` is a partial fix.

**(d) Reason codes.** Present (`scoring._reasons`).

**(e) Clusters.** `candidate_networks` returns a table, with no visualisation.

**(f) P/R/FP.** Measured at a budget (precision about 3.4% by its own arithmetic). Only figures and the README back these numbers. I verified that both PNGs are committed (`git ls-files`), so the `.gitkeep` attack failed.

**Advocate arguments.** Its "only contestant at scale" claim is false: Axentra has 2.4M transactions.

## Debate notes

**Attacks that landed hardest on fit.**
1. **SENTRY, 19% recall and DMR/RBF at 0/13 and 0/19.** Brought by everyone and verified in the README. It turns a complete feature list into a partially working one.
2. **CHAKRA, no cluster output.** Conceded, and the attack sharpened when SENTRY showed the ring badge is hard-coded UI text.
3. **MuleGuard, no single-bank comparison.** Its R5 ablation (-0.033) shows institutions barely matter to it.
4. **MND, no planted legit hubs of its own, no merchant-FP breakdown, no cluster view.**
5. **Axentra, padded reason codes** (424 of 2,980). MuleScope's catch, and accurate.

**Attacks that misfired.**
- **"Axentra's join is worse than Bank A alone"** (SENTRY, MuleGuard, MuleScope, CHAKRA, MND). It compares rates over different denominators (`p6_eval_summary.md:54`). The weaker point, that the join adds no rings, stands but does not bear on fit.
- **"MND's `docs/img` holds only `.gitkeep`"** (MuleGuard, MuleScope). False; both later retracted it.
- **"MND uses real data"** (several advocates). IBM HI-Small is synthetic.

**Credibility.**
- **Lost credibility:**
  - CHAKRA-DPI: its thesis claims all items, then concedes (e); its eval report labels ROC-AUC "PASS"; and the UI ring badge is hard-coded.
  - MND: it claimed "the only one at bank scale" and "rivals evaluate on 231 to 2,000 accounts".
  - SENTRY: "the only contestant that builds every one".
  - MuleScope: "no tuned-on-the-test numbers" and "keyed-hash".
- **Gained credibility by self-correcting:** MuleGuard and MuleScope (the `.gitkeep` retraction), and CHAKRA's correction about MND being multi-bank.
- **Held up best under my spot-checks:** MuleTrace's committed JSON matched its brief exactly, and Axentra's result files matched its brief.

SCORES_JSON: {"Axentra":9.0,"SENTRY":7.5,"MuleGuard":7.0,"MuleScope":8.5,"MuleTrace":8.0,"CHAKRA-DPI":5.0,"MND":3.5}
