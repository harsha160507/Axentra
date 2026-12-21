# MuleGuard: opening brief (Round 1)

## Thesis
FIN06 asks for six concrete things: cross-institution flow, honest high-volume hubs that look like mules, a synthetic graph with legit hubs and planted patterns, risk scores with reason codes, cluster visualisation, and precision / recall / false-positive measurement. MuleGuard delivers all six, and it is the only contestant whose numbers hold up under scrutiny: 20 held-out worlds per scenario, three scenarios, four budget-matched baselines, ablations, a reporting-rate sweep and a factor-by-factor failure analysis, all saved as CSVs. Its detector needs no fraud labels, so its accuracy does not come from training on the simulator's answer key, which is what the supervised rivals do. Where it fell short, it says so with the evidence attached. Judges should reward measured truth over dashboards and big headline numbers.

## Case on each criterion

**1. Problem-statement fit (item by item against the official text)**
- *Cross-institution flow:* five banks with uneven shares (`muleguard/config.py:42-43`). Signal R5 scores spread across banks (`scoring.py`), and every ring summary reports `banks`/`bank_list` (`evaluate.find_rings` docstring, `evaluate.py:114-138`). The case file names the banks that need to see the ring (`dashboard/casefile.py`).
- *Legit high-volume hubs vs anomalies:* eight legitimate roles: regular, merchant, payroll, remitter, landlord, student, pooler, trader (`generator.py:28`). Merchants have lognormal "a few very busy shops" weights (`generator.py:248`). Reductions M1 (retail hub) and M2 (payroll) are scored as explicit counter-evidence, and bridges with more than 50 counterparties ("a shop") cannot join rings.
- *Synthetic graph with planted patterns:* six ring kinds: fast, slow, rented, small, camouflaged and offramp (`config.py:16`), plus structuring (`config.py:145,196`).
- *Risk scores with reason codes:* R1-R8 and M0-M3, each a documented linear ramp with a plain-English sentence (`scoring.py:_signal_text`, `_reduction_text`).
- *Cluster visualisation:* ring graphs drawn left to right in money-flow order (`dashboard/graph.py:_flow_layout`), shown in `docs/images/network.png`.
- *Precision, recall, false positives:* precision, recall, F1, PR-AUC, money-weighted recall and rings caught (`evaluate.py`). False positives are broken down by role (`evaluate.py:310`, `fp_by_role`, plotted in `app.py:596`). Every missed mule and every false positive is listed (`evaluate.py:331-332`).

**2. Novelty**
- *Newest-first matching* for holding-time features (`features.py:_dwell_features`). It recovers rented and salaried mules whose old balance makes FIFO matching say the money "stayed for weeks". In the v2→v3 results, recall on `hard` went from 0.768 to 0.858 with no change to points, ramps or thresholds (README "How the results got here"; `docs/results/v2_harder_worlds/`, `v3_revised_scorecard/`).
- *Time-ordered taint propagation* from victim reports (`features.py:propagate_taint`). Money that left before tainted money arrived stays clean.
- *R8, "fed by pass-through accounts"*: a second-order network signal.
- *Bridge-account ring linking*: one unflagged go-between that forwarded at least 50% within 72 h joins two flagged accounts (`evaluate.py:43`). Bridges are shown to the analyst as possible missed mules.

**3. Scalability**
The features are vectorised pandas group-bys (`features.py:_flow_aggregates`, `_inflow_share_from`). The scorecard is O(accounts) arithmetic with no training step and no model to retrain when typologies drift. `replay.py` re-runs the detector day by day, which shows it runs incrementally on a cumulative window. Weakness: worlds are 2,000 accounts over 30 days (stated in the README). See Concessions.

**4. Core idea**
An explainable, label-free scorecard. Every point of every score traces to one feature an analyst can check, and known innocent shapes are subtracted as named reductions. Rings are then formed only from flagged accounts plus bounded bridges. The idea is simple enough to audit and strong enough to beat a pass-through rule by about 4x on `hard`: precision 0.929 vs 0.220 and rings caught 86% vs 23% over 20 worlds (`docs/results/v3_20_worlds/benchmark.csv`).

**5. Viability**
- Upload your own CSVs; bad rows are dropped *and counted* (`muleguard/ingest.py:prepare_inputs`).
- 177 test functions across 9 files. CI runs lint, mypy and tests on Python 3.12 and 3.13 with `--cov-fail-under=95` (`pytest.ini`, `.github/workflows/tests.yml`).
- The detector never reads labels. Ground truth sits in separate tables that only `evaluate.py` reads, and tests enforce this.
- The only simulator-written field it uses is the M3 salary marker, and every benchmark also reports "scorecard without M3": precision 0.895 vs 0.953 on `standard` over 20 worlds (`v3_20_worlds/benchmark.csv`).

**6. Practical value**
- *Budget-matched evaluation:* every baseline is judged at the scorecard's alert count, which is how an analyst team with a fixed queue actually works.
- *Replay with lead time:* `replay.py:ring_lead` shows when each ring would first have been raised and how much cash-out was still ahead. On standard seed 42, 95% of exits were still ahead. The README labels this one world and an upper bound.
- *Case file per ring:* accounts, reasons, money in, exits and the banks to notify (`dashboard/casefile.py`).
- *Money-weighted recall* of 0.98 on `standard` and 0.91 on `hard` over 20 worlds: the rupees, not just account counts.

## Attacks on each rival

