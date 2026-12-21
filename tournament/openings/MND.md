# Opening brief: mule-network-detection (MND)

Repo: `/tmp/claude-0/s/760021689428/scratchpad/repos/mule-network-detection` (gbadedata). ~1,435 lines of Python/SQL/tests.

## Thesis

FIN06 asks for a synthetic transaction graph with legitimate hubs and planted suspicious patterns, flows across institutions, risk scores with reason codes, and measured precision and recall. Six contestants wrote their own small toy world and then graded themselves on it. MND is the only one tested on an independent, third-party synthetic benchmark at production-like scale: IBM's AML transactions, HI-Small, about 5.08M transfers across many banks, with eight planted typologies and a laundering rate of 0.177%. Its legitimate hubs (payment processors, exchanges) are real enough to break naive rankings, and MND documents that, measures it, and partly fixes it. A detector that reports PR-AUC 0.037 on that data tells you more than one that reports 0.99 on a world its own authors built.

## Case on each criterion

### 1. Problem-statement fit
- **Synthetic graph with planted patterns.** The IBM AML set is synthetic. MND's design doc says so (`docs/aml_design.md`, "synthetic, with per-transaction laundering labels and a separate file naming the typology"). It also has its own generator, `aml_data.mock_aml_frames`, which plants fan-in, fan-out, chain, cycle and scatter-gather rings into legitimate background traffic. It deliberately adds legitimate traffic to mule accounts as well (`legit_noise`, "so structure is not a tell").
- **Legitimate high-volume accounts versus anomalies.** On IBM data, the "whale confound" is written up as the central difficulty: ranking by value surfaces legitimate processors and exchanges (`docs/aml_design.md`, "The account queue and the whale confound"). The fix is coded in `scoring.account_queue`: `priority = risk * log1p(value_moved) * concentration`, where concentration is peak burst over total activity. The README says this lifted the laundering share at the top of the queue from 2 in 10 to 6 in 10.
- **Flow across institutions.** The loader keys every account by bank (`aml_data._normalise`: `From Bank + "-" + Account`), so flows are traced across banks. `sql/investigation.sql` query `cross_bank_flow` (lines ~120-130) reports value and laundering share per bank pair. The mock spreads accounts over 59 banks (`bank_pool = np.arange(1, 60)`).
- **Risk scores with reason codes.** `scoring._reasons` emits "fans in: N inflows in a short window", "fans out: ...", "u-turn: forwards funds it just received (match 0.xx)", or an explicit "elevated model score without a single clear structural pattern". An alert never claims a pattern it did not find.
- **Clusters.** `graph_features.candidate_networks` takes weakly connected components of the flagged subgraph and adds each hub's ego network. This recovers star rings whose one-shot members have no signature of their own.
- **Precision, recall and false positives.** `metrics.at_budget` reports precision, recall and value recovered at a fixed alert budget. `metrics.per_typology_recall` breaks recall down by typology. `metrics.pr_auc` gives PR-AUC.

### 2. Novelty
- **A leakage guard enforced by a test.** `tests/test_graph_features.py::test_prior_features_use_no_future_info` recomputes the features on every time-prefix and asserts the early rows are unchanged. No rival tests graph lookahead this way.
- **Separate streaming and retrospective features.** Streaming features (`prior_features`) feed the model. Retrospective features (`account_summary`) are used only by investigators.
- **Burst concentration** as the feature that separates mules from legitimate hubs, validated against legitimate hubs that MND did not plant itself.

### 3. Scalability
- The pipeline ran on about 5.08M transfers. The held-out test tail is about 1.016M transfers; the x-axis of `docs/img/value_vs_budget.png` (titled "real IBM-AML") runs to roughly 1.0e6.
- `_prior_flows` is vectorised: one lexsort, then per-account `searchsorted` and cumulative sums, so it costs about O(n log n) with no Python loop over rows. The model is `HistGradientBoostingClassifier` (`model.py`), which scales to millions of rows on a laptop.
- Analyst queries run in DuckDB (`scripts/run_investigation.py`, `sql/investigation.sql`), a columnar engine.
- Rivals evaluate on 231 to 2,000 accounts (details below). MND is the only contestant that has been run at bank-transaction scale.

