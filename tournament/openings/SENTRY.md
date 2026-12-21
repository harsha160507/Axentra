# SENTRY: Opening Brief (Round 1)

Repo: `sentry-cross-bank-mule-detection` (backend `backend/app/`, frontend `frontend/src/`). All paths below are relative to the repo root unless stated.

## Thesis

FIN06 asks for six concrete things: cross-institution flow, legitimate high-volume merchants that look anomalous, a synthetic graph with legit hubs and planted patterns, risk scores with reason codes, cluster visualisation, and precision / recall / false-positive measurement. SENTRY is the only contestant that builds every one of them as a first-class, tested module and, beyond that, isolates the effect of cross-bank visibility as a controlled experiment: the same code, weights and threshold run on each bank's own view and on an HMAC-pseudonymised shared view. Its ring evaluation is the strictest in the field (one-to-one Hungarian matching at Jaccard >= 0.5), so its ring numbers cannot be inflated by one cluster "catching" several rings. It also reports its weak spots (recall 19% at the default threshold) where others hide or tune theirs away. We win on fit and on honesty. We do not claim a higher headline number.

## Case on each criterion

### 1. Problem-statement fit
Each FIN06 item, mapped to code:
- **Synthetic graph with planted patterns:** six typologies (GAT, DMR, RBF, CAL, AEV, CBL) in `backend/app/generator/mule_patterns.py` (`_gather_and_transfer` ... `_cross_bank_layering`). CAL and CBL deliberately place each hop at a different bank (`set_chain_banks`).
- **Legit hubs and look-alike merchants:** `backend/app/generator/legitimate_patterns.py::plan_structural` plants payroll bulk fan-out, weekly merchant settlements and remittance accounts. Mules also carry ordinary background activity (docstring, `mule_patterns.py` lines 1-15).
- **Cross-institution flow:** `backend/app/services/data_access.py` defines `single_bank` and `shared` scopes. The graph engine marks every edge with a `cross_bank` flag (`engines/graph_engine.py::build_graph`, tested in `tests/test_detection_engines.py::test_graph_construction_aggregates_repeated_transfers`).
- **Risk scores with reason codes:** a 0-100 combined score with 13 reason codes (`engines/reason_codes.py::CATALOG`). Each reason carries its share of the score in points and a description built from the account's own numbers.
- **Cluster visualisation:** Louvain communities plus a suspicious-cluster rule (`graph_engine.py::louvain`), drawn in `frontend/src/components/comparison/ClusterGraph.tsx` and `components/graph/NetworkCanvas.tsx`.
- **Precision / recall / false positives:** `backend/app/evaluation/` (`metrics.py`, `confusion_matrix.py`, `threshold_analysis.py`, `ring_evaluation.py`). False positives are broken down by account type (merchant, payroll, remittance, individual) in `services/evaluation_service.py` line 50 and line 493, which is the brief's "merchants that look like anomalies" measured directly.
The README states the FIN06 challenge title and goal verbatim (README, "Problem statement" table).

### 2. Novelty
- **Visibility as the only variable.** Both views use identical engines, config hash (`detection_config.py`, line 94) and threshold. A test recomputes a bank's scope independently and checks that it matches the stored result. Headline: recall rises from 7% to 19% with 0 false positives in both views, and ROC-AUC from 0.892 to 0.931 (README, "Performance evaluation").
- **One-to-one ring matching** (`evaluation/ring_evaluation.py::match_rings`, `scipy.optimize.linear_sum_assignment`). In the single-bank view each bank's clusters are separate candidates, so a ring split across banks can only be matched by one fragment. This penalises fragmentation exactly as the cross-bank problem requires. Result: 1 ring structurally matched with silos, 6 when shared.
- **Label firewall enforced by tests:** graph nodes are asserted to carry no `is_mule/ring_id/pattern_type/label` attributes (`tests/test_detection_engines.py` line 188), and `test_identifiers_do_not_determine_risk` renames every node and asserts identical scores.

