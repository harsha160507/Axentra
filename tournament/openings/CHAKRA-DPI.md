# CHAKRA-DPI: Opening Brief (Round 1)

Repo: /tmp/claude-0/s/760021689428/scratchpad/repos/CHAKRA-DPI (paths below are relative to it unless stated).

## Thesis

FIN06 asks for a synthetic cross-bank graph with legitimate hubs and planted patterns, risk scores with reason codes, cluster views, and measured precision, recall and false positives. CHAKRA-DPI does each of these, and it is the only contestant whose cross-bank layer could plausibly face a bank's risk committee. It runs five banks as separate databases, uses epoch-keyed HMAC tokens with rotation, revocation and rate limits, keeps a hash-chained audit ledger, and gives wrongly held customers a 60-day recourse clock. Rivals post higher detection numbers on toy worlds that pool everyone's data in one process. CHAKRA-DPI reports a modest detector honestly and builds everything a real deployment would need around it. Detection weights can be retrained in a week. A trust boundary cannot be added that quickly.

## Case on each criterion

**1. Problem-statement fit.**
- *Cross-institution flow:* the synthetic ledger has 5 banks, 115,599 transactions, and **85,644 (74.1%) are cross-bank** (`docs/generated/sim_summary.md` §2). Three banks participate and two are deliberately "unjoined" (`configs/simulation_v1.yaml`).
- *Legit high-volume hubs vs anomalies:* kirana merchants are 10% of accounts, and there is a scripted Durga Puja **10x volume surge** (`configs/simulation_v1.yaml`, `durga_puja_surge`). They are scored against planted scenarios: 5-hop Konnagar layering, dormant-awakening dispersal, and student pass-through lookalikes (`src/simulator/scenarios.py`, 1,041 lines).
- *Risk scores with reason codes:* `src/risk_service/explainer.py` emits signed contributions and named codes: `RC_HIGH_PASS_THROUGH_VELOCITY`, `RC_DORMANCY_SPIKE`, `RC_HIGH_FAN_OUT_DISPERSAL`, `RC_LOCAL_MERCHANT_PROTECTION` and `RC_LOW_MERCHANT_STABILITY` (lines 171-229). The last two are *exculpatory* codes, so an analyst sees why a merchant was cleared as well as why a mule was flagged.
- *Precision / recall / false positives:* `docs/generated/evaluation/detection_metrics.json` gives precision, recall, F1, Brier, ECE and 1,000-iteration bootstrap CIs on a chronological, ring-atomic test split (`src/risk_service/dataset.py` lines 10-11 prevent ring leakage). False positives are measured per hard-negative cohort (`docs/generated/eval_report.md` §3).
- *Cluster visualization:* partial. `ui/views/view2_war_room.py` lines 212-235 render the neighbourhood subgraph topology as a table (see Concessions).

**2. Novelty.** No rival combines all four of these pieces:
- **Epoch-scoped HMAC with a 24h dual-key overlap window**, so links survive key rotation: `MockHSMService.tokenize_with_overlap` and `measure_linkage_continuity` in `src/token_service/hsm_mock.py`. The reported result is 100% continuity and 0% cross-epoch collision.
- **An "unjoined-bank blind spot" experiment**, which measures what is lost when some banks refuse to join (`detection_metrics.json` → `unjoined_bank_comparison`: 2 mules become unobservable).
- **A PSI-vs-HMAC comparative benchmark** (`src/token_service/psi_benchmark.py`, `docs/generated/psi_vs_hmac.md`).
- **Surgical proportional liens**: restrict only the disputed inflow, not the whole balance. Case SYN-0042 keeps 97.14% of the balance available, and 42.89% of funds are preserved in aggregate (`eval_report.md` §4).

**3. Scalability.** Measured, not asserted (`docs/generated/evaluation/cpu_benchmark.json`):
- **228,949 edges/s** ingest at 50k edges.
- In-memory scoring p99 of **0.159 ms**.
- Full-stack API warm p95 of **172 ms**, covering HTTP, vault SQLite, graph traversal, inference, explanation and persistence.
- A stage breakdown with three profiled hotspots and their fixes.
- A sliding-window graph with eviction (`TemporalGraphEngine.advance_window` / `evict_old_edges`, `graph_engine.py` 237-262), which bounds memory under streaming.

