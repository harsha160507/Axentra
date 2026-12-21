# Judge 5: Viability

**Criterion.** Does it actually work, and would it hold up? I weighed three things: measured detection quality, how far those measurements can be trusted, and engineering soundness, including whether the cross-bank or privacy mechanism could be deployed in principle. As the brief says, a detector that does not detect is not viable, however good its plumbing.

**What I checked myself** (read-only; every repo was left clean):
- I read the committed result files of Axentra, MuleGuard, MuleTrace and CHAKRA.
- I re-ran MuleScope's `scripts/compare.ts` through a TypeScript-stripping loader kept in my scratchpad. All five README seeds reproduced exactly. I then ran MuleScope on 8 seeds it never reports, and on a world 10 times its usual size.
- I ran CHAKRA's compliance tests: 18 passed. Its other test files fail to collect because their dependencies are missing.
- Axentra (lightgbm), SENTRY (fastapi), MuleGuard (sklearn, pytest-cov), MuleTrace and MND could not be run: their dependencies are not installed here.

## 1. Score table

| Repo | Score | Rank | One-line verdict |
|---|---|---|---|
| Axentra | 8 | 1 | Strong detection at 40k accounts and 2.4M transactions that holds under 15 evasion scenarios; results regenerate byte for byte; key-checked HMAC join. Pulled down by one world, a post-hoc hold rule and no CI. |
| MuleGuard | 7 | 2 | The most trustworthy measurement in the field (20 worlds with std, budget-matched baselines, 95%-coverage CI), but toy 2k-account, 30-day worlds and no cross-bank mechanism at all. |
| MuleScope | 6 | 3 | Numbers reproduce exactly and hold on 8 unseen seeds and a 10x world; thin engineering (15 tests, no CI, browser-only) and cosmetic FNV tokens. |
| MND | 5 | 4 | The only detector tested on independent data at 5M-transfer scale, with a test that guards against lookahead and with CI; weak absolute detection (PR-AUC 0.037), no committed numeric results, no bank boundary. |
| MuleTrace | 4 | 5 | A committed, deterministic result file with a frozen policy, but cohorts of 231-294 accounts, 78% precision on the blind set, unkeyed SHA-256 tokens, 15 tests and no CI. |
| SENTRY | 3 | 6 | The best-engineered full stack (202 tests, CI), but the shipped detector misses 81% of mules, 2 of 6 typologies score 0%, and the numbers are single-seed and README-only. |
| CHAKRA-DPI | 2 | 7 | Excellent key, audit and compliance plumbing around a detector at ROC-AUC 0.59 trained on 14 positives, plus a report that marks 0.59 "PASS" against a 0.75 target. |

## 2. Per-repo reasoning

### Axentra: 8 (rank 1)
**Detection, as committed.** `results/metrics.csv` gives precision at freeze 96.7%, ring detection 89.3% and account recall 75.7%. The model was fixed on months 1-4 and tested on months 5-6 (`core/score.py` `train_max_date`). Test AUC is 0.977 against 0.980 in-sample (`results/p2_score_summary.md`), and the system beats a budget-matched baseline by +17.9 points.

**Robustness.** `results/attacker_table.csv` rebuilds every ring under 15 evasions with Wilson intervals: 86.5% when slowed to months, 97.6% on held-out split_clean, 30/30 on the held-out trading-wash typology. `results/p7_clean_run.md` records a fresh clone regenerating every result file byte for byte. `xbank/tokens.py` rejects keys under 32 bytes, and the matching service rejects non-token fields.

**I accepted these attacks:**
- One world, one seed (MuleGuard). The intervals are within-world only.
- The hold rule was added after the test months had been seen, and it lifted precision from 73.6% to 96.7% (`p6_eval_summary.md`).
- FPR misses its target (2.6% vs 1%).

**I rejected** "the join is worse than Bank A alone". I verified that the rows use different denominators (187/192 vs 241/252).

**Weaknesses of my own finding:**
- Test-month accounts are the same accounts seen in training.
- The top feature is `account_age_days`, a generator artefact.
- There is no CI config, and I could not run the 150 tests.
- The reason codes are padded: only 424 of 2,980 flags have 3 or more codes that actually fired.

### MuleGuard: 7 (rank 2)
**Measurement is the best in the field.** `docs/results/v3_20_worlds/benchmark.txt` reports means and standard deviations over 20 seeds for three scenarios. Every baseline runs at the scorecard's alert count. The scorecard reaches P 0.929 / R 0.794 / rings 0.861 on `hard`, against 0.220 / 0.188 / 0.229 for the pass-through rule. The ablation and report-rate sweep CSVs are committed for every version from v1 to v3.

