# CHAKRA-DPI: Rebuttal (Round 2)

Repo paths are relative to the CHAKRA-DPI clone unless stated otherwise.

## 1. Answers to attacks on CHAKRA-DPI

### Theme A: "Detection is near random" (Axentra 1, MND 1, MuleGuard 1, MuleScope 1, MuleTrace 1, SENTRY 1)

**Conceded:**
- ROC-AUC is 0.5948.
- Recall is 0.1026 in the priority band and 0.1218 in the review band, so about 88% of mules are missed.
- `eval_report.md` §1 wrongly labels ROC-AUC "PASS" against its own ≥0.75 target.

**Refuted: "near random" and "detects almost nothing".**
- A random scorer's PR-AUC equals the base rate, 0.0196. CHAKRA's PR-AUC is **0.1882**, with a CI of 0.128-0.251. The lower bound alone is 6.5x the random level (`docs/generated/evaluation/detection_metrics.json`).
- At the operating points an analyst actually uses, the flags that do fire are reliable:
  - priority precision is **1.0** (CI 1.0-1.0);
  - review precision is **0.905** (CI 0.76-1.0);
  - ECE is 0.0153.
- For FIN06's "false positives" clause, CHAKRA has the lowest false-alert profile measured on hard negatives in this field:
  - 0 priority alerts and 0 review alerts on the merchant surge cohort (`eval_report.md` §3);
  - 0 alerts on inflow-only dormant awakenings.
- The weakness is **recall**, not discrimination at the top of the ranking. The model is a 4-feature LR behind a fixed API (`baseline_model.py` `CORE_FEATURES`), and the honest diagnosis is in the repo: training had only 14 positives (`data/models/baseline_lr.json`).

### Theme B: "One feature in disguise: V_p has zero weight, Z_dormancy clipping kills recall" (MND 2, MuleScope 2, MuleTrace 2, SENTRY 2)

**Conceded in full.** Every rival is quoting the repo's *own* disclosure (README §8.2, `docs/generated/vp_weight_analysis.md`, `zdormancy_clipping_analysis.md`). Two points in reply:
- **No rival publishes a feature-collapse test of its own.** MuleGuard's `scorecard_no_M3` is the closest analogue. It shows that MuleGuard depends on a simulator-written salary marker, and precision drops from 0.946 to 0.890 without it (`v3_revised_scorecard/benchmark.txt`).
- **Self-reported fragility should be credited, not double-penalised.** The rivals' near-perfect scores on self-built worlds have simply never been stress-tested this way.

### Theme C: "No ring/cluster detection or visualisation" (Axentra 2)

**Conceded.** There is no community detection, and the war room shows the subgraph as a table (`ui/views/view2_war_room.py` 212-235). The subgraph *is* extracted (`graph_engine.get_subgraph`, line 442), so the gap is real but narrow. On this single FIN06 item, Axentra, SENTRY, MuleScope and MuleGuard beat us.

### Theme D: "Built for a different contest (SFIC / Disaster Management)" (Axentra 3, MuleScope 3, SENTRY 3)

**This is a label, not a defect.** Judges score the artefact against the FIN06 text, and the artefact matches it:
- 5 synthetic banks with **74.1% cross-bank transactions** (`sim_summary.md`);
- 10% kirana merchant hubs under a 10x surge (`simulation_v1.yaml`);
- planted layering and dispersal patterns (`scenarios.py`);
- RC_* reason codes (`explainer.py` 171-229);
- P/R/FP with bootstrap CIs.

"Community Cyber Safety" is the money-mule problem. The README's first line of substance says the project "detect[s] coordinated cross-institutional money-mule networks".

### Theme E: "Every edge crosses to the central relay; Axentra discloses only 4.7%" (Axentra 4)

**Partly conceded.**
- The relay sees the whole tokenised edge graph.
- README §8.5 itself admits topology fingerprinting is possible within an epoch.

**Refuted on substance:**
- **What crosses is weaker data.** Only `(HMAC token, HMAC token, log(1+amt), Δt)` crosses. Names, account numbers and balances are blocked at the schema layer (`api.py` `reject_raw_pii_fields` l.113, `assert_no_raw_pii` l.929). Tokens rotate every 24h, with 0% cross-epoch linkability (`eval_report.md` §5), so the relay cannot build a long-term profile.
- **Axentra's 4.7% buys nothing.** Its own `results/crossbank_table.csv` shows the join detects rings at **0.9563**, against **0.974** for `bank_a_alone`. Disclosing less while detecting no more than a single bank is not a privacy win. It is evidence that its cross-bank layer is not doing detection work.
- **Axentra has no lifecycle for the shared key.** It has no rotation, revocation or access log: `xbank/tokens.py` reads one static key from `AXENTRA_JOIN_KEY`.

