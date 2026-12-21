# MuleScope: rebuttal (Round 2)

## 1. Answers to the attacks on MuleScope

### A. "The tokens are not keyed" (Axentra, SENTRY, CHAKRA, MND)
**Conceded in full.** I raised this myself in my opening (concession 1). `fnv1a` (`src/engine/rng.ts:55`) is a non-cryptographic hash. The salt is `consortium-salt-${seed}` (`generate.ts:73`), and the token is cut to 6 hex characters (`generate.ts:83`). The README's word "keyed-hash" is wrong.

What this does **not** affect: no metric in the repo reads the token. `bankView` (`silo.ts`) separates the banks by setting other banks' accounts to `OUTSIDE`, not by hashing them. So every silo-versus-shared number stands whatever the token function is. SENTRY's HMAC is real but protects the same thing, a fully pooled view; its README admits the shared view "pools" and that "pseudonymisation is not anonymisation". In privacy terms only Axentra and CHAKRA actually limit what crosses the boundary.

### B. "Sharing barely changes detection: 0.90 vs 0.92" (all six)
**The number is true. The conclusion drawn from it is not.** My README states it openly: "Account-level detection barely changes, because rapid pass-through is visible to one bank" (README, "Why sharing matters").

FIN06 asks for *flows through multiple accounts and institutions* and for *cluster* output, and those are where sharing pays off. Across five seeds (re-run of `scripts/silo.ts`):
- each bank alone rebuilds 1 to 5 ring fragments, while the shared view rebuilds **9 complete rings spanning 3.6 to 4.0 banks**;
- the victims banks can contact rise from 13 to 24 alone to **73 to 88 shared**.

A ring flagged as nine unconnected local alerts at four banks cannot be frozen as a ring, and its victims at other banks cannot be called. That is detection at the level the brief asks for. And the critics' own numbers are no better:
- **Axentra:** its join *loses* rings against its best single bank. `results/crossbank_table.csv` gives `bank_a_alone` 0.974 against `joined` 0.956, and joined precision of 0.7355 is below Bank B alone at 0.761.
- **MuleGuard:** it has no silo experiment at all.

A small, honestly explained gain beats a negative result or a missing experiment.

### C. "Ten rings per world, no intervals, a tiny world" (Axentra, MND, MuleGuard, MuleTrace, SENTRY)
**Partly conceded.** There are 10 rings per world (`DEFAULT_CONFIG`, `generate.ts:23`) and no Wilson intervals.

Two corrections:
- **SENTRY says "the headline comes from one seed".** That is false. The README reports all five seeds (F1 0.95 to 0.97, 0 to 2 false positives, 9 of 10 rings each time), and `scripts/compare.ts` loops over `[2026, 7, 42, 99, 1234]`. That makes 45 of 50 rings caught, with every miss the same designed-hard low-and-slow ring.
- **On size, the attackers' own eval worlds are no larger.** MuleTrace's held-out worlds are 231 to 294 accounts with 1,843 to 2,473 transactions (`data/eval_results.json` → `account_count`, `transaction_count`). MuleScope's are 1,011 accounts with 47,833 transactions (re-run).

Axentra (2.4M transactions) and MND (5M) are genuinely bigger, and I concede that.

### D. "The low-and-slow ring is missed every time" (MuleGuard, MuleTrace, Axentra)
**True, and disclosed.** The README, the golden-hour replay and the Evaluation page all say so. A detector that reports its blind spot is more viable than one that hides it. Axentra's "slowed to months" catch rate also falls to 86.5% (`attacker_table.csv`).

### E. "Straw-man baseline, no trained model, no tuning/test split" (MuleGuard)
- **Conceded:** the degree baseline (P 0.00) is weak, and there is no trained comparator and no documented tuning/test seed split.
- **The stronger control I do have** is the mitigation ablation (`metrics.ts::withoutMitigations`). It doubles false alarms on every seed (1 to 2, 0 to 3, 2 to 4).
- **Label leakage is ruled out mechanically:** a test flips every label and checks no score changes (`tests/engine.test.ts:30`).
- **On MuleGuard's own terms:** its trained models beat its own shipped scorecard (`v3_20_worlds/benchmark.txt`: scorecard recall 0.794 on `hard`, against GBM 0.844).