**Engineering.** There are 177 test functions. CI runs ruff, mypy and pytest with `--cov-fail-under=95` (`pytest.ini`, `.github/workflows/tests.yml`).

**I accepted these attacks:**
- Post-hoc data and detector changes. The README (lines 346-348) says `hard`/`shifted` are no longer clean held-out tests. Only seeds 106-120 are truly fresh.
- Worlds are 2,000 accounts over 30 days (`config.py:41,44`), so slow evasion is barely tested.
- The ring metric credits a ring at 50% of members flagged.
- Supervised baselines beat the shipped scorecard.

**Privacy.** There is none: one pooled view (README "Honest limitations"). Under this criterion, a deployable cross-bank mechanism is simply absent.

**Advocate conduct.** It corrected its `.gitkeep` error about MND unprompted, which earns credibility.

### MuleScope: 6 (rank 3)
**Reproduction.** I re-ran `scripts/compare.ts`, and every README figure matched exactly: seed 2026 gives P 0.98 / R 0.92 / 1 FP in 959 / 9 of 10 rings, and the other four seeds have 0-2 FPs.

**Generalisation.** I also ran 8 seeds it never reports (1, 3, 11, 555, 8888, 31337, 424242, 99999):
- precision 0.96-1.00, recall 0.92-0.95, 0-2 FPs, 9 of 10 rings each time.
- On a 9,354-account, 457,713-transaction world: P 0.99, R 0.88, rings 50/60.

So the detector is stable on its own generator. SENTRY's point still stands, though: this is one ring recipe replayed, and the threshold of 45 was hand-set on that generator.

**I accepted these attacks:**
- The tokens are a 24-bit slice of unkeyed FNV-1a (`src/engine/rng.ts:55`, `generate.ts:73,83`). This is not a privacy mechanism.
- Ring catch means 50% or more of members (`metrics.ts:47-50`).
- There are no committed result files and no CI.
- Review decisions live in browser storage.

**I rejected** "single seed" (SENTRY): the script loops over five seeds.

**Advocate conduct.** It conceded the token issue and its MND error. Its "re-ran, reproduced" claim checks out.

### MND: 5 (rank 4)
**Why it ranks here.** It is the only detector evaluated on data it did not generate: IBM HI-Small, about 5.08M transfers. The committed `docs/img/value_vs_budget.png` agrees with the README: half the laundered value is in the top 19,685 transfers, on an x-axis of about 1.0e6.

**Engineering.**
- `tests/test_graph_features.py::test_prior_features_use_no_future_info` recomputes features on every time prefix. That is a real guard against leakage.
- The split is by time (`model.time_split`).
- CI runs ruff and pytest (`.github/workflows/ci.yml`).