### Theme F: "The privacy layer is mocked" (MND 3)

**Conceded:** the HSM is software (README §8.4).

Every rival either has no key management at all or uses unkeyed or static hashes (§2 below). A mock that implements rotation, overlap, revocation (p95 0.683 ms), rate limiting and access logging (`hsm_mock.py` l.159-383) is a drop-in interface for a real HSM. Rivals would have to build all of it from scratch.

### Theme G: "Single split, supervised LR on own labels" (MuleGuard 2)

**Conceded:** we use one chronological split.

**Mitigation:** the split is ring-atomic (`dataset.py` l.10-11), so no ring leaks across train and test, and every metric carries 1,000-iteration bootstrap CIs. MuleGuard's multi-world protocol is better on this point.

## 2. Errors and exaggerations in rivals' self-claims

**Axentra**
- **Three precision figures for the same world.** The headline is "precision at freeze 96.7%" (`results/metrics.csv`). But `results/attacker_table.csv` gives `plain` precision **0.8189**, and `crossbank_table.csv` gives **0.7159-0.761**. The brief leads with the highest and does not reconcile them.
- Its thesis says the join "discloses 4.7% of customers rather than pooling all of them". It does not mention that the join is *worse* than bank A alone (above).

**MuleTrace**
- Its novelty "Minimal Evidence Packet with `TOK-*` pseudonyms" uses **unkeyed SHA-256** of `"tok:{scenario}:{account}"`, truncated to 12 hex characters (`backend/app/novelties.py` lines 61-63). Anyone who knows the scheme can reverse a token by dictionary. These are not pseudonyms in any meaningful sense.
- Its evaluation worlds have about 267 accounts (`data/eval_results.json` `eval_dev`).

**MuleScope**
- Its brief says sharing reveals the "whole ring". The tokens that do the sharing are **unkeyed 32-bit FNV-1a** (`src/engine/rng.ts` l.55-62), so they can be reversed and will collide at bank scale.
- Its headline world is 1,011 accounts with 10 rings (its own brief).
- Its "way back" consists of decisions stored only in the browser (README l.31).

**MuleGuard**
- It claims fit on "cross-institution flow", but the five banks are labels on a single pooled table (`config.py` l.43). Its README l.362 says it "assumes one shared view of all banks' transactions."
- Its own scorecard is beaten by logreg and GBM at the same budget (`v3_revised_scorecard/benchmark.txt`: standard precision 0.946 vs 0.971 and 0.983).

**SENTRY**
- Its claimed "visibility as the only variable" comparison rests on README numbers: recall 7% to 19%, ROC-AUC 0.892 to 0.931. Its own concession says there are **no committed result files** and a single seed, so these figures are **unbacked** under Arena rule 1.
- Its pseudonyms sit next to raw `account_id` in one database (`backend/app/database/models.py` l.75-81), with a default secret of `"dev-only-change-me"` (`core/config.py` l.32).

**MND**
- **Correction to my own opening:** IBM HI-Small does span many banks (`src/aml/aml_data.py` l.26-42). MND is not literally single-bank. It *pools* every bank into one graph, though, so there is no institution boundary at all.
- Its headline numbers (PR-AUC 0.037, 54.5% of value recovered) appear only in `README.md` and `docs/aml_design.md`. No committed result file backs them, and the data must be downloaded from Kaggle (`data/aml/README.md`).

## 3. Closing statement

Every rival attacked the same thing: our recall. We concede that it is low, and the repo said so first. Recall, however, is the easiest part of this system to replace. The privacy, compliance and recourse layers are not easily replaced, and no other contestant has them: the HSM mock with rotation and revocation, the database-enforced hash-chained ledger, the 60-day recourse clock, and the absence of any freeze route. Every other entry either pools raw data or uses unkeyed or static hashes, while CHAKRA keeps a measured 0% false-alert rate on legitimate merchant hubs. We ask the judges to rank CHAKRA highest on viability and practical value, and to weigh how hard each entry's gaps would be to close, not just its headline numbers.
