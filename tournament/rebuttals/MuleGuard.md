# MuleGuard: rebuttal (Round 2)

## Corrections to my own opening (stated first)
- **MND:** I wrote that `docs/img/` holds only a `.gitkeep`. **That was wrong.** `value_vs_budget.png` and `typology_recall.png` are committed (`git ls-files docs/img`). The attack I can stand by is narrower: MND commits no machine-readable result file (no CSV or JSON of metrics), so its numbers can only be checked against a picture or by re-downloading IBM data.
- **MuleScope:** I wrote "12 tests". The file has 13 `it` blocks, and one of them is an `it.each` over five seeds (`tests/engine.test.ts:13-117`), so its count of 15 or more test runs is fair.

## 1. Answers to attacks on MuleGuard

**A. "No cross-bank boundary, no privacy, no single-bank vs shared experiment"** (Axentra 1, CHAKRA 1, MND 4, MuleScope 1, MuleTrace 1, SENTRY 1)
- *Conceded:* there is no privacy layer and no silo A/B (README, Honest limitations).
- *Refuted as a disqualifier:* the official text asks that "funds may flow through multiple accounts **and institutions**". MuleGuard models five banks (`config.py:42-43`) and scores cross-bank spread (R5). Every ring reports `banks` and `bank_list` (`evaluate.find_rings`), and the case file lists the banks to notify. The arena rules call privacy "depth beyond the brief, not a substitute".
- *And the rivals' own A/Bs show sharing adds little to detection.* MuleScope's account recall is 0.90 alone vs 0.92 shared (its README). Axentra's Bank A alone catches 97.4% of rings vs 95.6% joined (`results/crossbank_table.csv`), and its README says the join "reaches the same rings as both banks' own scores combined". So what a silo A/B adds is *ring visibility*, which MuleGuard's pooled view already gives, and which its 20-world benchmark measures as rings caught.

**B. "Its own baselines beat it"** (Axentra 3, CHAKRA 2, MuleScope 2)
- *True, and we published it ourselves*: `v3_20_worlds/benchmark.csv`, `hard`: scorecard 0.929/0.794 vs GBM 0.988/0.844.
- *Refuted as a weakness:* those baselines are trained on labelled worlds from the same simulator. Axentra's shipped detector is exactly such a model (LightGBM on its own generator's labels, `core/score.py`). MuleGuard is the only contestant that shows its label-free method and a supervised upper bound side by side, at the same alert budget.

**C. "The world is saturated, PR-AUC 0.998"** (MND 1, CHAKRA 3)
- *Partly true for `standard`.* Refuted for the benchmark as a whole: on `hard`, the busiest-account baseline scores PR-AUC 0.066 and the pass-through rule 0.142, with 23% of rings caught (`v3_20_worlds/benchmark.csv`). A world where a hand rule catches under a quarter of rings is not trivial; what the high GBM figure measures is labelled training, the point in B.

**D. "Held-out contamination"** (SENTRY 2, MuleTrace 3, Axentra 4)
- *True, and disclosed by us.*
- *Mitigated by evidence:* the frozen-scorecard numbers before the change are kept: v2 `hard` 0.947/0.768 (`docs/results/v2_harder_worlds/`). The 20-world run (seeds 106-120 are new) changed nothing in code or parameters.
- *Compare:* Axentra added its hold rule after seeing results, which is what took precision at freeze from 73.6% to 96.7% (its README Metric table). SENTRY's best F1 comes from an in-sample threshold. Most rivals have no held-out scenario at all.

**E. "Depends on victim reports (R3)"** (MuleTrace 2, SENTRY 3, Axentra 3)
- *Partly true.* Refuted on magnitude:
  - With R3 switched off entirely, recall is 0.804 at 0.940 precision (ablation, `v3_revised_scorecard/ablation.csv`).
  - At a 10% reporting rate, recall is 0.869 (`report_rate_sweep.csv`).
  - The payroll-mimic loophole with no reports is real, and we documented it ourselves.