The architecture scales horizontally by design: one vault per bank, a central relay that only ever sees tokens, and CPU only (no GPU).

**4. Core idea.** Detect cross-bank pass-through on a relay that holds no PII, and pair every alert with proportionality so innocent people are not ruined:
- Banks compute sensitive local features (`Z_dormancy`, `M_local`) *inside* their vault (`src/bank_local/local_features.py`).
- Only `(token_u, token_v, log(1+amt), Δt)` crosses the boundary.
- The API rejects raw PII fields at the schema layer (`api.py` `PseudonymousEdgeIn.reject_raw_pii_fields`, line 113; `assert_no_raw_pii`, line 929).

**5. Viability.**
- **152 test functions across 22 test files.** I ran the compliance subset (`test_audit_ledger`, `test_sla_tracker`, `test_notice_engine`) in the arena: **18 passed in 0.23s**.
- Docker and docker-compose, a Makefile, deterministic seeds, and a published re-audit (`REAUDIT_REPORT.md`) listing found-and-fixed P0/P1 bugs.
- A model card, threat model (STRIDE), ADRs, and a traceability matrix in `docs/`.
- The append-only ledger is enforced at the database layer, not just in Python: SQLite `ABORT` triggers on UPDATE/DELETE (`src/init_dbs.py` lines 255-280) plus a hash chain verified by `AuditLedger.verify_chain` (`audit_ledger.py` line 200).

**6. Practical value.** CHAKRA-DPI is the only contestant built around the analyst's legal duty and the victim of a false freeze:
- **No freeze routes exist.** The middleware returns 404 for any `freeze/lien/block/debit/hold/restrict` path (`api.py` lines 540-547). Humans decide.
- Every Refer/Clear decision is hash-chained.
- A **60-day statutory SLA tracker** covers the d20 customer-explanation window, d30 bank determination and d60 resolution (`src/compliance/sla_tracker.py`).
- A **grievance log** (`AuditLedger.append_grievance`) gives wrongly held customers a way back.
- **Customer notices in English, Bengali and Hindi** (`configs/notice_templates/*.json`).
- **Calibrated probabilities** (ECE 0.0153), so a score band means what it says when an officer justifies a hold.

## Attacks on each rival

### Axentra (host)
1. **Its cross-bank join adds nothing measurable.** In `results/crossbank_table.csv`, `bank_a_alone` detects rings at **0.974**, while `joined_passports_on` detects at **0.9563**, which is *lower*. The headline privacy-preserving join does not beat a single bank alone.
2. **The "merchant passport" has no measured effect.** `joined_passports_off` and `joined_passports_on` are identical in every column (`crossbank_table.csv`). `merchant_hub_passports_off/on` are both 0.0 in `results/attacker_table.csv`.
3. **It misses its own false-positive target.** `results/metrics.csv` reports `false_positive_rate` 0.0258 against target `<= 0.01`, with `met=False`.
4. **Key management is one static key from an environment variable** (`xbank/tokens.py`, `KEY_ENV = "AXENTRA_JOIN_KEY"`). There is no rotation, revocation, epoching, rate limit or access log. CHAKRA implements all five.
5. It simulates only 2 banks (README "The solution"), which makes the "spread across banks" claim thin.

### SENTRY
1. **The pseudonymisation is cosmetic.** One shared DB table stores the raw `account_id` next to `pseudonymous_id` (`backend/app/database/models.py` lines 75-81). Transactions are keyed by raw `sender_account_id`/`receiver_account_id` (lines 109-110). There is no bank boundary anywhere.
2. **The default secret is `"dev-only-change-me"`** (`backend/app/core/config.py` line 32). `main.py` only logs a warning when it is in use (line 66).
3. **There is no key rotation, revocation or epoching.** A grep for `rotat|revok|epoch` in `backend/app` returns nothing. A single leaked secret links every account forever.