### 4. Core idea
Laundering is under 1% of transfers, so the signal lies in structure over time: fan-in and fan-out bursts, pass-through and u-turns. MND encodes these as strictly-before features, so scoring each transfer takes its network context into account. It then rolls transfer scores up to account risk (`account_risk`: maximum over sent or received transfers). The idea is simple, correct and checked against independent ground truth.

### 5. Viability
- Every feature can be computed online at decision time (the leakage test proves it). That is the requirement for a real-time monitor.
- The split is by time (`model.time_split`, 60/20/20, no shuffle), so the model never trains on the future.
- CI runs `ruff` and `pytest` (`.github/workflows/ci.yml`). There are three test files covering the model, the features and the SQL.
- Pointing the loader at a different CSV "and nothing downstream changes" (`data/aml/README.md`). The schema is the public IBM one, not a format the author made up.

### 6. Practical value
- Metrics are the ones a review team works to. Reviewing the top 2% of transfers recovers **54.5% of laundered value** and 38% of laundering transfers (README, `docs/aml_design.md`, `docs/img/value_vs_budget.png`).
- Recall per typology at that budget: fan-in 51%, stack 47%, random 48%, scatter-gather 43%, gather-scatter 39%, bipartite 39%, cycle 33%, fan-out 27% (`docs/aml_design.md`; `docs/img/typology_recall.png`).
- Six analyst SQL queries, including `layering_two_hop` (a 48-hour, 85-100% amount match) and `value_concentration`.

## Attacks on each rival

### Axentra (host)
1. **Its own results show that sharing across banks does not help.** In `results/crossbank_table.csv`, `bank_a_alone` detects 0.974 of rings, `bank_b_alone` 0.9351, and `joined_passports_on` 0.9563, which is lower than bank A alone, while disclosing 4.71% of customers. The headline feature (the HMAC join) adds no measured detection.
2. **Merchant passports change nothing.** `joined_passports_off` and `joined_passports_on` are identical (0.9563 and 0.7355 precision).
3. **It misses its own false-positive target.** `results/metrics.csv`: `false_positive_rate` is 0.0258 against a target of <= 0.01, `met=False`.
4. **It tests on its own world.** That world has 2 banks, 40,000 accounts and 264 planted rings, all from `gen/generator.py`. Ring detection of 0.97-0.99 across most attacker scenarios (`results/attacker_table.csv`) shows how easy that world is.

### SENTRY
1. **Recall is 19% on the shared view at its default threshold** (README results table: TP 19, FN 81). Two of its six planted patterns, DMR and RBF, score 0/13 and 0/19.
2. **Its better operating point is tuned in-sample.** The F1-optimal threshold of 48 "was chosen on the same labelled data it is reported on" (README). Everything comes from one seed (42) and 2,000 accounts.
3. **The "shared view" pools all the data.** `backend/app/services/data_access.py:11` says: "every bank's transactions pooled, account IDs replaced by HMAC pseudonyms". Its own limitations list "pooled pseudonymised data".
4. **It does not scale.** The demo is capped at 2,000 accounts and 30,000 transactions, and it runs on SQLite with one worker thread ("Known limitations").

### MuleGuard
1. **Its world is saturated.** On 20 seeds, GBM reaches PR-AUC 0.998 and logreg 0.994 on `standard` (`docs/results/v3_20_worlds/benchmark.txt`). When a plain logistic regression nearly solves the task, the simulator is the result, not the detector. MND's README makes this exact point about its own mock (PR-AUC near 0.99, "not a result").
2. **It is small and short.** README: "Thirty days, about 2,000 accounts". The detector "has never been run on real bank data".
3. **One precision lever relies on an assumed oracle.** M3 assumes the bank can tell salary credits apart, and it is worth 4-6 points of precision (README, "salary assumption").
4. **It offers no privacy** ("Not privacy-preserving... one shared view of all banks").

