# FIN06 Tournament: Final Report of the Chief Judge

*Seven money-mule-detection repositories, six criterion judges, one Chief Judge. Axentra hosted the tournament. It got no advantage, and I checked the result for host bias (see section 7).*

---

## 1. Verdict

**Axentra wins.** It scored highest on five of the six criteria: problem fit, novelty, scalability, viability and practical value. Its mean is 7.83, more than a full point ahead of second place. The Core Idea judge ranked it third, behind MuleTrace and MuleScope, because its token join and merchant passport add nothing measurable. That is a real weakness, but it is not enough to change the overall result. **MuleScope is a clear second.** It is the most honest and reproducible end-to-end answer to the brief, and it is the only entry whose numbers a judge re-ran and confirmed on unseen seeds.

---

## 2. Final standings

The ranking uses equal weights (mean of the six judges). As a check I also computed a "hackathon" weighting that counts problem fit and viability twice, because a hackathon brief rewards "does it answer the question" and "does it actually work" most. **The ranking is identical under both.**

| Rank | Repo | Mean (equal weights) | Hackathon weighting (fit ×2, viability ×2) | One-line reason |
|---|---|---|---|---|
| 1 | **Axentra** | **7.83** | **8.00** | First on 5 of 6 criteria. Largest reproduced run (40k accounts, 2.4M tx), measured link-edge ring rejoining, best analyst desk. The join and passport are inert. |
| 2 | **MuleScope** | 6.75 | 6.88 | Tight, honest, reproducible answer to the brief: 5 banks, silo vs shared replay, a merchant-mitigation ablation, golden-hour replay. Toy scale and cosmetic tokens. |
| 3 | **MuleGuard** | 5.50 | 5.88 | Best measurement discipline (20 worlds, budget-matched baselines, CI). No institution boundary, and its own ablations show the cross-bank and merchant signals barely matter. |
| 4 | **MuleTrace** | 5.00 | 5.25 | Core idea best proven on its own data (Core Idea judge's #1), committed JSON. Tiny 230-295-account cohorts, 78% blind precision, unkeyed tokens, weakest scalability. |
| 5 | **SENTRY** | 4.92 | 5.00 | Most literal feature mapping, strictest ring metric, 202 tests and CI. The shipped detector misses 81% of mules, and the numbers are single-seed and README-only. |
| 6 | **MND** | 3.75 | 3.88 | Largest data volume (~5M IBM transfers), leakage-proof streaming features. No bank boundary, no cluster view, no merchant FP breakdown, PR-AUC 0.037. |
| 7 | **CHAKRA-DPI** | 3.50 | 3.50 | Best privacy and governance plumbing in the field around a detector that its own model card refutes (ROC-AUC 0.59, pass-through weight 0.0). |

---

## 3. Score matrix

Scores are 1-10, from each judge's `SCORES_JSON` line.

| Repo | 1. Problem fit | 2. Novelty | 3. Scalability | 4. Core idea | 5. Viability | 6. Practical value | Mean |
|---|---|---|---|---|---|---|---|
| Axentra | **9.0** | **8** | **8** | 6 | **8** | **8** | **7.83** |
| MuleScope | 8.5 | 7 | 5 | 7 | 6 | 7 | 6.75 |
| MuleGuard | 7.0 | 6 | 3 | 5 | 7 | 5 | 5.50 |
| MuleTrace | 8.0 | 4 | 2 | **8** | 4 | 4 | 5.00 |
| SENTRY | 7.5 | 5 | 4 | 4 | 3 | 6 | 4.92 |
| MND | 3.5 | 2 | 7 | 3 | 5 | 2 | 3.75 |
| CHAKRA-DPI | 5.0 | 3 | 6 | 2 | 2 | 3 | 3.50 |

Bold marks the top score in each column.

---

## 4. Why each repo stands where it does

### 1. Axentra (7.83)

**What the judges credited.** Axentra is the only entry that meets all six FIN06 items with committed result files. It has a real two-bank boundary (`xbank/join.py`), 0 of 300 lookalike merchant hubs reaching freeze or above, an SVG ring view, and precision, recall and FPR with intervals in `results/metrics.csv`. Its link-edge layer (`core/links.py`) is the field's strongest novel mechanism, and it is backed by an on/off ablation: split_shared rings recovered rise from 8/59 to 22/59, and all planted rings recovered rise from 167 to 184 of 264. Scale is demonstrated, not configured. A fresh clone regenerates 2.4M transactions and every result file byte for byte in about 26 minutes. On detection it has precision at freeze 96.7%, ring detection 89.3%, a +17.9-point gap over a budget-matched baseline, and robustness across 15 evasion scenarios. The analyst desk (maker-checker, challenge and reversal, a notice to the other bank, a queue ranked by reachable money) was judged the most useful in the field.

**What held it back.** The core idea is only half proven. The token join adds zero rings, and the disclosure curve is flat at 0.9563. The merchant passport changes no outcome. The headline catch rate comes mostly from per-account LightGBM. Other weaknesses: the hold rule was added after the test months were seen (it lifted precision from 73.6% to 96.7%), FPR misses its target (2.6% vs 1%), there is one world and one seed, reason codes are padded (only 424 of 2,980 flags have three real codes), there are only two banks, and there is no CI.

**Single biggest improvement.** Make the cross-bank join earn rings. Use a metric or scenario where one bank's view truly cannot see the ring, and show that the join closes the gap.

### 2. MuleScope (6.75)

**What the judges credited.** MuleScope was the closest rival on fit (8.5). It builds five banks, six typologies and deliberate lookalikes (payroll, utility, aggregator, flatmate cycles), uses R01-R10 reason codes with evidence sentences, and offers 2D and 3D cluster views. The `withoutMitigations` ablation proves the merchant handling: false alarms double when the mitigating codes are removed, on every seed. The golden-hour replay ("how much money was still stoppable when we alerted?") and victim call lists are genuinely new framings. Above all, it is trustworthy. The Viability judge re-ran it and every README figure matched. It also held on 8 unseen seeds (P 0.96-1.00, R 0.92-0.95) and on a world ten times larger. It is the easiest entry to demo: live static site, guided tour.

**What held it back.** Worlds are toys (about 1,000 accounts, 10 rings) running in a browser with in-memory state. The "keyed-hash" tokens are unkeyed 24-bit FNV-1a. There are no committed result files and no CI, and review decisions live only in `localStorage`. The threshold of 45 was hand-set on the same generator. The "36% to 100%" ring-visibility figure is partly true by definition.

**Single biggest improvement.** Commit result files and replace FNV-1a with a real keyed HMAC. Both are cheap, and they close the trust and privacy gaps that separate it from first place.

### 3. MuleGuard (5.50)

**What the judges credited.** It has the best evaluation discipline in the tournament: 20 worlds with standard deviations, every baseline run at the scorecard's alert count, ablations and report-rate sweeps committed for each version, 177 tests, and CI with 95% coverage. On the `hard` scenario the label-free scorecard reaches P 0.929 / R 0.794 / rings 0.861, against 0.220 precision for the pass-through rule and 0.016 for the busiest-account baseline. That is strong evidence against the "busy merchant looks like a mule" confound. Newest-first (LIFO) dwell matching is a small but real, ablated insight (hard recall 0.768 to 0.858). The CSV upload path makes it the easiest entry to try on a bank's own data.

**What held it back.** "Institutions" are only labels in one pooled view. There is no single-bank comparison and no privacy, and the Problem Fit judge treated that as its biggest gap against the brief's opening sentence. Its own ablations (found by the Core Idea judge, not by any rival) show that removing cross-bank spread *raises* precision, that the merchant reductions M1 and M2 do almost nothing, and that a simulator-written salary marker carries precision. It also has 2,000-account, 30-day worlds, Python-loop hot spots, post-hoc changes to data and detector, and no review workflow.

**Single biggest improvement.** Add a per-bank silo run, the same code on each bank's slice against the pooled view, so its excellent evaluation harness finally measures the cross-institution part of the brief.

### 4. MuleTrace (5.00)

**What the judges credited.** The Core Idea judge ranked it first. Its idea is "the same detector with two visibilities, plus a two-family gate against merchants", and both halves are vindicated in a committed, deterministic `data/eval_results.json`. On held-out data at a matched budget, the shared arm reaches P/R 1.000/0.826 against 0.763/0.630 for home-bank only. Local rules flag every merchant, while the engine flags none. It plants settlement hubs in each of four banks, the brief's "legit hubs" taken literally, and the Problem Fit judge verified its merchant-FP column. Its UI is slick and deployed.

**What held it back.** Scale is the weakest in the field (2/10). Cohorts have 231-294 accounts at about 16% prevalence, which inflates precision, and the largest world is 1k accounts. Blind-set precision is 78%. On the blind set, removing the cross-bank family actually *raises* F1 from 0.877 to 0.980, and the advocate left that out. The "independent" blind generator lives in the same `simulator.py`. Tokens are unkeyed SHA-256. There are 15 tests, no CI and one commit. As the user warned, its headline claims are inflated, and the judges discounted them.

**Single biggest improvement.** Run the same A/B on worlds 50-100 times larger with realistic prevalence (well under 1%), and report a ring-recovery metric.

### 5. SENTRY (4.92)

**What the judges credited.** It has the most literal structural mapping of the brief: six typologies including two that hop banks, payroll, merchant and remittance hubs, 13 reason codes, Louvain clusters in Cytoscape, false positives broken down by account type (merchants 0/180), and a single-bank vs shared A/B. Its one-to-one Hungarian ring matching, which makes fragmentation cost points, is the most problem-specific evaluation idea in the field. Its engineering is the best of the full-stack entries: 202 tests, CI, real HMAC-SHA256, a test-enforced label firewall, an append-only audit log, and a live demo. Its sharing lift (recall 7% to 19%, rings matched 1 to 6) is the cleanest causal comparison on offer.

**What held it back.** The detector does not work at its shipped threshold. It misses 81% of mules, two of six planted typologies (DMR and RBF) score zero in both views, and only 6 of 23 rings are matched. The 0/180 merchant result is vacuous when so little fires. All numbers come from one seed and appear only in the README. The secret defaults to `dev-only-change-me`. Viability (3) was decisive.

**Single biggest improvement.** Fix the detector: get DMR and RBF above zero, pick an operating threshold on a separate seed, and commit multi-seed result files.

### 6. MND (3.75)

**What the judges credited.** It processes the most data in the tournament: about 5.08M IBM HI-Small transfers, with a committed figure on a roughly 1M-row test tail. Its strictly-before streaming features are near-vectorised, and a test (`test_prior_features_use_no_future_info`) recomputes every prefix to prove there is no lookahead. It has a time split and CI. It is the only detector evaluated on a benchmark its authors did not build. Its triage queue (`risk × log1p(value) × concentration`) and DuckDB investigation queries are sensible analyst tools, and its reason strings never overclaim.

**What held it back.** It answers a different question from FIN06. Banks are key prefixes in one pooled graph, so there is no institution boundary, silo or join. It plants no legitimate hubs of its own, measures no merchant false positives (the README calls that "the central open problem"), and has no cluster view, no UI and no governance. Detection is weak in absolute terms: PR-AUC 0.037, about 3.4% precision at the 2% budget. No numeric result file is committed. Its "only contestant at bank scale" claim was false.

**Single biggest improvement.** Split the IBM data by bank, run silo vs shared, and add a merchant-FP breakdown. That would turn a solid single-pool AML model into a FIN06 entry.

### 7. CHAKRA-DPI (3.50)

**What the judges credited.** It has the best cross-bank plumbing and governance in the field. There is a database per bank, epoch-keyed HMAC with a dual-key overlap window, revocation, per-bank rate limits, an append-only ledger enforced by SQLite triggers plus a hash chain, a 60-day recourse SLA, notices in three languages, and no freeze route at all. It is also the only true streaming engine, with the only committed latency and throughput benchmark (scoring p99 0.159 ms). Its compliance tests ran 18/18 here, and its merchant surge cohort produced zero alerts.

**What held it back.** Its detector does not work, and its own model card refutes its core idea. The pass-through velocity feature has weight **0.0**. Detection rides on a local dormancy feature, and excluding two banks changes recall by 0.0015. Other problems: ROC-AUC is 0.59, the model was trained on 14 positives, recall is 10-12%, and there is no cluster detection or view. Its report marks ROC-AUC 0.59 a "PASS" against a 0.75 target. The demo's "CRITICAL ILLICIT MULE RING" badge is hard-coded text. It was written for a different brief.

**Single biggest improvement.** Put a real ring detector and a trained cross-bank model behind its excellent plumbing, and remove the hard-coded badges.

**The close call between 6th and 7th.** MND and CHAKRA split the six criteria 3-3. CHAKRA wins on fit, novelty and practical value, by 1.5, 1 and 1 points. MND wins on scalability, core idea and viability, by 1, 1 and 3 points. I place MND above CHAKRA for three reasons. The largest single gap between them is viability (5 vs 2). MND's detector, though weak, has been validated on data it did not generate, while CHAKRA's own coefficients show its central mechanism contributes nothing. And CHAKRA lost credibility (self-awarded "PASS", scripted ring badges) in a way MND did not. Under a weighting that counts only fit and core idea, CHAKRA would edge ahead, so this placing is the least robust in the table.

---

## 5. The judges' opinions

### Judge 1: Problem-Statement Fit
**What it valued.** It read the brief literally, as six checkable items: (a) flow across institutions, (b) legitimate merchants handled explicitly, (c) a synthetic graph with legit hubs and planted patterns, (d) risk scores with reason codes, (e) a cluster view, and (f) measured P/R/FP. Detection quality counted only where it decided whether "score risks" was actually met.
**Ranking.** Axentra 9.0, MuleScope 8.5, MuleTrace 8.0, SENTRY 7.5, MuleGuard 7.0, CHAKRA 5.0, MND 3.5.
**Key reasoning.** Four entries meet every item. Axentra edges out MuleScope on committed evidence. SENTRY loses points because a scorer that catches 19% only half-meets "score risks". MuleGuard's institutions are cosmetic. CHAKRA has no cluster view. MND plants no hubs and pools the banks.
**Disagreements.** This judge is generous to SENTRY (7.5) compared with the Viability judge (3). It sees the features as built, while Viability sees them as not working.

### Judge 2: Novelty
**What it valued.** Mechanisms beyond standard practice that are implemented *and* shown to do something. Renamed standard techniques earned little.
**Ranking.** Axentra 8, MuleScope 7, MuleGuard 6, SENTRY 5, MuleTrace 4, CHAKRA 3, MND 2.
**Key reasoning.** Axentra's link edges, with an on/off ablation, and its adaptive-attacker table were the strongest novelty, even after discounting the inert passport and the flat disclosure curve. MuleScope's golden-hour replay is unique. MuleGuard's LIFO dwell is small but ablated. SENTRY's Hungarian matching is a real evaluation idea around a standard detector. MuleTrace's "Signature Novelties" were mostly promotional. CHAKRA's novelty is competent standard key management. MND's is good hygiene.
**Disagreements.** Close to the Practical Value judge's order. It sharply disagrees with the Core Idea judge on MuleTrace (4 vs 8). Novelty asks whether the idea is new; Core Idea asks whether it is proven. MuleTrace's idea is proven but not new.

### Judge 3: Scalability
**What it valued.** Data actually processed, the cost of the hot path, the cost of adding a bank, streaming, and measured throughput. A configured limit was not accepted as a demonstration.
**Ranking.** Axentra 8, MND 7, CHAKRA 6, MuleScope 5, SENTRY 4, MuleGuard 3, MuleTrace 2.
**Key reasoning.** Axentra's 2.4M-transaction run, reproduced end to end, is the strongest evidence. MND processed more rows (about 5.08M), but nothing records its runtime. CHAKRA is the only streaming design with real benchmarks, but only up to 50k edges and around one central NetworkX relay. SENTRY's "20 banks, 500k tx" is a config limit. MuleTrace's 1k-account world is the field's smallest.
**Disagreements.** This is the most contrarian column. It lifts MND and CHAKRA (to 2nd and 3rd) and sinks MuleTrace and MuleGuard. It is the main reason MND finishes above CHAKRA, and why MuleTrace and SENTRY are so close.

### Judge 4: Core Idea
**What it valued.** One clear central insight, right for FIN06, coherent end to end, and shown by the repo's own data to be what produces the results. A modest, proven idea beats an ambitious, unproven one.
**Ranking.** MuleTrace 8, MuleScope 7, Axentra 6, MuleGuard 5, SENTRY 4, MND 3, CHAKRA 2.
**Key reasoning.** MuleTrace's "two visibilities plus a family gate" is vindicated on held-out cohorts with budget-matched arms. MuleScope honestly shows that sharing buys whole rings rather than account flags. Axentra's link half is proven, but its join and passport halves are not, and its headline comes from LightGBM. This judge also dug up two findings no advocate raised: MuleGuard's own ablations (cross-bank spread *hurts* precision; the merchant reductions are inert) and MuleTrace's blind-set reversal. CHAKRA's V_p = 0.0 is fatal.
**Disagreements.** This is the only judge that does not put Axentra first, and the only one that puts MuleTrace first. It is the strongest dissent in the tournament, and it targets Axentra's actual weak point, the token join. I take it seriously in section 8. Even so, a single criterion cannot outweigh Axentra's lead on the other five.

### Judge 5: Viability
**What it valued.** Does it actually work, how far can the numbers be trusted, and is the engineering sound? "A detector that does not detect is not viable, however good its plumbing."
**Ranking.** Axentra 8, MuleGuard 7, MuleScope 6, MND 5, MuleTrace 4, SENTRY 3, CHAKRA 2.
**Key reasoning.** Axentra has strong detection at scale, robustness under evasion, and byte-for-byte regeneration, offset by one world, a post-hoc hold rule and no CI. MuleGuard has the most trustworthy measurement. MuleScope's numbers reproduced exactly and generalised. MND has been tested on independent data but detects weakly. MuleTrace's cohorts are too small. SENTRY's shipped detector misses 81% of mules. CHAKRA's AUC is 0.59.
**Disagreements.** This judge did the most hands-on checking. It re-ran MuleScope on unseen seeds and ran CHAKRA's compliance tests. It is the harshest judge on SENTRY and CHAKRA, and it put MND above MuleTrace, unlike every other judge except Scalability.

### Judge 6: Practical Value
**What it valued.** Usefulness to a real fraud team and to a demo audience: evidence-linked reasons, triage, case and cluster views, honest-merchant handling, governance, time to value, and respect for bank constraints. A working detector counts for more than presentation.
**Ranking.** Axentra 8, MuleScope 7, SENTRY 6, MuleGuard 5, MuleTrace 4, CHAKRA 3, MND 2.
**Key reasoning.** Axentra has the most complete analyst desk over a working detector, held back by a 25-minute pipeline before anything shows and by in-memory cases. MuleScope is the best for the audience. SENTRY has strong case management over a weak default detector. MuleGuard is a workbench rather than a case tool. MuleTrace's UI "outruns the evidence beneath it". CHAKRA has the best governance but almost nothing to govern. MND has CLI and SQL only.
**Disagreements.** It rates SENTRY's governance highly (6), where Viability gave 3. It places CHAKRA's governance above MND only because the governance layer is reusable.

---

## 6. How the debate went

### Attacks that landed
- **SENTRY's 19% recall, with DMR and RBF at 0/13 and 0/19.** Raised by every rival and verified in its README. It was the decisive blow under viability and practical value.
- **CHAKRA's pass-through weight of 0.0, ROC-AUC 0.59 and 14 training positives.** Taken from CHAKRA's own model card and conceded in full. SENTRY found the hard-coded "CRITICAL ILLICIT MULE RING" badge (`ui/data_service.py:159-172`), and no judge forgave it.
- **Axentra's join adds no rings, and its passport changes nothing.** Both conceded. These were the most damaging points against the winner, and they cost it the core-idea criterion.
- **Axentra's padded reason codes** (424 of 2,980 with three codes that actually fired). MuleScope's catch. Accurate, but the padding is marked in the file.
- **Axentra's post-hoc hold rule and one world** (mainly from MuleGuard). Conceded. It is the main limit on how far Axentra's numbers can be trusted.
- **Unkeyed tokens.** FNV-1a for MuleScope and SHA-256 for MuleTrace. Both conceded. Neither has a real privacy layer.
- **MuleGuard has no single-bank comparison.** Conceded, and made worse by its own R5 ablation.
- **SENTRY's config limits are not scale** (MND). Decisive on scalability.

### Attacks that failed
- **"Axentra's joined view is worse than Bank A alone (95.6% vs 97.4%)."** Five rivals made this attack: SENTRY, MuleGuard, MuleScope, CHAKRA and MND. It is a denominator error. "Bank A alone" is 187/192 over the rings that have a member in Bank A. "Joined" is 241/252 over all active rings. The two rates cover different sets of rings. I confirmed this in `results/p6_eval_summary.md`. All six judges rejected the attack. CHAKRA repeated it in its rebuttal after the correction was already on the table. The true and weaker statement, that the join adds no rings, does stand.
- **"MND's `docs/img` holds only `.gitkeep`"** (MuleGuard and MuleScope). False: both PNGs are committed. Both attackers retracted it.
- **"MND uses real data."** IBM HI-Small is synthetic, with planted typologies.
- **"MuleTrace's local arm is starved"** (MuleScope). Budget-matched local arms exist (P 0.763).
- **"MuleScope's headline is one seed"** (SENTRY). Its script loops over five seeds.
- **"SENTRY's pseudonyms are cosmetic."** Its shared-scope engines do read pseudonymous IDs.

### Self-corrections and exaggerations
- **Credit for self-correction.** MuleGuard and MuleScope retracted the `.gitkeep` claim, and MuleGuard opened its rebuttal with its own corrections. CHAKRA corrected its claim that MND is single-bank. Axentra conceded the join, the passport, the one world, the two banks and the stronger CHAKRA key plumbing without being pushed further.
- **Caught exaggerating:**
  - MND claimed to be "the only contestant at bank scale" and said rivals use "231-2,000 accounts". Axentra has 2.4M transactions.
  - Axentra claimed the "largest scale in this field". MND's ~5.08M is larger.
  - CHAKRA claimed it "does each" FIN06 item, then conceded there is no cluster view. It also defended a self-awarded "PASS".
  - SENTRY claimed to be "the only contestant that builds every one".
  - MuleScope used the words "keyed-hash" and claimed "no tuned-on-the-test numbers".
  - MuleTrace called its blind generator "independent" and left out its blind-set cross-bank reversal.
  - Axentra's thesis ("Spread it across banks. Still caught") credits a join that its own data shows adds nothing. The Core Idea judge called this "stretched rather than dishonest".
- **Held up best under spot-checks.** MuleScope's re-run claim (reproduced exactly), MuleTrace's committed JSON, and Axentra's result files all matched their advocates' briefs.

---

## 7. Robustness and caveats

**Weighting sensitivity.** I tested seven weightings and six leave-one-judge-out variants.

| Weighting | Winner | 2nd | Changes to the order |
|---|---|---|---|
| Equal (official) | Axentra 7.83 | MuleScope 6.75 | none |
| Fit ×2, viability ×2 (hackathon) | Axentra 8.00 | MuleScope 6.88 | none |
| Fit, core idea, viability ×2 | Axentra 7.78 | MuleScope 6.89 | none |
| Drop scalability | Axentra 7.80 | MuleScope 7.10 | none |
| Core idea ×3 | Axentra 7.38 | MuleScope 6.81 | MuleTrace passes MuleGuard |
| Scalability ×2, viability ×2 | Axentra 7.88 | MuleScope 6.44 | SENTRY passes MuleTrace |
| Fit and core idea only (extreme) | **MuleTrace 8.00** | MuleScope 7.75 | Axentra 3rd; CHAKRA passes MND |

- **Leaving out any one judge** never changes the winner or second place. Axentra's lead over MuleScope ranges from 0.7 to 1.5 points.
- **Head to head,** Axentra beats MuleScope on five of six criteria, and the two tie on none.
- **The winner flips** only if you throw away four of the six criteria and keep just fit and core idea. I consider that implausible for this brief.
- **Top three are stable.** Axentra, MuleScope and MuleGuard hold 1-2-3 under every reasonable weighting.
- **Fourth and fifth are effectively a tie.** MuleTrace and SENTRY are 0.08 apart and split the criteria 3-3. SENTRY even has the higher median (4.5 vs 4.0). I place MuleTrace fourth for three reasons. Its detector demonstrably works on its own cohorts, while SENTRY's misses 81% at the shipped threshold. Its numbers sit in a committed JSON that a judge verified, while SENTRY's appear only in the README. And it stays ahead under the hackathon weighting. A scalability-heavy weighting reverses the pair.
- **MuleGuard vs MuleTrace.** MuleGuard wins 4 of 6 criteria and is ahead under every weighting except core idea ×3.
- **Sixth and seventh** are discussed under CHAKRA in section 4.

**Host bias check.** Axentra's lead rests on five independent judges putting it first. The one judge who did not (Core Idea) aimed at its real weakness, and I have reproduced that criticism in full. If Axentra's two highest scores (fit 9 and novelty 8) were each cut by two points, its mean would be 7.17, still ahead of MuleScope.

**What was verified by running code, and what was read only.**
- **Re-run:** MuleScope's `scripts/compare.ts` reproduced all 5 README seeds and was extended to 8 unseen seeds and a world 10 times larger. CHAKRA's compliance tests passed 18/18.
- **Read only (committed files inspected, nothing re-run):** Axentra (`results/*`, including the byte-for-byte clean-run record), MuleGuard (`docs/results/*`), MuleTrace (`data/eval_results.json`), and CHAKRA (`detection_metrics.json`, `cpu_benchmark.json`, `baseline_lr.json`).
- **Could not run here (missing dependencies):** Axentra (lightgbm, 150 tests), SENTRY (fastapi, 202 tests), MuleGuard (sklearn and pytest-cov, 177 tests), MuleTrace, MND (which also needs a Kaggle download), and most of CHAKRA's test files.
- **README-only numbers,** treated as unbacked under Arena rule 1: SENTRY's results table and MND's PR-AUC and queue claims (MND's figures are committed as PNGs only).

**Other caveats.**
- Every judge and advocate is an AI agent that read each repository once, at a single point in time. Upstream changes after this snapshot are not reflected.
- The judges read repos adversarially, but they can still miss evidence that a human domain expert would find.
- Every detection number except MND's comes from a world the authors generated themselves. MND's argument that "everyone else is graded on their own homework" is fair in spirit.
- Integer scores on a 1-10 scale make gaps of under 0.25 in the mean meaningless. Treat 4th/5th and 6th/7th as ties broken by reasoning, not arithmetic.

---

## 8. Lessons for Axentra

Axentra won, but the judges were clear about where the win is soft. These are in priority order.

1. **Make the cross-bank join earn rings (highest priority).** This is the one criticism that cost Axentra a criterion, and it is the thesis of the project. Today the join reaches exactly the rings that the two banks' own scores already reach, and the disclosure curve is flat at 0.9563 from 4.7% to 19.5% disclosure. Build at least one evaluation where the per-account model genuinely cannot see the ring from one bank. Examples: mules that look clean locally, with the signal only in the cross-bank hop, or a stricter "whole ring assembled" metric instead of "any member at freeze". Then show the join closing that gap. Until then, tone down "Spread it across banks. Still caught."
2. **Re-test on fresh worlds, with no post-hoc rules.** The hold rule was added after seeing the test months, and it lifted precision from 73.6% to 96.7%. Everything comes from one world and one seed. Freeze the full policy, hold rule included, then generate 5-20 new worlds with new seeds and report means and spreads, as MuleGuard does. Also address the fact that test-month accounts were seen in training, and that `account_age_days` (a generator artefact) is the top feature.
3. **Fix the passport or remove it, and attribute merchant safety.** Passports on and off give identical results. Either build a lookalike scenario where the passport changes an outcome, or drop it from the headline. Also run an ablation that switches off the counter-evidence checks in `core/reasons.py`. That proves the 0/300 merchant result comes from your design, as MuleScope's `withoutMitigations` does for MuleScope.
4. **Stop padding reason codes.** Only 424 of 2,980 freeze-or-above flags have three codes that actually fired. Show only the codes that fired (one or two is fine), and say so in the opening claim. A reason code that did not fire weakens the analyst's trust in the ones that did.
5. **Hit or honestly re-scope the FPR target.** FPR is 2.6% against a 1% target. Either tune for it on a separate validation period (not the test months), or change the target to what a review team can handle and justify the new figure.
6. **Go beyond two banks, and make it easier to see.** `MatchingService.joined` handles N banks in principle, but nothing tests more than two. Add a 4-5-bank world and a test, as SENTRY, MuleScope and CHAKRA have. Two smaller wins for practical value: commit a small precomputed demo dataset so the desk opens without the 25-minute pipeline, and add a CI workflow so the 150 tests run on every push.