### MuleGuard
1. **It has no privacy at all, and admits it.** Its README (line 362) says it "assumes one shared view of all banks' transactions." That is exactly what FIN06's banks cannot do.
2. **Its own method loses to its baselines.** In `docs/results/v3_revised_scorecard/benchmark.txt` (standard), the scorecard has precision 0.946 while logreg has 0.971 and GBM 0.983. In the hard world, scorecard recall is 0.858 against 0.902 and 0.907.
3. **Near-perfect numbers (GBM PR-AUC 0.999) point to a world that is too easy**, not to a solved problem.

### MuleScope
1. **Its "pseudonymous tokens" are unkeyed 32-bit FNV-1a hashes** (`src/engine/rng.ts` lines 55-62, used at `generate.ts` line 86). Anyone can recompute them from account numbers, and with only 2^32 values they collide at scale. This is a privacy claim with no cryptography behind it.
2. **Sharing barely helps account-level detection by its own account.** Recall goes from 0.90 alone to 0.92 shared (README "Why sharing matters").
3. **It runs entirely in the browser, and analyst decisions are "saved in the browser"** (README line 31). There is no server, audit trail or multi-analyst accountability.
4. Its "golden hour" result admits the low-and-slow ring "never triggers an alert" (README).

### MuleTrace
1. **The claims rest on tiny worlds.** `data/eval_results.json` `eval_dev` has **267 accounts, 42 positives and 21 merchants**. "0/24 merchant FP" is a statement about 24 shops.
2. **The "shared graph" is plain pooling.** No tokenisation or key management exists in `backend/app/` (`hashlib` in `graph.py` line 25 is only a tie-breaker). Its A/B test therefore measures the benefit of illegal pooling.
3. **The results are unstable.** Precision falls from 100% (heldout) to **78.1%** on `challenge_blind`.

### mule-network-detection (MND)
1. **It is single-institution and has no cross-bank flow** (README describes one account graph). That fails the first clause of FIN06.
2. **It does not build a synthetic world with planted legit hubs.** It consumes the external IBM AML dataset, which the official brief says departs from the suggested setup.
3. **Absolute performance is weak.** Its README reports per-transaction PR-AUC of **0.037**.

## Honest concessions

1. **Detection is weak.** Test ROC-AUC is **0.5948** (CI 0.539-0.649) and review-band recall is **0.1218** (`detection_metrics.json`).
   - Worse, `eval_report.md` §1 labels ROC-AUC "PASS" against its own `>= 0.75` target. That label is wrong, and I will not defend it.
   - The training split has only **14 positives** (`data/models/baseline_lr.json` `training_meta`).
   - *Answer:* precision is what protects customers, and it is high: priority-band precision is 1.0 and review-band precision is 0.905 (CI 0.76-1.0). The detector is a pluggable 4-feature LR behind a fixed API, so it can be swapped without touching the privacy or compliance layers. Rivals cannot add those layers as easily.
2. **The graph feature V_p has zero weight**, and recall collapses if `Z_dormancy` is clipped. The README (§8.2) and `docs/generated/vp_weight_analysis.md` / `zdormancy_clipping_analysis.md` disclose this themselves. *Answer:* the repo states this openly, which is more than rivals with 0.99 scores do.
3. **There is no ring/cluster-level output or graphical cluster view.** Grouping is a per-token neighbourhood table, not a network render. *Answer:* the subgraph is extracted (`graph_engine.get_subgraph`), and adding a render is cosmetic work. This is still a real gap on the brief's "visualize clusters" item.
4. **Reports disagree on the merchant cohort size:** 433 in `eval_report.md`, 267 in `hard_negatives_report.md`, "350+" in the prose. The rate is 0% in every version, but the inconsistency is sloppy.
5. **The HSM is a software mock** (README §8.4), and the HMAC key sits in a SQLite table (`hsm_mock.py` `mock_secret_hex`). *Answer:* the README says plainly that production needs a FIPS HSM. The interface is the right one, and no rival even has the interface.
6. **The simulated horizon is 7 days** (`simulation_v1.yaml`), so slow rings stretched over weeks are not exercised.
