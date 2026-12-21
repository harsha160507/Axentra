# Judge 2: Novelty

Criterion: ideas that go beyond standard practice (velocity rules, degree centrality, off-the-shelf GBM on tabular features, Louvain on the raw graph). A mechanism earns credit only when it is implemented and the repo's own results show it doing something. Renamed standard techniques earn little. I spot-checked each advocate's main novelty claim in the repo (paths below are relative to each repo root).

## 1. Score table

| Repo | Score | Rank | One-line verdict |
|---|---|---|---|
| Axentra | 8 | 1 | Link edges built from operator traces rejoin money-disconnected ring fragments, with a measured on/off effect. Also has an adaptive-attacker table and a disclosure-budget framing. Passport inert; join adds no rings. |
| MuleScope | 7 | 2 | The golden-hour causal replay ("money still stoppable at alert time") and victim-contact lists are new, implemented, measured framings. The silo A/B is shared with three rivals. |
| MuleGuard | 6 | 3 | Newest-first (LIFO) dwell matching and time-ordered taint propagation are clever, and newest-first is ablated (hard recall 0.768 to 0.858). The rest is a well-evaluated standard scorecard. |
| SENTRY | 5 | 4 | One-to-one Hungarian ring matching that penalises cross-bank fragmentation is a real evaluation idea. The detector is standard (IsolationForest plus noisy-OR), and no headline number is in a committed result file. |
| MuleTrace | 4 | 5 | Per-family home-vs-shared decomposition and a censored detection timeline are backed by committed JSON. The partial-bank-subset capability is never measured, the blind challenge is a UI game, and the "pseudonyms" are unkeyed. |
| CHAKRA-DPI | 3 | 6 | Epoch-overlap HMAC, PSI-vs-HMAC benchmark and proportional liens are real privacy and recourse engineering. They are mostly standard KMS practice plus arithmetic, around a 4-feature LR with ROC-AUC 0.59. |
| MND | 2 | 7 | Strictly-before streaming features with a prefix leakage test is good hygiene, not a new mechanism. The detector is off-the-shelf HistGradientBoosting on burst and degree features. |

## 2. Per-repo reasoning

### Axentra (8)
The strongest novel mechanism in the field is the link-edge layer (`core/links.py`): common exit, common source, opening cohort, shared fingerprint and synchronised timing, combined as 1 - Π(1 - w). It is built specifically to rejoin rings whose fragments never pay each other. Unlike most "novelties" here, it has an on/off ablation (`results/spine_demo.md`, "Whole world"):
- split_shared rings recovered: 8/59 with links off, 22/59 with links on;
- active planted rings recovered at Jaccard ≥ 0.5: 162/252 off, 177/252 on.

The adaptive attacker table (`results/attacker_table.csv`) is a new evaluation design. It rebuilds every ring under 15 evasions, with Wilson intervals and a held-out trading-wash typology.

I accept the rivals' attacks on three points:
- The merchant passport changes nothing: the on and off rows are identical (`attacker_table.csv`; `p6_eval_summary.md` line 55).
- The disclosure curve (`results/disclosure_curve.csv`) is flat at 0.9563 from 4.7% to 19.5% disclosure, and the join does not beat the banks' own scores combined (`crossbank_table.csv`). The privacy framing is novel, but it is not shown to buy detection.
- `split_clean` still scores 97.6% without shared traces, so per-account LightGBM carries much of the ring-detection rate. The links improve ring *structure*, not ring *catch*.

Axentra's rebuttal correctly pointed out that the "0.974 vs 0.956" comparison uses different denominators.

### MuleScope (7)
`src/engine/goldenHour.ts` is a genuinely new evaluation instrument. It replays each ring transfer by transfer, binary-searches the first moment the causal score crosses the threshold, and splits exited money into "before alert" and "after alert". The question it answers is "how much was still stoppable?", not "was it flagged?". This is implemented, reproducible (`scripts/golden.ts`) and reported: median 2.9 h to alert, with 91-93% of cash-out still inside.