### MuleScope
1. **It is a toy at scale.** There are 959 legitimate accounts and 10 rings per seed, and 48,000 transactions (README "Results").
2. **Its "keyed-hash tokens" are not keyed and are truncated.** `generate.ts:83` builds the token from `fnv1a(salt:bank:id)` and slices it to 6 hex characters (24 bits). `rng.ts:55` describes FNV-1a as a non-cryptographic 32-bit hash. That is not a keyed MAC, and it will collide at scale.
3. **Sharing barely changes detection.** Recall is 0.90 for each bank alone versus 0.92 shared (README). The "36% to 100%" figure measures ring visibility, not detection.
4. **The "golden hour" claim rests on its own simulator.** The README calls it "an upper bound".

### MuleTrace
1. **Evaluation sets are tiny and heavy on mules.** `data/eval_results.json` gives `eval_dev` 267 accounts / 2,204 transactions / 42 positives (about 16% prevalence), and `eval_heldout` 294 / 2,473 / 46. Real laundering prevalence is far lower: 0.177% of transfers in IBM HI-Small.
2. **Headline numbers go through a tuned policy.** The "operational policy" (">= 65 + >= 2 families") was frozen on `eval_dev` and lifts precision. In the same JSON, the plain `cross_bank_graph_aware` mode gets precision 0.7347 / 0.8667 / 0.7708 / 0.5435 across the four sets, against README figures of 94.6 / 100 / 92.3 / 78.1%.
3. **"Scale" means 1,006 accounts and 10,285 transactions** (README benchmark).

### CHAKRA-DPI
1. **Detection barely beats chance.** ROC-AUC is 0.5948 and priority recall is 0.1026 (README section 7).
2. **Its central feature gets zero weight.** "The baseline logistic regression assigns weight 0.0 to V_p" (README limitations). Detection is "driven mainly by Z_dormancy", and clipping that feature drops recall from 10.26% to 0.0%.
3. **The privacy layer is mocked** (`token_service/hsm_mock.py`, "not a hardware-certified... HSM"). Its strength is plumbing, not finding mules.

## Honest concessions

1. **"MND is single-institution and does not simulate silos."** This is correct. MND does not compare a bank alone with a shared view, and it has no privacy layer. Its view covers all banks in the IBM data (accounts are bank-prefixed). Answer: the official FIN06 text asks for cross-institution flow, which MND traces and queries (`cross_bank_flow`). Privacy-preserving sharing is listed as depth, not as a required item. Also, rivals' silo A/Bs are small (MuleScope: recall 0.90 vs 0.92) or negative (Axentra: 0.974 alone vs 0.956 joined).
2. **"Low precision."** At a 2% budget on a test tail of about 1.016M transfers (roughly 20,300 alerts) with a 0.177% base rate, 38% recall works out to about 3.4% precision. That is derived arithmetic, not a committed number. It is about a 19x lift at a realistic base rate. Rivals' 90%+ precision comes from worlds with 5-16% mule prevalence that they designed themselves.
3. **"No cluster visualisation, no UI."** Conceded. `candidate_networks` returns a table of clusters and the figures are metric plots. MND has a CLI, SQL and a ranked queue with reasons, but no graph view.
4. **"Results aren't in committed result files."** Partly conceded. Headline numbers appear in the README, `docs/aml_design.md` and two figures labelled "real IBM-AML". They come from `run_model.py` and `scripts/make_figures.py` once the public Kaggle file is placed in `data/aml/`, which is not committed because of its size. Tests could not be run in the arena sandbox (sklearn is not installed). CI runs them.
5. **"Mock PR-AUC 0.99."** MND says this itself and calls it "a property of synthetic data, not a result". That is the honesty other contestants lack.
6. **"No explicit false-positive rate, no analyst appeal workflow."** False positives follow from precision at the budget. There is no maker-checker or appeal path. MND is the detection core, not the case-management product.