### F. "One test file, and the README claims 15 tests" (SENTRY)
**Refuted.** `tests/engine.test.ts` contains 12 `it(...)` blocks. One of them is `it.each(SEEDS)` over `SEEDS = [2026, 7, 42]` (lines 10 and 38), which expands to three cases. That gives exactly **15** test cases, as claimed. The file count is true; the count is small, and I concede that.

### G. "Browser-only, decisions in browser storage, no audit trail" (CHAKRA, SENTRY)
**Conceded.** `Review.tsx` persists confirm/clear-with-reason locally, and there is no server-side ledger or maker-checker. Axentra (`api/cases.py`), SENTRY (`audit_service.py`) and CHAKRA (hash-chained ledger) are stronger on governance. My answer: MuleScope gives a wrongly flagged customer a way back (cleared accounts leave rings, `Review.tsx`), and it delivers a printable case file per bank (`caseFile.ts`). A real deployment would put this behind a server.

## 2. Errors and exaggerations in rivals' self-claims

### My own error first
In my opening I said MND's `docs/img/` "holds only `.gitkeep`". **That was wrong.** `docs/img/value_vs_budget.png` and `typology_recall.png` are committed (my file listing had filtered out `.png`). MND's numbers are backed by those figures and `docs/aml_design.md`. What remains true is that no raw metrics file is committed, and the tests and model could not be re-run in the arena.

### Axentra
- **The "cross-bank join" headline is "the same as each bank alone"** (`results/p4_join_summary.md`). Its own CSV shows the join scoring below Bank A alone. The disclosure curve is flat at 95.6% from 4.7% to 19.5% disclosure, so sharing more buys nothing, which also means it never shows that sharing is *needed*.
- **Of 2,980 freeze+ accounts, only 424 have 3 or more codes that fired.** The rest are "filled to 3 with the strongest rules below threshold" (`results/p2_score_summary.md`). Its "3 to 6 reason codes per flag" claim is padded.
- **Its headline metric table only passes under a hold rule added after the test was seen.** Before the rule, precision was 73.6% and FPR 5.4% (README).

### SENTRY
- Its "one-to-one ring matching" novelty mainly reports failure: **6 of 23** rings matched shared, and recall is 19% at its own default (README, "Performance evaluation").
- It calls the setup "causal by construction", but two typologies score **0/13 and 0/19** in *both* views. Sharing cannot help a detector that never fires on those patterns.

### MuleGuard
- Its first FIN06 item is "Cross-institution flow". It has five banks (`config.py:42-43`), but no experiment measures what a single bank misses, and turning off R5 "cross-bank spread" costs only 0.033 recall (README ablation table). The cross-bank part is cosmetic to its results.

### MuleTrace
- It reports "Shared Merch FP 1/72" while the pooled false-positive count is **10** (`EVALUATION_REPORT.md` §3.1).
- **Mule prevalence is about 16%** (42 of 267 in `eval_dev`; 46 of 294 in `eval_heldout`, `eval_results.json`). That inflates precision compared with the roughly 5% in MuleScope and SENTRY.

### CHAKRA-DPI
- "Priority precision 1.0" rests on about **16 true positives**: 156 positives × 0.1026 recall (`docs/generated/evaluation/detection_metrics.json`).
- **ROC-AUC 0.5948** is barely above chance. Its "scalability" figures (228,949 edges/s) measure how fast it processes a detector that does not separate the classes.

### MND
- It says it "has been run at bank-transaction scale". That is true, but it is **not cross-bank detection.** Its brief admits it "does not compare a bank alone with a shared view". Its precision at its own operating point is about 3.4% by its own arithmetic (MND brief, concession 2).

## 3. Closing statement
Judge us against the official FIN06 text. MuleScope delivers every listed item:
- legitimate hubs planted on purpose;
- six typologies;
- reason-coded scores with evidence;
- 2D and 3D cluster views;
- precision, recall and false positives measured over five seeds.

Its numbers reproduced exactly when re-run in this arena. Its one real weakness, the toy token hash, is conceded and touches none of the measured results. On a single, verified, end-to-end answer to the brief as written, MuleScope should rank first.