### 3. Scalability
- The generator is configurable from 2-20 banks, 20-50,000 accounts and 100-500,000 transactions (README, "Key features"). Detection runs per scope on a background worker (`services/detection_service.py`) and stores its results, and comparison, evaluation and review read the stored results without re-running detection.
- Benchmarks are scripted in `backend/scripts/benchmark_{generation,detection,evaluation,comparison}.py`.
- The architecture separates the scopes cleanly. A per-bank scope is exactly what a bank would run in-house, so moving the shared scope behind a privacy layer changes one module (`data_access.py`, "the single place that decides what a viewer may see").

### 4. Core idea
"What does a bank miss when it can only see its own customers?" A behavioural engine (Isolation Forest plus 7 indicators) and a graph engine (4 flow detectors with noisy-OR, plus network context) are fused 50/50, then compared across visibility scopes. The idea is simple, explainable and causal by construction. Weights were hand-set and **not tuned on labels** (README, "Detection engine").

### 5. Viability
- A full-stack system: FastAPI and SQLAlchemy backend, React 19 frontend, Dockerfile, `render.yaml`, Vercel config, and a public live demo.
- **202 `def test_` functions** across 12 test files (README says 232 with parametrisation). CI runs the backend tests plus frontend type-check, lint and build on every push (`.github/workflows/ci.yml`).
- Deterministic: seeded generator, Louvain seed 42, Isolation Forest `random_state=42`.

### 6. Practical value
- Analyst workflow: a case is opened for each flag, with start / dismiss / escalate / **reopen** / change priority, structured reasons, version checks and idempotency keys (`services/review_service.py`, lines 80-86, 574+).
- An append-only audit log with CSV export (`services/audit_service.py`, `services/export_service.py`).
- An honest operating point: at threshold 70, the merchant false-positive rate is 0/180 in both views. False freezes are the harm that the brief's "legitimate high-volume merchants" clause guards against.

## Attacks on each rival

### Axentra (host)
1. **Its own cross-bank table shows sharing does not help ring detection.** In `results/crossbank_table.csv`, `bank_a_alone` reaches ring_detection_rate 0.974 while `joined_passports_on` reaches 0.956. The headline feature does not beat a single bank on its own metric.
2. **The "merchant passport" is inert.** The `joined_passports_off` and `joined_passports_on` rows of `crossbank_table.csv` are identical, and `results/p6_eval_summary.md` line 86 admits: "Passports change no band on this data."
3. **Post-hoc rule after seeing test results.** README line 151: the "hold rule" was added "after seeing" that precision was 73.6% and FPR 5.4%. Even after the rule, FPR is 2.6%, which misses its own 1% target (README line 143).
4. **Lax ring credit.** A ring is "caught when a member reaches freeze on any day" (README line 129). One account out of up to 100 counts as the whole ring, which is far weaker than SENTRY's one-to-one Jaccard >= 0.5.
5. **Supervised on its own simulator's labels** (LightGBM `p_mule`), with only 2 banks. Most of its work goes to extras (adaptive attacker, passports) that ARENA.md says are "depth beyond the brief, not substitutes."

### MuleGuard
1. **No privacy and no silo experiment.** The README's "Honest limitations" says: "Not privacy-preserving. The prototype assumes one shared view of all banks' transactions." There is no single-bank versus shared comparison, so the "cross-bank" claim in its title is never measured.
2. **Held-out contamination, by its own admission.** The data was made harder, and R1/R8 were switched, "after seeing held-out results". `hard` and `shifted` "are no longer clean held-out tests" (README, "Honest limitations").
3. **Depends on victim fraud reports.** Signal R3 "Funds from reported fraud" (`muleguard/scoring.py` line 89) and the payroll guard both need `reported` flags. The README admits that a hub-paying ring with no victim report scores about 24 and is missed.
4. **Weaker ring metric.** A ring counts as "caught" if >= 50% of its members are flagged (`evaluate.py` line 50, `ring_catch`), with no structural cluster matching.