### Axentra (host)
1. **Its own cross-bank table undercuts its thesis.** Bank A *alone* catches 97.4% of rings; the joined view catches 95.6% (`results/crossbank_table.csv`). The README concedes that "the join reaches the same rings as both banks' own scores combined" (README, Cross-bank table).
2. **One world.** Every number comes from a single generator seed (`gen/config.yaml:4`, `seed: 20261219`), with two banks. There is no seed-to-seed variance at all; the Wilson intervals only describe sampling within that one world.
3. **Post-hoc rule to pass targets.** At first evaluation, precision at freeze was 73.6% and the false-positive rate 5.4%, both missing target. A "hold rule" was added *after* seeing the results, and that is what lifted precision to 96.7% (README Metric table). The false-positive rate still fails its own target: 2.6% against a 1% target (`results/metrics.csv`).
4. **Supervised on the simulator's own labels.** LightGBM `p_mule` is trained on the same generator's ground truth. MuleGuard shows that this setup flatters a model (gradient boosting reaches PR-AUC 0.99 here), and a bank has no such labels.

### SENTRY
1. **Recall of 19% in the shared view and 7% single-bank** at its default threshold of 70 (README, Performance evaluation). Two of its six planted patterns (DMR, RBF) score **0/13 and 0/19 even with shared data**.
2. **One world, seed 42.** Its best F1 comes from threshold 48, which it labels itself as "optimistic in-sample".
3. **The "privacy" is pooled data.** HMAC pseudonyms under one shared secret (`backend/app/core/security.py:14`) put every bank's transactions in a single view. Its own README says "pseudonymisation is not anonymisation". In privacy terms this is the same as MuleGuard's shared view, plus a hash.
4. **Its only baseline is its own single-bank run** (`backend/app/evaluation/comparison_evaluation.py`). There is no simple-rule or budget-matched comparison.

### MuleScope
1. **Its silo experiment shows sharing barely matters for detection.** Recall is 0.90 for each bank alone vs 0.92 shared (README, "Why sharing matters"). The 36%→100% figure measures ring *visibility*, not detection.
2. **Five seeds with 10 rings each (`DEFAULT_CONFIG`, `src/engine/generate.ts:23`), no held-out scenario, and no tuning/test seed split is documented.** The headline table's only baseline is "top 49 by counterparties", a straw man that scores 0.00 (README Results). There is no trained-model comparison.
3. **Misses its own hard case every time.** The low-and-slow ring is missed on all five seeds, and the golden-hour replay says it "never triggers an alert" (README).
4. **Its "keyed-hash tokens" are a 24-bit slice of non-cryptographic FNV-1a** (`src/engine/rng.ts:56`), salted with `consortium-salt-${cfg.seed}` (`src/engine/generate.ts:73,83`), a value derived from the public seed. That is a display label, not a privacy mechanism.
5. 12 tests (`tests/engine.test.ts`).

### MuleTrace
1. **Small, single-seed cohorts.** Each dataset is one seed with 42-46 mules and 21-25 merchants (README table). "0/21 merchant FP" is a count on 21 accounts.
2. **On its own blind set, precision falls to 78.1%** (`challenge_blind`, seed 314159).
3. **Heavy process scaffolding over substance**: `MASTER_PROMPT.md`, `MASTER_PROMPT_V2.md`, `GAP_ANALYSIS.md`, `FINAL_VERIFICATION.md`, `HANDOFF.md`. The "Four Signature Novelties" are UI and API features (reveal, timeline, packet checksum), not detection methods.
4. **No label-free or budget-matched baseline.** Its comparison is local vs shared views of its own detector.

### CHAKRA-DPI
1. **Detection barely beats chance.** On its test split, ROC-AUC is **0.5948** (CI 0.539-0.649), PR-AUC 0.188, recall 10-12% (`docs/generated/evaluation/detection_metrics.json`). Plumbing that carries a detector this weak protects nothing.
2. **Supervised logistic regression on its own synthetic labels** (`data/models/baseline_lr.json`), with a single train/val/test split (`data/splits/manifest.json`).
3. Privacy infrastructure (vault, HSM mock, PSI benchmark) is depth beyond the brief, not a substitute for the brief's "measure precision, recall and false positives", and on that item it fails.

### mule-network-detection (MND)
1. **Departs from the brief.** It uses IBM's AML dataset with no synthetic generator of its own, no planted legit hubs it controls, no mule rings and no cross-bank analysis. The arena rules flag this setup explicitly.
2. **Transaction-level PR-AUC of 0.037** (README Results). Its top 2% review budget catches 38% of laundering transfers.
3. **Its headline numbers are unbacked in the repo.** No result file is committed; the only file under `docs/img/` is a `.gitkeep`. Every figure needs an external download to reproduce.
4. No ring or cluster output, and no reason codes per ring.

## Honest concessions
- **No privacy-preserving sharing.** We assume one shared view (README, Honest limitations). Answer: the official brief does not require privacy. SENTRY's and MuleScope's "tokens" are also pooled data with a hash, and Axentra's join adds no rings over its banks' own scores (`crossbank_table.csv`).
- **Supervised models beat our scorecard** by 3-6 points of precision and 3-5 of recall over 20 worlds. We publish this ourselves. Those models are trained on labels from the same simulator; ours uses none.
- **Post-hoc changes.** The data was made harder after v1 (precision 1.000), and R1/R8 were changed after `hard`/`shifted` had been seen. All three stages are kept in `docs/results/v1..v3` and disclosed. The 20-world run changed nothing.
- **Split rings that never pay each other** are not rejoined, because `find_rings` links only through money or one bridge. Ring kinds top out well below 100 members (`config.py:126-129`). This is the main gap against an adaptive operator.
- **Small worlds** (2,000 accounts, 30 days), and no real-data validation. The README says so first.
- **A payroll-mimic loophole remains** when no victim has reported (those mules score about 24 and are missed). We documented it ourselves rather than hide it.
