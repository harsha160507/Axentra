# MuleTrace: Opening Brief (Round 1)

## Thesis

The official FIN06 text asks for six things: cross-institution flow, legitimate high-volume merchants that look like anomalies, a **synthetic graph with legitimate hubs and planted patterns**, **risk scores with reason codes**, **cluster visualization**, and **precision / recall / false-positive measurement**. MuleTrace was built around exactly that brief, and the "merchant vs mule" confusion is its central design problem. Every simulated world contains per-bank **settlement hubs** and several kinds of honest-but-suspicious merchants. The same frozen policy is measured on four cohorts, including an independently generated blind cohort, with merchant false positives reported as their own column. It is also the only entry that runs a deployed home-bank-vs-shared A/B for every account, against a frozen operational policy that runtime and evaluation share in one function. Other entries go deeper on one axis (privacy plumbing, real data, multi-seed statistics). MuleTrace covers all six items of the brief end to end, in code, with a committed result file.

## Case on each criterion

### 1. Problem-statement fit
- **Synthetic graph, legitimate hubs, planted patterns:** `backend/app/simulator.py` creates a `settlement_hub` account in every one of 4 banks (lines 460, 631). It adds legit merchants, `hard_legit_flash_sale` (472), `hard_legit_new_sparse`, `hard_legit_rapid_settle`, `hard_legit_wholesale` (645–653), and planted fan, loop, low-signal and merchant-fronted mule patterns (500–545, 734).
- **Merchants vs anomalies:** merchant FP is a first-class metric in every row of `data/eval_results.json`: 0/21, 0/24, 0/23 and 1/25 under the operational policy. Pooled held-out plus blind: **1/72 merchant FP**, TP=99 FP=10 FN=15 (EVALUATION_REPORT.md §3.1).
- **Reason codes:** `scoring.py` emits typed codes per family: `RAPID_PASS_THROUGH`/`PASS_THROUGH_RATIO` (l.81), network (l.142), concentration (l.188), velocity (l.224), `CROSS_BANK_RELAY` (l.253) and a negative `MERCHANT_CONTEXT_OFFSET` (l.288), each with points and evidence tx IDs.
- **Cluster visualization:** `evidence.py::build_cases` groups elevated accounts into connected-component cases. The Network Explorer has force and Bank-Swimlane layouts, with newly revealed cross-bank edges drawn dashed (`frontend/src/features/network/NetworkExplorerView.tsx`, screenshots `docs/screenshots/03_network_reveal.png`, `04_network_swimlanes.png`).
- **P / R / FP:** `evaluation.py` reports P/R/F1 plus merchant FP for 5 methods (local rules, local behavioural, local graph, shared graph, Isolation Forest) under two policies.

### 2. Novelty
- **Cross-Bank Evidence Reveal** (`novelties.py::compute_evidence_reveal`). Each account's score is decomposed per family between home-bank and shared scopes, with reconciliation error 0, and it supports **partial bank subsets** (`graph.py::build_snapshot_graph`, scope `'INDUS,SOVRN'`). No rival lets you ask "what if only 2 of 4 banks collaborate?"
- **Early Detection Timeline** (`compute_cohort_detection_summary`). Under the frozen policy on `eval_heldout`, 19 mules are detected only by the shared view, 0 only locally, and 8 by neither. Undetected cases are counted as censored rather than given invented lead times.
- **Blind Merchant Challenge** (`novelties.py` l.433–620): volume-matched mule/merchant pairs with names, types and labels hidden until the analyst commits.
- **Minimal Evidence Packet** (`build_evidence_packet`): an allowlisted bank-to-bank JSON with `TOK-*` pseudonyms and opt-in fields.