### MuleScope
1. **The privacy is cosmetic.** Tokens use FNV-1a, a non-cryptographic 32-bit hash truncated to 6 hex characters (`src/engine/rng.ts::fnv1a`; `generate.ts` line 83). The "salt" is the public string `consortium-salt-${cfg.seed}` (`generate.ts` line 73). Anyone can recompute every token. SENTRY uses keyed HMAC-SHA256 (`backend/app/core/security.py`).
2. **Its own silo table shows little account-level gain:** recall is 0.90 alone versus 0.92 shared (README, "Why sharing matters"). The 36% to 100% figure measures ring *visibility*, not detection.
3. **Small evaluation:** 10 planted rings per world, and the headline comes from one seed (2026) at a threshold of 45. The whole engine is about 1,461 lines of in-browser TypeScript (`src/engine/*.ts`) with one test file (`tests/engine.test.ts`; README claims 15 tests). Analyst decisions live in browser storage, with no audit trail.

### MuleTrace
1. **No ring- or cluster-level evaluation.** `backend/app/evaluation.py` has no ring, cluster or Jaccard metric, so its "coordinated mule rings" claim is unmeasured.
2. **Small cohorts behind big percentages:** 42-46 mules per evaluation set (README table, "Shared-Only Detections" column, for example 19/42). The `challenge_blind` precision is 78.1%.
3. **"Opaque IDs" are unkeyed:** SHA-256 of `SCHEMA_VERSION:scenario_id:bank_id:slot`, reduced to 4 digits (`simulator.py::_opaque_id`, lines 112-121). This gives 9,000 possible IDs per bank prefix and is reproducible by anyone, so it provides no privacy. The README admits the packet SHA-256 is "checksum integrity only."
4. The repo ships AI build prompts (`MASTER_PROMPT.md`, `MASTER_PROMPT_V2.md`), which instruct the agent to be "competitive against all official judging criteria." Treat its README superlatives with caution.

### CHAKRA-DPI
1. **The detection is near random:** ROC-AUC 0.5948, 95% CI 0.5387-0.6485 (README §7.1, from `docs/generated/eval_report.md`). Priority recall is 10.26%.
2. **Brittle model:** clipping one feature, Z_dormancy, "drops mule detection recall ... from 10.26% to 0.0%" (README line 257). Its own README says the model "depends almost entirely on extreme dormancy spikes."
3. **Built for a different brief:** the README targets "Seva First Innovation Challenge ... Disaster Management & Community Safety," not FIN06. Its plumbing is admirable, but plumbing without detection fails FIN06's core asks.

### mule-network-detection (MND)
1. **Single institution, no synthetic graph built for the brief.** It runs on the IBM AML dataset. Banks appear only as an ID prefix (`src/aml/aml_data.py` lines 34-42), and there is no single-bank versus shared analysis. ARENA.md says this "departs from the suggested setup."
2. **No legitimate-hub modelling and no merchant false-positive measurement:** a grep for merchant or payroll across `src/` finds nothing.
3. **Weak absolute detection:** per-transaction PR-AUC is 0.037 (README, Results). It is a supervised GBM that needs labels, about 700 lines in `src/aml/`, with no cluster visualisation UI.

## Honest concessions

- **Low recall at the default threshold (19% shared).** This is true. DMR and RBF are not flagged at 70. Our answer: the threshold was not tuned, ROC-AUC 0.931 and AP 0.707 show the ranking is strong, and the threshold slider exposes the trade-off. The in-sample best (threshold 48, F1 68.3%) is labelled exploratory and is never auto-applied. We prefer reporting a bad honest number to a good tuned one.
- **The shared view pools transactions centrally.** HMAC pseudonyms are not privacy-enhancing technology, and the README says so ("Pseudonymisation is not anonymisation"). CHAKRA and Axentra have better privacy plumbing. Our answer: FIN06 asks for cross-institution detection, not a PET. Our scope separation is the right seam for adding one, and our pseudonyms are at least cryptographically keyed, unlike MuleScope's and MuleTrace's.
- **No adaptive attacker. Rings are 2-10 accounts and fast, and cash-out goes to merchants only** (`mule_patterns.py`, `MIN_RING/MAX_RING`, `cash_out`). This depth goes beyond the brief, and Axentra leads on it.
- **Single seed and no committed result files.** The README numbers come from seed 42, and they can be reproduced by running the app or `scripts/benchmark_evaluation.py`. The README also notes sensitivity to the secret (19 to 20 mules). MuleGuard's multi-world evaluation is more thorough.
- **Simulated analyst identity** (`core/identity.py` says "NOT AUTHENTICATION"). This is stated openly, and it is a single dependency to replace.