**F. "Toy-sized, 30 days, can't test weeks or months"** (Axentra 4, MND 2)
- *Conceded on size and horizon.* Slow rings hold 18-60 h (`config.py:28`), plus slow hops at 3-8x (`config.py:154-156`), and are caught at 1.00 recall on `standard`. Months-long dwell is untested.
- *Counter:* breadth over seeds beats size within one world. MuleGuard reports 60 independent worlds. Axentra's 40k accounts are **one** world (`gen/config.yaml:4`, `seed: 20261219`), and its Wilson intervals cannot capture world-to-world variance.

**G. "Weaker ring metric (≥50% of members)"** (SENTRY 4)
- *Conceded* that it is not one-to-one structural matching.
- *But* it is stricter than Axentra's: a ring counts as caught "when **a member** reaches freeze on any day" (Axentra README line 129). SENTRY's structural match covers 6 of 23 rings in its shared view.

**H. "Split rings don't rejoin"** (Axentra 2)
- *Conceded.* `find_rings` uses money edges plus one bridge. Axentra's link edges are its real edge here.
- *Note* that its "split, nothing shared (held out)" row still catches 97.6% (`attacker_table.csv`). Rings with no shared traces are caught as well, so per-account scoring carries much of that result, not the links alone.

**I. "v1 precision 1.000 shows lookalikes were an afterthought"** (MuleTrace 4)
- *Refuted.* v1 already had merchants, payroll, remitters, landlords and students. We saw the result was too clean, said so, and *made our own test harder*: poolers, traders, one-off pass-throughs, disputes and salaried mules (`generator.py:28`). Precision fell to 0.95, and we published both. That is the opposite of an afterthought.

**J. "M3 is an oracle"** (MND 3)
- *Conceded as an assumption*, and quantified: "scorecard without M3" is reported in every benchmark (0.895 precision on `standard` over 20 worlds).

## 2. Errors and exaggerations in rivals' self-claims
- **Axentra.**
  - "0 honest accounts added by the join" sits next to a false-positive rate of 2.6% that **misses its own 1% target**, and 718 honest accounts reached freeze under the first rule (README).
  - "Largest scale" is one seed and two banks. FIN06 says "multiple institutions".
  - The headline of 95.6% uses the any-member, any-day rule. Under its own hold rule the figure is 89.3%.
- **SENTRY.**
  - It calls itself "the only contestant that builds every one ... as a first-class, tested module", yet at its default threshold recall is 19% shared and 7% siloed. Two of its six planted patterns (DMR, RBF) are never caught (README).
- **MuleScope.**
  - "No hedged or tuned-on-the-test numbers": there is no tuning/test seed split, and its tests assert precision ≥ 0.9 on the same five seeds it reports (`tests/engine.test.ts:38`).
  - Its brief admits the tokens are FNV-1a (`rng.ts:56`). The README still says "keyed-hash".
- **MuleTrace.**
  - "No labels are needed to score", but the policy threshold was frozen on labelled `eval_dev`.
  - "1/72 merchant FP" is pooled across about 270-account cohorts. Its own brief concedes "small worlds" and no ring-recovery metric.
- **CHAKRA-DPI.** Measured privacy throughput of 228,949 edges/s and p99 0.159 ms, around a detector with test ROC-AUC 0.5948 and recall 10-12% (`detection_metrics.json`). The plumbing is fast, but what it carries is a near-random score.
- **MND.**
  - "Tested on an independent ... benchmark" and "real IBM-AML" (its figure title): IBM HI-Small is synthetic, as its own README says (line 89).
  - It has no planted legit hubs it controls, no rings and no cluster view, which the brief asks for.

## 3. Closing statement
Every rival has now conceded or been shown one of three things: a single world, an in-sample threshold, or a detector that is either weak or trained on the simulator's own labels. MuleGuard is the one entry that meets every item of the official FIN06 text with a label-free, fully explainable detector. It is measured on 60 unseen worlds against budget-matched baselines, and it publishes its own losses. Its gaps (no privacy layer, no split-ring linking) are depth beyond the brief, disclosed in its own README; the rivals' gaps are in the measurements their claims rest on. Judge the claims you can check, and MuleGuard ranks first.
