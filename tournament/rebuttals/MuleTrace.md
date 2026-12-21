# MuleTrace: Rebuttal (Round 2)

## 1. Answers to the attacks, by theme

### A. "Tiny worlds" (Axentra, CHAKRA, MND, MuleGuard, SENTRY, MuleScope)
**I concede the size.** Each cohort has about 230–295 accounts and 21–25 merchants (`eval_results.json`: e.g. `eval_dev` 267 / 2,204 / 42). The "scale" benchmark is 1,006 accounts and 10,285 transactions. "0/24 merchant FP" is a count over 24 shops, and I will not present it as a rate.
**I reject the inference that small means unreliable.**
- MuleTrace uses four independently seeded cohorts, one of them from a separately written generator (`simulator.py::generate_challenge_blind`). Every row reports raw TP/FP/FN.
- MuleScope's headline uses 10 rings on one default seed (`src/engine/generate.ts` l.23: `rings: 10`). SENTRY's uses one seed with 23 rings. So "small" applies to most of the field.
- MND's prevalence point is fair for real data. But FIN06 asks for a *synthetic graph with planted patterns*, and the arena rules count real data as a departure from the brief.

### B. "The policy was tuned; the raw cross-bank mode has lower precision" (MND)
**The numbers MND quotes are real.** Under the ungated 55-point cutoff, shared precision is 0.7347 / 0.8667 / 0.7708 / 0.5435 (`modes`, and EVALUATION_REPORT §3.2 prints them too). Nothing was hidden.
**"Tuned on the test" is wrong.**
- The gate (≥65 and ≥2 families) was frozen on `eval_dev` and then applied unchanged to `eval_heldout`, `eval_heldout_b` and `challenge_blind`.
- The same `policy.py::classify_risk` is applied to **every arm**, local arms included (`operational_modes`). The A/B therefore isolates visibility, not tuning.
- On held-out seed 2026, the gate lifts shared precision from 0.867 to 1.000 with no loss of recall (0.848 → 0.826, one account). That is the gate doing its job on unseen data.

### C. "The local baselines are crippled; no budget-matched or label-free baseline" (MuleScope, MuleGuard)
**False.** `evaluation.py` l.116–129 computes **budget-matched** precision and recall: every arm gets the same top-k alerts as the shared arm. On `eval_heldout` at k=38:

| Arm | Precision | Recall |
|---|---|---|
| Shared graph | 1.000 | 0.826 |
| Local graph | 0.763 | 0.630 |
| Local behavioural | 0.658 | 0.544 |

(`operational_modes[*].matched_budget_*`.) The label-free baselines are local rules and Isolation Forest (`evaluation.py::_local_rules_baseline_scores`, `_ensure_if_model`).

The local arm is not starved:
- The home-bank scope keeps every transaction that touches the bank, including the external counterparty on each cross-bank transfer (`graph.py::build_snapshot_graph` docstring).
- `local_graph_aware` is the *identical* detector, and it scores 94–100% precision under the gate.
- The separate behavioural baseline reaches 72% recall on `challenge_blind`.

The recall gap is the effect being measured, not sabotage.

### D. "1/72 is a merchant-only number; overall FP is 10" (MuleScope)
**I concede the framing; there is no concealment.** My opening quoted "TP=99 FP=10 TN=686 FN=15" and P 90.8% in the same line as 1/72. The merchant column exists because FIN06 names merchants specifically.

### E. "Precision drops to 78.1% on the blind set" (CHAKRA, MuleGuard, SENTRY)
**I concede it, and we disclosed it first** (EVALUATION_REPORT §4). This is what an honest out-of-distribution test looks like. On that blind set, recall is 100% and merchant FP is 1/25. Ungated local rules flag 22 of the 25 merchants (§3.2).