### 3. Scalability
- `benchmark_1k`: 1,006 accounts / 10,285 tx, **median 309.53 ms, p95 390.12 ms** for graph build, features and scoring (`eval_results.json → evaluations.eval_heldout.benchmark`).
- Feature extraction is windowed and linear-ish: sliding-window bursts (`features.py::_max_window_count`) and FIFO pass-through matching (`_compute_pass_through`). Scope filtering is a single pass over time-sorted transactions (`graph.py` l.83–100).
- Deployed as a stateless FastAPI app behind Vercel (`api/index.py`, `vercel.json`), plus a `Dockerfile`.

### 4. Core idea
"Same detector, two visibilities, one frozen policy." `policy.py::classify_risk` (≥65 **and** ≥2 independent families of strength ≥0.25) is imported by both `scoring.py` and `evaluation.py`, so what the demo shows and what the metrics measure cannot drift apart. Its value is measured: the shared graph reaches F1 88–91% against 52–66% for the *stronger* local behavioural baseline on three held-out seeds. The ablations show which families carry the load. Without pass-through, recall on `eval_heldout` falls to 8.7%. Without network structure it falls to 23.9%, and without cross-bank context to 52.2% (`eval_results.json → ablations`).

### 5. Viability
- Interpretable additive scorecard with family caps (`policy.py` l.17–22). No labels are needed to score.
- Ground truth stays isolated: `data_store.py` l.300 marks the label accessor eval-only, and `test_ground_truth_absent_from_normal_apis` enforces it.
- Engineering hygiene backed by 15 tests in `backend/tests/test_engine.py`: strict bank-visibility (`test_strict_bank_visibility_and_no_shared_leak`), money-flow conservation (`test_chronological_flow_ledger_conservation_and_convergence`), input validation without 500s, and two-process determinism under different `PYTHONHASHSEED`s (`determinism_check.identical: true`).

### 6. Practical value
An analyst gets a case list, per-account reason codes with transaction evidence, and a money-flow trace that conserves paise exactly (`evidence.py::trace_money_flow`). They also get CSV case export (`export_case_csv`), session-scoped analyst notes, and a privacy-minimised packet to send to the counterpart bank. All of it is in a working, deployed UI (`frontend/src/features/*`).

## Attacks on each rival

### Axentra (host)
1. **Two banks, not a network of institutions.** `gen/config.yaml` defines `banks: {A: ..., B: ...}`, and the README says "Two simulated banks". A two-party join is the easiest possible version of "multiple institutions"; MuleTrace has 4 banks and partial-subset collaboration.
2. **Its merchant defence is admitted to do nothing.** README: "The merchant passport had no measured effect on bands: passports on and off give identical curves on this data."
3. **Post-hoc rule after seeing the test month.** README: the "hold rule" was added "after seeing" precision of 73.6% and FPR of 5.4%, and FPR still misses its target (2.6% vs 1%).
4. **Supervised LightGBM on its own synthetic labels.** It learns the generator. MuleTrace's scorecard uses no labels.

### SENTRY
1. **Recall of 19% at its default threshold** (README results table, threshold 70), and 0/13 DMR and 0/19 RBF mules are caught even with sharing. Its best F1 (68.3% at threshold 48) is labelled "in-sample" by its own README.
2. **Rings: 6 of 23 structurally matched** in the shared view. That is a weak outcome, not "the strongest ring evaluation".
3. **"Privacy" is a central pool:** `services/data_access.py` says "shared: every bank's transactions pooled, account IDs replaced by HMAC pseudonyms". One operator holds one key, and the default is `pseudonym_secret = "dev-only-change-me"` (`core/config.py` l.32).
4. **One simulation, one seed (42).** There is no held-out world. MuleTrace freezes its policy on `eval_dev` and reports two unseen seeds plus an independent blind generator.

### MuleGuard
1. **No cross-bank A/B at all.** Its own limitations section says "Not privacy-preserving. The prototype assumes one shared view of all banks' transactions." It never measures what a single bank would see, which is the heart of FIN06.
2. **The headline depends on victim fraud reports.** Signal R3 "Funds from reported fraud" (`muleguard/scoring.py` l.89) is worth 25 points. The README admits a payroll-mimic ring "scores about 24 … and are missed" when no victim has reported.
3. **The held-out tests are contaminated, by its own account.** The data was made harder "after seeing held-out results", and a detector change was made after that, so "hard and shifted … are no longer clean held-out tests" (README, Honest limitations).
4. **Its v1 had precision 1.000 with zero false alarms** because honest forwarders were all salary-funded. That shows its merchant/lookalike modelling was an afterthought.

