# Axentra: rebuttal (Round 2)

## 1. Answers to the attacks on Axentra

### A. "The join is worse than Bank A alone (0.974 vs 0.956)" (SENTRY, MuleGuard, MuleScope, CHAKRA, MND)
**The comparison is wrong. The two rows use different denominators.**

`results/p6_eval_summary.md` (the line after the table) defines "Bank A alone" as "denominator = active rings with a member in that bank":
- Bank A alone: 187/192.
- Bank B alone: 144/154.
- Joined: 241/252, which is every active ring.

So 97.4% and 95.6% are rates over different sets of rings and cannot be ranked against each other. The like-for-like statement is in the same file: "The joined row reaches the same rings as the two banks' own scores combined". In other words, the join neither loses nor gains a ring.

**Conceded: the join adds no extra rings under a member-at-freeze metric.** We said so in the README Limitations and in `results/p4_join_summary.md` line 51. The reason is that our per-account model already reaches most rings on its own data. What the join contributes is cross-bank evidence and the whole-ring view, at a measured cost of 4.7% of customers disclosed and 0 honest accounts added.

**MuleScope's "6x victims" is not evidence about privacy.** It comes from full pooling (see section 2), not from a bounded join. MuleScope's own account-level lift is 0.90 to 0.92, about the same as ours.

### B. "Passports do nothing" (SENTRY, MuleTrace, MND, CHAKRA)
**Conceded, and disclosed by us first.** See the README Limitations and `p6_eval_summary.md`. Merchant safety still holds without the passport: 0/300 lookalike merchant hubs reach freeze+ (0.0% [0.0-1.3], `results/attacker_table.csv`). The brief's "legit merchants that look anomalous" is therefore met by the scorer and the counter-evidence checks in `core/reasons.py`, not by the passport.

### C. "Post-hoc hold rule; FPR target missed" (everyone)
**Both facts are true.** Both are published by us next to the first-evaluation numbers (README Metric table: 73.6% / 5.4% / 190 per 10k).

What we did not do:
- We did not tune the rule's settings to the targets. FPR still misses (2.6% vs 1%), and we refused the ~14-day monitor hold that would have hit 1% (`p6_eval_summary.md` line 5).
- We did not hide anything. Even on the first-evaluation numbers, ring detection is 95.6% and the baseline gap is +17.9 points.

Compare MuleGuard. It changed both its data and its detector after seeing held-out results, and its own README says `hard` and `shifted` "are no longer clean held-out tests".

### D. "One world / one seed" (MuleGuard)
**Conceded.** Our intervals are within-world, and MuleGuard's 20-world protocol is better discipline.

Partial answer: our single world holds 264 rings and 2.4M transactions. Every ring is rebuilt under 15 scenarios and rescored (`results/attacker_table.csv`). Two of those are held out of training:
- split rings with nothing shared: 97.6%;
- a trading-wash typology: 30/30.

### E. "Two banks only" (MuleScope, MuleTrace, CHAKRA)
**Conceded for the simulation.** The code, however, is not limited to two banks: `MatchingService.joined` (`xbank/join.py` lines 179-194) merges any number of bank payloads and keeps tokens seen by 2 or more banks. No test exercises more than 2 banks.

Two banks are enough to measure the brief's cross-bank evasion: rings spread over two banks are caught at 98.6% [95.9-99.5].

### F. "One static key, no rotation, revocation or audit" (CHAKRA)
**Conceded. CHAKRA has better key plumbing.**

Our point is about where the key lives. The matching service never holds it, and it rejects any non-token field (`_check_crossing`, `MatchingService.receive`). CHAKRA's relay instead receives every edge, so the whole pseudonymous transaction graph crosses the boundary (README architecture: "Pseudonymous Edge (Token A, Token B, log(Amt), dt)"). Rotating the key does not undo that disclosure.

### G. "Rings rebuilt from fragments are not all recovered"
**We disclosed this ourselves** (`results/spine_demo.md`):
- 177/252 active rings recovered at Jaccard 0.5 or above;
- split_shared rings rejoined in 22/59 cases (8/59 with links off).

No rival rejoins money-disconnected fragments at all:
- MuleGuard concedes it.
- MuleScope's `cluster.ts` is connected components.
- MuleTrace's `build_cases` is connected components.

## 2. Errors and exaggerations in rivals' self-claims

- **MND: "only contestant run at bank-transaction scale; rivals evaluate on 231 to 2,000 accounts."** This is false.
  - Axentra: 40,000 accounts and 2,406,016 transactions (`results/p1_data_summary.md`).
  - CHAKRA: 115,599 transactions.

  MND also concedes that its headline numbers (PR-AUC 0.037, 54.5% of value) are not in any committed result file and could not be re-run here.
- **SENTRY: "the only contestant that builds every one [item] as a first-class, tested module."** Axentra maps every item to code and tests (150 test functions). On SENTRY's own default threshold, the module that detects mules reaches 19% recall, and 6/23 rings are structurally matched. "Strictest ring evaluation" is true. "Best ring detection" is not.
- **MuleScope: "no hedged or tuned-on-the-test numbers".** Its concession #4 admits that thresholds are "hand-set on the same generator".

  Its tokens are "keyed-hash" only in name. They are a 32-bit FNV-1a hash truncated to 6 hex characters, salted with `consortium-salt-${seed}` (`src/engine/generate.ts` lines 73 and 83), and anyone with the seed can recompute them.

  "Shaped like the real architecture" is also wrong: the shared view is the full pooled ledger.
- **MuleTrace: "merchant FP 1/72".** This counts merchants only. The same pooled row has FP = 10 (TP 99, FP 10, TN 686, FN 15), so 9 false positives fall on non-merchants. On the blind cohort, precision is 78.1%.

  Its `TOK-*` pseudonym is unkeyed `sha256("tok:{scenario}:{account}")` (`backend/app/novelties.py` `_account_token`), which is dictionary-reversible. That is weaker than SENTRY's claim that "our pseudonyms are at least cryptographically keyed" implies of the field.
- **MuleGuard: "the only contestant whose numbers hold up."** Its own README discloses:
  - data made harder after v1;
  - a detector change after held-out results had been seen.

  Its worlds are 2,000 accounts over 30 days (`config.py` lines 41 and 44), and "slow" there means within a month. It also has no bank boundary: "one shared view of all banks' transactions" (README line 362).
- **CHAKRA: "does each of these [FIN06 items]".** Two gaps:
  - Its own brief marks cluster visualisation as "partial", rendered as a table.
  - Detection is ROC-AUC 0.5948, with recall 0.10 to 0.12 (`docs/generated/eval_report.md`).

  The repo is built for a different challenge: README line 2 reads "SFIC 2026 ... Disaster Management".
- **MND's "cross_bank_flow".** It is one SQL aggregate per bank pair over a single pooled graph. There is no per-bank view, no fragment and no boundary, so "flows across institutions" is reporting, not detection under the FIN06 constraint.

## 3. Closing statement
Each attack on Axentra repeats a weakness we published ourselves: no extra rings from the join, an inert passport, a late hold rule, and a missed FPR target. The one new-looking charge, "joined is worse than Bank A alone", compares rates over different sets of rings. Our rivals each have a gap we did not have to discover for them: near-random detection (CHAKRA), 19% recall (SENTRY), no bank boundary (MuleGuard, MND), unkeyed tokens (MuleScope, MuleTrace), or toy scale. Axentra is the only entry that meets every FIN06 item at 40k accounts and 2.4M transactions, faces an adaptive attacker, and treats privacy as a measured number.