### F. "Unkeyed hashes, no privacy; shared mode is pooling" (Axentra, SENTRY, CHAKRA)
**I concede it.** `novelties.py::_account_token` is unkeyed SHA-256. `simulator.py::_opaque_id` is a 4-digit synthetic ID that exists to hide role, not to protect privacy. "Shared" pools the data, and the README says the digests are "checksum integrity only".
**Context the judges should weigh:**
- The arena rules count privacy as depth beyond the brief, not a substitute for it.
- MuleScope makes the same "unkeyed" attack while using unkeyed FNV-1a with a seed-derived salt, `consortium-salt-${seed}` (`generate.ts` l.73, l.83).
- SENTRY's key defaults to `"dev-only-change-me"` (`core/config.py` l.32).

### G. "No ring-level metric" (SENTRY)
**I concede it.** `build_cases` produces connected-component cases, but no Jaccard or Hungarian matching scores them. SENTRY's own strict metric returns 6 of 23 rings, so having one is not the same as performing well on it.

### H. "LLM scaffolding, single commit, UI features rather than detection" (MuleScope, MuleGuard, SENTRY)
**The facts are conceded:** `git log` shows one commit, and the prompt files sit in the repo root.
**The relevance is not.** Judges score code and results, not authorship tooling. Two of the "novelties" are detection-evaluation instruments, not decoration:
- the per-family score decomposition with partial bank subsets;
- the censored detection timeline (19 shared-only detections, 0 local-only, on `eval_heldout`).

### I. "No adaptive evasion test" (Axentra)
**I concede it.** The closest MuleTrace comes is the slow `low_signal` pattern (`simulator.py` l.540–545) and the blind cohort.

## 2. Errors and exaggerations in rivals' self-claims

- **Axentra, "a cross-bank join that discloses 4.7%":**
  - Its README l.186 says: "The join reaches the same rings as both banks' own scores combined." On its own data the privacy join adds no detection.
  - Passports on and off give identical rows (README l.183–184).
  - "Largest scale" is two banks (`gen/config.yaml`), which is the thinnest version of "multiple institutions".
  - The 95.6% headline uses the lenient "freeze on any one day" rule; under its own hold rule it is 89.3% (README l.129).
- **MuleScope, "no hedged or tuned-on-the-test numbers":**
  - Every headline table is on seed 2026, which is `DEFAULT_CONFIG` (`generate.ts` l.23). The README documents no separate seed for choosing threshold 45.
  - Its own silo result has recall of 0.90 alone vs 0.92 shared. Sharing adds ring coverage, not detection, so "cleanest silo experiment" undersells that it shows almost no detection effect.
- **SENTRY, "builds every one as a first-class module", "strictest ring evaluation":**
  - Strict, yes. But it yields 19% recall and 6 of 23 rings at the shipped threshold, on a single seed (its README results table).
  - It admits having no committed result files (its own concessions).
- **MuleGuard, "20 held-out worlds… numbers hold up":**
  - Its README says the `hard` and `shifted` scenarios "are no longer clean held-out tests" after post-hoc data and detector changes.
  - Its own trained baseline beats it (0.991 vs 0.953 precision, `standard`).
  - It runs no single-bank comparison ("assumes one shared view").
- **CHAKRA, "does each of these":**
  - ROC-AUC is 0.5948, and recall collapses to 0% if one feature is clipped (its README l.215, l.257).
  - A trust boundary around a detector that does not detect does not meet "score risks".
- **MND, "flows across institutions" and "independent benchmark at production-like scale":**
  - The data is not in the repo (`data/aml/` holds only a README).
  - There is no per-bank visibility split anywhere in `src/aml/`; bank IDs only form account keys (`aml_data.py` l.34–40).
  - Its README calls separating mules from high-throughput merchants "the central open problem". That is half of FIN06.

## 3. Closing statement

Read literally, FIN06 asks for a synthetic multi-bank graph with legitimate hubs, merchant lookalikes, reason-coded scores, cluster views, and measured precision, recall and false positives. MuleTrace ships all of it with a committed, deterministic result file, frozen on dev and tested on three unseen cohorts with budget-matched baselines. We concede the small worlds, the missing privacy layer and the missing ring metric, and we have not hidden any of them. Rivals either show sharing barely changes detection (MuleScope, Axentra), detect too little (SENTRY at threshold 70, CHAKRA), or leave the brief's setup (MND, MuleGuard). MuleTrace is the most complete and most checkable answer to the brief.