`likelyVictims` (`score.ts`, used in `App.tsx`) turns detection into victim outreach, and the silo replay shows it rising from 13 to 78. That is a new framing of what sharing buys.

I reject two of MuleScope's claims:
- **The silo replay (`silo.ts` `bankView`) is not unique.** SENTRY, MuleTrace and Axentra all run same-code silo-versus-shared comparisons.
- **FIFO dwell is not novel.** It is standard per-rupee matching, and MuleGuard goes a step further with LIFO.

Clustering is union-find (`cluster.ts`), which is standard. The "keyed-hash" claim is false (FNV-1a), but no novelty credit rested on it.

### MuleGuard (6)
Newest-first matching (`muleguard/features.py` lines 122-160, used by `_dwell_features`) is a small but real insight. FIFO makes a salaried or rented mule's old balance look like money that "stayed for weeks". Unlike most novelties here, its effect is measured: recall on `hard` rose from 0.768 (v2) to 0.858 (v3) with points unchanged (README stages table; `docs/results/v2_harder_worlds/`, `v3_revised_scorecard/`). The caveat is that the change was chosen after an error analysis on held-out results, which MuleGuard itself discloses.

Other credited items:
- Time-ordered taint propagation (`propagate_taint`).
- Bridge-account ring linking.
- The report-rate sweep (`report_rate_sweep.csv`), a thoughtful evaluation.

The core detector is a hand-weighted additive scorecard, which is standard practice. Its 20-world, budget-matched protocol is excellent discipline, but good ML hygiene is not a new mechanism. It has no cross-bank or privacy mechanism at all. I accept MuleGuard's own concession that it cannot rejoin split rings.

### SENTRY (5)
`backend/app/evaluation/ring_evaluation.py::match_rings` uses `linear_sum_assignment` so that, in the silo view, each bank's fragment competes as a separate candidate. That makes ring fragmentation cost points, the most problem-specific evaluation design in the field. The label firewall is also enforced by tests: `tests/test_detection_engines.py` line 188 asserts no label attributes on nodes, and `test_identifiers_do_not_determine_risk` renames nodes.

The detector itself is IsolationForest plus seven indicators and four flow detectors fused by noisy-OR, which is standard.

I accept two rival attacks:
- **The numbers are unbacked.** The headline figures (recall 7% to 19%, ROC-AUC 0.892 to 0.931, 1 to 6 rings matched) appear only in the README. `git ls-files` shows no committed result file.
- **The novel metric mostly reports failure.** It reports 6/23 rings matched, and two typologies are never caught in either view.

"Visibility as the only variable" is not unique to SENTRY: MuleScope, MuleTrace and Axentra do the same.

### MuleTrace (4)
`backend/app/novelties.py` holds four items under a self-applied "Signature Novelties" label, which its own advocate admits is promotional.

Two of them are backed by `data/eval_results.json`:
- the per-family home-versus-shared decomposition (`compute_evidence_reveal`);
- the censored detection timeline (`detection_timeline_summary`: 19 shared-only, 0 local-only, 8 neither).

That timeline, however, shows median lead time 0 for accounts both views catch. The "early detection" framing therefore adds little beyond the A/B.

The partial-bank-subset capability is real in code (`graph.py` `build_snapshot_graph`, scope `'<BANK1>,<BANK2>'`). No committed result measures it, though, so the "what if only 2 of 4 banks collaborate?" claim is unbacked as a finding.

The other two items earn little:
- **The Blind Merchant Challenge** is an analyst UI game.
- **The Minimal Evidence Packet** uses unkeyed SHA-256 tokens (`_account_token`, conceded).

The detector is a points-based family scorecard with a two-family gate, which is standard. I reject the claim that the blind cohort is "independently generated", because it comes from the same `simulator.py`.

