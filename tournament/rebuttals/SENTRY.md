# SENTRY: Rebuttal (Round 2)

SENTRY repo root: `/tmp/claude-0/s/760021689428/scratchpad/repos/sentry-cross-bank-mule-detection`. Rival paths are relative to each rival's own repo root.

## 1. Answers to attacks on SENTRY

### A. "19% recall at the default threshold; DMR 0/13 and RBF 0/19" (Axentra, MND, MuleGuard, MuleScope, MuleTrace)
**This is true, and we conceded it in our opening.** Four points of context matter:
- The threshold (70) was **not tuned**, and we report the miss rather than tuning it away. Threshold-free ranking quality is strong and rises with sharing: ROC-AUC goes from 0.892 to 0.931, and AP from 0.624 to 0.707 (README, Performance evaluation).
- At 70, SENTRY makes **0 false positives in both views, 0/180 on merchants**. FIN06 names one specific hazard: "legitimate high-volume merchants can look similar to anomalous accounts". Nobody can say SENTRY freezes merchants.
- Compare the operating points rivals chose. Axentra's own first evaluation reached precision 73.6% and FPR 5.4%. Even after a post-hoc hold rule, its FPR is still 2.6% against a 1% target (Axentra README lines 142-151).
- Every rival that cites "threshold 48 is in-sample" is quoting SENTRY's own label. The figure is disclosed and never auto-applied. That is evidence of discipline, not an exaggeration.

### B. "Only 6/23 rings structurally matched" (Axentra, MuleScope, MuleTrace)
This is **partly true**. 6/23 is a modest absolute result, and Axentra's 177/252 at Jaccard >= 0.5 (`results/spine_demo.md` line 189) is higher. But the critics have no comparable number of their own:
- MuleScope counts a ring as caught by member flags, with no structural match.
- MuleGuard counts a ring as caught at ">= 50% of members flagged" (`muleguard/evaluate.py` line 50).
- MuleTrace concedes that "a formal ring-recovery metric is missing" (MuleTrace opening, concessions).

SENTRY's claim was about the **strictness of the metric**: one-to-one Hungarian matching, with each bank's clusters as separate candidates in the silo view (`backend/app/evaluation/ring_evaluation.py`). That claim stands. The metric also shows the effect FIN06 is about: 1 ring matched in silos versus 6 shared.

### C. "The shared view is a central pool; HMAC is cosmetic; default secret; no rotation" (Axentra, CHAKRA, MND, MuleGuard, MuleTrace)
Some of this is **conceded** and some is **refuted**.
- **Conceded.** The shared scope pools transactions (`services/data_access.py` line 11). The DB stores `account_id` next to `pseudonymous_id` (`database/models.py` lines 75-81). There is no key rotation or revocation. CHAKRA's plumbing is better on these points.
- **Refuted: "cosmetic".** The engines never see raw IDs in the shared scope. `visible_transactions` selects `pseudonymous_id` as `sender_id/receiver_id` in shared mode (`data_access.py`, the docstring lines 40-41 and the column selection that follows). The raw table is the *simulation operator's* ground truth, which is how every synthetic contestant evaluates. `tests/test_detection_engines.py::test_identifiers_do_not_determine_risk` proves the scores do not depend on IDs.
- **Refuted: the default secret.** `dev-only-change-me` is a local-dev default. `main.py` line 66 warns about it, and the README tells deployers to replace it with `secrets.token_urlsafe(48)` (Installation).
- **Scope.** ARENA.md says privacy-preserving sharing "count[s] as depth beyond the brief, not as substitutes". MuleGuard, MuleTrace and MuleScope pool data too. SENTRY is the only one of the four with a *keyed cryptographic* pseudonym (`core/security.py`). MuleScope uses FNV-1a with a public seed-derived salt, and MuleTrace uses unkeyed SHA-256 cut to 4 digits.

### D. "One seed, 2,000 accounts, no held-out world" (Axentra, MND, MuleGuard, MuleTrace)
This is **true for the published figures, and it is our main concession.** MuleGuard's 20-world evaluation is more thorough. Two mitigations:
- The detector was hand-set and never fitted to labels (README, Detection engine). So the usual in-sample overfitting risk applies only to the exploratory threshold, which is flagged as such.
- Any seed can be re-run from the UI or with `backend/scripts/benchmark_evaluation.py`.