### MuleScope
1. **Its own silo table shows sharing barely matters for detection:** recall is 0.90 alone vs 0.92 shared (README, "Why sharing matters"). The 36%→100% figure measures ring *coverage*, not detection.
2. **Only 10 planted rings per world,** and the low-and-slow ring is missed in every seed (README Results).
3. **No committed result artefact.** The numbers are printed to a terminal by `npm run eval` / `scripts/silo.ts`. MuleTrace commits `data/eval_results.json` with a determinism check.
4. **Browser-only TypeScript engine with no backend** (`src/engine/*`). The "shared" view is every bank's data loaded into one page, with no packet or minimisation story.

### CHAKRA-DPI
1. **Detection barely beats chance:** ROC-AUC **0.5948**, priority recall **10.26%** (README l.215–218).
2. **The model is propped up by one feature.** Its README says clipping `Z_dormancy` to [-10, 10] "drops mule detection recall on the test split from 10.26% to 0.0%".
3. Plumbing (vaults, HSM mock, notices) is depth beyond the brief. The arena rules say it does not substitute for the core items, and the core here does not work.

### mule-network-detection (MND)
1. **Single institution, real (IBM) data.** The arena text says these "depart from the suggested setup". There is no cross-bank view and no synthetic graph with planted hubs.
2. **Weak transaction-level detection:** PR-AUC **0.037**, typology recall of 27–51% (README Results).
3. **It admits it has not solved the merchant problem:** "Telling mules apart from legitimate high-throughput accounts is the central open problem here." That problem is exactly half of the FIN06 problem statement.
4. **The data is not in the repository** (`data/aml/` holds only a README), so the headline cannot be reproduced offline. The mock's PR-AUC of 0.99 is disowned by its own author.

## Honest concessions

- **Small worlds.** Each evaluation cohort has about 230–295 accounts and 25–46 planted mules (`account_count`, `total_positives` in `eval_results.json`). *Answer:* the policy was frozen on `eval_dev` and then tested on two unseen seeds and an independently written blind generator, all reported with raw TP/FP/FN. Small but honest beats large but in-sample (SENTRY) or contaminated (MuleGuard).
- **The "shared" scope is a central pool, not cryptographic privacy.** `graph.py` gives `shared` all transactions, and the packet's SHA-256 is "checksum integrity only" (README disclaimer). *Answer:* the brief asks for detection and measurement, not privacy-enhancing technology. MuleTrace still minimises what is shared (`build_evidence_packet`) and states this limit openly.
- **The merchant-context offset adds almost nothing under the operational policy.** The merchant ablation gives identical F1 and merchant FP on dev and both held-out seeds, and only 0.862→0.877 F1 on `challenge_blind` (`merchant_ablation` in `eval_results.json`). *Answer:* the protection comes from the ≥2-independent-families gate. Under the ungated 55-point cutoff, local rules flag 22–24 of 23–25 merchants (EVALUATION_REPORT §3.2), while the gated shared graph flags 0–1.
- **Account-level metrics, no ring-matching score.** *Answer:* `build_cases` produces ring cases, and the timeline counts shared-only detections. We concede that a formal ring-recovery metric is missing.
- **Mid-run author claims.** The README's "Signature Novelties" wording is promotional. Judges should weigh the committed `eval_results.json` numbers cited above, not the adjectives. Our weakest figure is precision of 78.1% on `challenge_blind`, which the report itself discloses.
- **I could not run the tests in this sandbox** (`fastapi` is not installed). The 15 tests exist in `backend/tests/test_engine.py`, but I am not claiming here that they pass.