**Detection is weak in absolute terms.** PR-AUC is 0.037, and precision at the 2% budget is about 3.4% (derived by MND's own advocate). The recovery curve is stepwise, so a few large transfers dominate "54.5% of value". The "2 in 10 to 6 in 10" queue claim appears only in prose.

**I rejected** the "`docs/img` holds only `.gitkeep`" attack. `git ls-files` shows both PNGs, and the attackers retracted it.

**I accepted these attacks:**
- No numeric result file.
- No bank boundary, token or join: all banks form one pooled graph (`aml_data._normalise`).
- Merchant and hub separation is admitted to be unsolved.

There is nothing to assess as a deployable privacy mechanism.

### MuleTrace: 4 (rank 5)
**What is backed.** `data/eval_results.json` is committed and passes a cross-`PYTHONHASHSEED` determinism check. I confirmed the shared arm's results under the frozen gate:
- heldout TP 38 / FP 0;
- heldout_b 36 / 3;
- blind 25 / 7, which is precision 0.781;
- pooled 99 / 10 / 15.

Budget-matched local arms exist (`matched_budget_precision`), so MuleScope's "starved baseline" attack only partly lands.

**Why it scores low.**
- The cohorts are tiny: 231-294 accounts and 25-46 mules each, at about 16% prevalence, which inflates precision.
- The "independent" blind generator is a function in the same `simulator.py`, as SENTRY showed.
- Ungated precision is 0.54-0.87 (the MND attack is accurate).
- `TOK-*` tokens are unkeyed SHA-256 (`novelties.py` `_account_token`). The shared mode is plain pooling.
- There are 15 tests, no CI, and the history is a single commit.

**Advocate conduct.** Its brief quoted FP=10 next to the 1/72 merchant figure, so I do not find concealment. Still, the README's headline framing is inflated, as the user warned.

### SENTRY: 3 (rank 6)
**Engineering is the best of the full-stack entries.**
- 202 test functions.
- CI covers backend pytest plus frontend typecheck, lint and build.
- Real HMAC-SHA256 (`core/security.py`).
- A label firewall enforced by tests.
- An audit log.

**Viability fails on the detector as shipped.** I confirmed every figure in the README (lines 428-467):
- recall is 19% in the shared view and 7% siloed at the default threshold;
- DMR is 0/13 and RBF 0/19 in both views;
- 6 of 23 rings are structurally matched;
- all from a single seed (42), with no committed result file.

The threshold-free ranking (ROC-AUC 0.931) shows signal exists. But the only operating point that uses it (threshold 48) is in-sample, as SENTRY itself says.

**Privacy.**
- The secret defaults to `"dev-only-change-me"`, and the app only logs a warning (`config.py:32`, `main.py:66`).
- The shared scope pools all transactions centrally.

**I accepted** SENTRY's rebuttal on two points: the 2,000-account cap is demo-mode only, and the engines never see raw IDs. Neither fixes detection.

**Advocate conduct.** It was honest; it conceded each core weakness.

### CHAKRA-DPI: 2 (rank 7)
**Detection.** I verified `docs/generated/evaluation/detection_metrics.json`:
- ROC-AUC 0.5948 (CI 0.539-0.649);
- review recall 0.122;
- the model was trained on 14 positives (`data/models/baseline_lr.json`).

The "priority precision 1.0" rests on about 16 true positives. Its own README says clipping `Z_dormancy` drops recall to 0%.

**Trust in its reporting suffers.** `docs/generated/eval_report.md:39` marks ROC-AUC 0.5948 "**PASS**" against a ≥0.75 target. SENTRY's charge that the UI's "CRITICAL ILLICIT MULE RING" badge is hard-coded scenario text is true (`ui/data_service.py:159-172`). The evaluation uses a single split.

**Credit.** The plumbing is the most deployable in the field:
- epoch-keyed HMAC with rotation, revocation and rate limits;
- SQLite ABORT triggers plus a hash chain;
- 152 tests; the compliance subset ran 18/18 here.

But the HSM is a mock, and the relay still receives every tokenised edge.

**I rejected** the advocate's closing argument that "recall is the easiest part to replace". Under this criterion, an unproven detector is the system's failure, not a swappable detail.

## 3. Debate notes

**Attacks that landed hardest:**
- On CHAKRA's detection (AUC 0.59, 14 training positives), from every rival, compounded by the self-awarded "PASS".
- On SENTRY's operating point (19% recall, two dead typologies). This one is decisive under my criterion.
- On the tokens: unkeyed FNV-1a for MuleScope, unkeyed SHA-256 for MuleTrace. Both are verified, and both remove any claim to a deployable privacy layer.
- MuleGuard's "one world" attack on Axentra. It is the most important limit on how far Axentra's numbers can be trusted.
- The post-hoc changes on both Axentra and MuleGuard. Both disclosed them, and both lose some held-out credibility.

**Attacks that misfired:**
- "Axentra's join is worse than Bank A alone" (SENTRY, MuleGuard, MuleScope, CHAKRA, MND). It compares different denominators (187/192 vs 241/252, `p6_eval_summary.md`). CHAKRA repeated it in its rebuttal after the correction was available.
- "`docs/img` holds only `.gitkeep`" against MND (MuleGuard, MuleScope). Both retracted it, which is to their credit.
- SENTRY's "MuleScope's headline is one seed". False: the script runs five seeds.

**Credibility:**
- **Lost:** CHAKRA, for defending its detector with "the lowest false-alert profile" on about 16 TPs while its own report self-certifies a failed target. MND, for its "only contestant at bank scale; rivals 231-2,000 accounts" claim, which is false: Axentra has 2.4M transactions. MuleTrace, to a degree, for the 1/72 merchant framing and the "independent" blind generator.
- **Gained:** MuleScope, whose re-run claim survived both my reproduction and unseen seeds, and MuleGuard, for its unprompted self-corrections.

SCORES_JSON: {"Axentra":8,"SENTRY":3,"MuleGuard":7,"MuleScope":6,"MuleTrace":4,"CHAKRA-DPI":2,"MND":5}