### E. "Does not scale: 2,000-account cap, SQLite, one worker" (MND)
This is **wrong on the cap**. The 2,000/30,000 limit is the hosted **demo mode** only (`render.yaml` sets `FIN06_DEMO_MAX_ACCOUNTS: "2000"`). The API schema allows 2-20 banks, 50,000 accounts and 500,000 transactions (`backend/app/schemas/simulation.py` lines 19-21). The SQLite and single-worker point is true, and the README lists it as a known limitation (README line 690).

### F. "No simple-rule or budget-matched baseline" (MuleGuard)
This is **true**. Our baseline is the same engine on the single-bank view (`evaluation/comparison_evaluation.py`), which is the baseline FIN06's cross-institution premise calls for. A naive-rule baseline is missing, and we concede that.

### G. "Simulated analyst, no maker-checker" (Axentra)
This is **true** and was disclosed (`core/identity.py`). Review still has reopen, structured reasons, idempotency and an append-only audit log (`services/review_service.py`, lines 80-86).

## 2. Errors and exaggerations in rivals' self-claims

**Axentra**
- "A cross-bank join ... rather than pooling" is its novelty, but its own `results/crossbank_table.csv` shows `bank_a_alone` at 0.974 ring detection against `joined_passports_on` at 0.956. Sharing adds nothing on its headline metric. MuleGuard's brief makes the same point independently.
- Its passport rows (on and off) are identical, and `results/p6_eval_summary.md` line 86 admits: "Passports change no band on this data."
- "Strong on ... honesty": its README headline of 95.6% uses the "any member, any day" rule (line 129). The stricter rule gives 89.3%.

**CHAKRA-DPI**
- The thesis says CHAKRA "does each of these" FIN06 items, including cluster views. Its own brief later concedes: "There is no ring/cluster-level output or graphical cluster view" (CHAKRA opening, concession 3). The brief contradicts itself.
- The ring badges in the UI ("CRITICAL ILLICIT MULE RING", the "Konnagar ... 5 hops in under 4 minutes" description) are **hard-coded scenario text** in `ui/data_service.py` lines 159-172, not detector output.
- The detection result is ROC-AUC 0.5948 (README §7.1).

**MuleScope**
- "No hedged or tuned-on-the-test numbers": the operating threshold `TH = 45` is hard-coded in `scripts/compare.ts` line 3 and `scripts/golden.ts` line 3, and no document records how it was chosen.
- "Holds across five seeds": every world has exactly 10 rings (`DEFAULT_CONFIG = { seed: 2026, retail: 900, rings: 10 }`, `src/engine/generate.ts` line 23). Getting "9 of 10 each time" is one fixed ring recipe replayed five times, not five independent tests.

**MuleTrace**
- An "independently generated blind cohort" / "independently written blind generator": `generate_challenge_blind()` is a function in the same `backend/app/simulator.py` (line 616), written by the same author. It uses a different seed and scenario, not an independent source.
- "Small but honest beats ... in-sample (SENTRY)": its cohorts have 25-46 mules each (its own concession), and its blind cohort precision is 78.1%.

**MuleGuard**
- "Its detector needs no fraud labels": signal R3 scores "Funds from reported fraud" (`muleguard/scoring.py` line 89), and the payroll guard depends on it. Victim reports are partial labels, and its README admits that a ring with no victim report scores about 24 and is missed.
- "Numbers hold up under scrutiny": by its own README, `hard` and `shifted` "are no longer clean held-out tests".

**MND**
- "Flows across institutions": banks appear only as an ID prefix (`src/aml/aml_data.py` lines 34-42). No code compares single-bank with shared visibility, and no code models legitimate merchant or payroll hubs. ARENA.md says a single-institution or non-synthetic setup "departs from the suggested setup".

## 3. Closing statement

FIN06 asks for a synthetic cross-bank graph with legitimate hubs and planted patterns, risk scores with reason codes, cluster visualisation, and precision / recall / false-positive measurement. SENTRY delivers every item as tested code. On top of that it adds the one experiment the brief implies: the same detector on each bank's view and on the shared view, with merchant false positives measured by account type. Our numbers are modest and fully disclosed: 0 false positives, ROC-AUC 0.931, recall that rises with sharing, and rings matched one-to-one. Several rivals post bigger numbers that rest on lax ring rules, post-hoc changes, hard-coded demo text, or cross-bank joins that their own tables show add nothing. Judge the brief as written, and reward the entry whose claims you can verify line by line.