### CHAKRA-DPI (3)
CHAKRA's novelty is in plumbing, not detection.

Implemented and measured:
- `MockHSMService.tokenize_with_overlap` and `measure_linkage_continuity` (`src/token_service/hsm_mock.py` lines 356-383). Epoch HMAC with a dual-key window is standard key-rotation practice, applied competently.
- `psi_benchmark.py` with `docs/generated/psi_vs_hmac.md`. This is an honest engineering comparison against textbook DH-PSI, not a new mechanism.
- The proportional "surgical lien" (`eval_report.md` §4). It is a fresh framing of recourse, but it is arithmetic on disputed inflow, with no detection consequence.
- The unjoined-bank blind spot experiment, a nice idea that rests on just 2 mules.

The detector is a 4-feature logistic regression with ROC-AUC 0.5948. One feature has zero weight, and clipping another kills recall; both are conceded. So no detection novelty survives.

The rivals' attack that ring badges are hard-coded scenario text (`ui/data_service.py`, raised by SENTRY) was not rebutted by CHAKRA.

### MND (2)
The best MND novelty claim is `tests/test_graph_features.py::test_prior_features_use_no_future_info`, which recomputes features on every prefix and asserts the early rows are unchanged. It is a rigorous leakage guard, and I verified it exists. It is still testing hygiene, not a new detection mechanism.

The other claims are standard:
- Burst concentration (`graph_features.py` `dst_in_burst` and `src_out_burst`) is velocity and fan-in/fan-out counting.
- The model is `HistGradientBoostingClassifier`, exactly the "off-the-shelf GBM on tabular features" this criterion discounts.
- Splitting streaming from retrospective features is standard practice.

The `priority = risk * log1p(value) * concentration` queue is a small heuristic, backed only by a README claim with no result file. `candidate_networks` grows ego-network stars, which is standard.

I accept MND's correction that the IBM set is synthetic and multi-bank. That bears on fit, not novelty, and MND has no cross-bank mechanism of its own.

## 3. Debate notes

**Hardest-landing attacks**
- **Against Axentra: the join and the passport.** "Passport on and off are identical" (SENTRY, MND, MuleTrace) and "the join adds no rings" landed squarely. They show two of Axentra's four headline novelties do nothing measurable. Axentra conceded both, and the link-edge ablation is what keeps it first.
- **Against SENTRY: "no committed result files"** (CHAKRA, MuleTrace). Its most distinctive contribution, the Hungarian ring metric, is real code, but every number it produced is unbacked under Rule 1.
- **Against CHAKRA: the "one feature in disguise" collapse.** No detection-side novelty is left to credit.
- **Against MuleTrace: the unkeyed `TOK-*` tokens** (Axentra, CHAKRA). This undercut its "Minimal Evidence Packet" novelty.
- **Against MuleScope: shared silo experiment and toy hash.** Several advocates noted the silo experiment is not unique and that its "keyed-hash" is FNV-1a. This trimmed MuleScope's claim to "three ideas no rival combines". The golden hour still stands alone.

**Advocates who lost credibility**
- **MuleGuard and MuleScope** both asserted that MND's `docs/img/` held only `.gitkeep`, which was false. Both corrected themselves in rebuttal, which limits the damage.
- **MND's "only contestant at bank-transaction scale"** was false: Axentra's world has 2.4M transactions.
- **MuleTrace overstated its novelties.** It called its blind cohort "independently generated" (same `simulator.py`). It also pitched "what if only 2 of 4 banks collaborate?" as a novelty, but no committed result measures it.
- **CHAKRA's comparison was wrong.** It presented "join 0.956 vs bank A alone 0.974" as like-for-like, though the two rates use different ring denominators.

SCORES_JSON: {"Axentra":8,"SENTRY":5,"MuleGuard":6,"MuleScope":7,"MuleTrace":4,"CHAKRA-DPI":3,"MND":2}
