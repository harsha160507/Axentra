# Axentra: FIN06 Cross-Bank Mule Network Detection

HACKDAY 2.0, track FinTech / fraud, problem **FIN06**. 24-hour hackathon: started 19 Dec 2026 10:00 IST, submission closes about **20 Dec 10:00 IST** (check the form). Code freeze **6:30 AM**.

- Full spec: [DETAILS.md](DETAILS.md) (from solution draft v5; **wins** if anything here disagrees). Schedule: [BUILD_PHASES.md](BUILD_PHASES.md).
- `FIN06_..._v2.docx` and `v3axcentra.docx` are **older drafts** (4 banks, rings to 300, no passport, etc.). Do not build from them.
- This file is the working brief: problem, solution, novelty, phase plan with tests and gates, progress, what is next.

## Problem statement

Money mules are bank accounts that receive stolen money and pass it on until it is cashed out; a group working together is a **mule ring**. A ring spans banks, so each bank sees only a fragment, and a restaurant, a salary account or a wholesaler can look exactly like that fragment. Banks may not hand each other customer lists. Ring operators adapt on purpose:

1. **Split** the ring into 2-account networks that never pay each other, or spread it across banks.
2. **Cash out many ways**: QR, ATM/branch, crypto, wallets.
3. **Slow down** to days/weeks/months so "in-and-out within minutes" rules never fire.
4. **Any size**, 3 to 100 accounts.

**Problem:** detect mule rings across a boundary banks may not dissolve, against an opponent that changes shape on purpose, without freezing honest customers.

**Users:** a bank fraud analyst with ~400 alerts each morning who must pick the 3 worth an hour and defend each hold; and the customer held by mistake (the reversal path exists for her).

## Solution (what we build)

Two simulated banks run a joint system, neither exposing its customer list:

1. **Shape-free account scoring**: pass-through, retained balance, forwarded share, exit diversity, dormancy burst, history change, peer percentiles at 1h/1d/7d/30d. No fixed count, size or time limit. LightGBM → `p_mule` → bands clear / monitor / freeze / escalate.
2. **Link edges** connect accounts that never pay each other through traces one operator leaves: common source (victim), common exit, shared fingerprint, opening cohort, synchronised timing. They rejoin split rings.
3. **Rings grow from seeds** along money edges and strong links, stop where evidence stops, then Leiden splits regions into rings. Ring score is normalised (does not grow with size).
4. **Cross-bank join on HMAC tokens**, sharing only accounts above a threshold; the **disclosure budget curve** measures rings caught vs customers shared.
5. **Merchant passport**: a steady shop's own bank vouches for it, link weights through it ×0.4, withdrawn on behaviour change.
6. **Reasons, not just a score**: 3 to 6 reason codes per flag, each citing transaction IDs, plus the counter-evidence checked.
7. **Way back**: maker-checker hold, customer challenge, reversal recorded and sent to the other bank.
8. **Adaptive attacker**: re-runs every planted ring under each evasion and reports what each costs.

All on synthetic data: 2 banks, 40,000 accounts, ~2.4M transactions over 6 months, 264 planted rings.

## Novelty

| Novel part | Why it matters |
|---|---|
| Link edges that rejoin split networks | A ring cut into pairs is rejoined via shared victims, exits, devices, onboarding, timing; each link says why |
| Size-free and speed-free ring detection | No rule assumes ring size or speed; seeds grow, ring score does not grow with size |
| Disclosure budget curve | Privacy as a number: "we catch X% of rings while sharing Y% of customers" |
| Merchant passport as weighted counter-evidence | Fixes join false positives without becoming a blanket pass |
| What a missed ring costs | Money not recovered, victims still paying, not just precision/recall |
| Evaluation against an adaptive attacker | Answers "you planted the rings yourself": the rings fight back with 4 evasions |

**Pitch:** a mule operator who splits the ring, slows it down, cashes out several ways and picks any size from 3 to 100 is still caught, across two banks joined without either exposing its customer list, and we measure what each evasion costs us.

**The spine (never cut):** link edges (P3), disclosure budget curve (P4), attacker table (P6), plus the baseline comparison.

## Development model: phase-gated V-model

Each phase is one SDLC cycle. Acceptance tests were written **before** the code (P0), from DETAILS.md, so every phase starts red and is done only when its gate is green.

1. **Requirements**: the phase's DETAILS.md sections + its "done when" (table below).
2. **Design / contract**: module signatures and constants already exist as stubs (`raise NotImplementedError("phase N: ...")`). Change a signature only together with its test, and record it under Decisions.
3. **Build**: replace the stubs. Fast loop: `pytest -m "pN and not full"` (small world, seconds to a minute).
4. **Produce the result**: run the phase's pipeline step on full data; it writes the phase artifact (table below).
5. **Gate**: `python tasks.py gate pN` runs tests for **this phase and every earlier one** (regression), checks the artifacts exist, writes `results/reports/pN.md` and prints it. PASS or FAIL, nothing in between.
6. **Record**: update Progress below (status, test counts, the headline number from the artifact), commit.

### Agent loop per phase (decided 19 Dec, after P1)
1. **Builder** agent implements the phase (small `PN:` commits, no push, no gate commit).
2. **Tester** agent runs the tests and checks the spec independently; it edits nothing and returns a fault list (file:line, expected vs actual, severity).
3. Faults → **builder 2** fixes them and adds a regression test per fault → tester again. Repeat until "NO FAULTS".
4. **Reviewer** agent runs `python tasks.py gate pN` and checks the phase's "done when"; "approved" or a gap list.
5. Main session: update Progress + "What PN delivered", commit `PN: gate PASS` with the report, push, and give the user a tabular report (what changed, what is visible in the demo).

Time rules (user, after P1 ran ~30 min late): retest rounds are **targeted at the fix** plus the phase's tests, never a full re-sweep; one full tester round per phase at most; brief every agent to finish fast; run the targeted tester and the reviewer in parallel when both are read-only. P1's full second sweep took ~60 min, a targeted round ~3 min.

Tests: `tests/test_pN_*.py`, marker `pN`; tests that need the full dataset also carry `full` and **fail** (never skip) when data is missing. Small-world fixtures in `tests/conftest.py` build the pipeline once per session from `gen/config.yaml` `scales.small` (2,500 accounts, 25 rings).

## Progress

| Phase | Serves | Status | Tests (file) | Result shown at the gate |
|---|---|---|---|---|
| P0 Setup | all | **Done** (19 Dec 20:04, gate PASS, 23/23) | `test_p0_setup.py` | `results/p0_env.md`: Python 3.13.2, leidenalg 0.12.0 (no Louvain fallback), lightgbm 4.7.0, igraph 1.0.0; UI scaffold present |
| P1 Generator + attacker | all | **Done** (19 Dec 22:32; rented-mules rework 20 Dec 01:02, gate p2 PASS, p1 50) | `test_p1_generator.py` | `results/p1_data_summary.md`: counts vs B1.1, rings per bucket/evasion, txns/account/month, **baseline AUC < 0.95** |
| P2 Features, score, reasons | all | **Done** (19 Dec 23:54; regated 20 Dec 01:02 after the rented-mules fix, PASS 91/91 incl. p0+p1; p2 18) | `test_p2_score.py` | `results/p2_score_summary.md`: band counts, train AUC, top flag with its 3–6 reason codes and txn IDs |
| P3 Edges, growth, Leiden | **link edges** | **Done** (20 Dec 02:07 gate PASS 116/116 incl. p0–p2; p3 25; approved 03:40 after a usage-limit pause) | `test_p3_rings.py` | `results/spine_demo.md`: one split_shared ring, links off (pairs) vs on (one ring), each link's type + evidence |
| P4 Join, disclosure, passport | **disclosure curve** | **Done, no full gate** (20 Dec 06:45; reviewer approved, 3 fixes applied; 19 p4 fast tests pass; full gate skipped, see Re-plan; P7 reruns everything) | `test_p4_xbank.py` | `results/disclosure_curve.png/.csv` + headline sentence; alone vs joined score counts |
| P5 API + UI | demo | **Done, no full gate** (20 Dec 07:15; tester 5 faults → fixed → targeted retest + review APPROVED; 26 p5 fast tests; web desk `ui_web/` at `/app` added 08:20, Streamlit kept as fallback, React stays cut) | `test_p5_api.py`, `test_p5_api_extra.py` | `results/p5_api_smoke.md`: every endpoint's status + sample; maker-checker 409; UI demo path |
| P6 Evaluation | **attacker table** | **Done, no full gate** (20 Dec 07:42; tester 5 faults + reviewer 6 gaps → fixed, eval rerun → targeted retest + review APPROVED; 15 p6 tests) | `test_p6_eval.py` | `metrics.csv`, `attacker_table.csv`, `crossbank_table.csv` with intervals; baseline gap |
| P7 Freeze | all | **Done, no full gate** (20 Dec 09:25; `tasks.py all` from a fresh clone exit 0 in 25 min 48 s, all results byte-identical to the committed ones except two runtime lines; fast suite p0-p7 163 passed; p7 tests 2/2; demo ×2 with timer pending, presenter) | `test_p7_p8_release.py` (p7) | `results/p7_clean_run.md`: `tasks.py all` from clean, timings; no stubs left |
| P8 Submission | submit | README done (20 Dec 09:30: header with badges + hero screenshot, 7 screenshots, architecture diagram, results, limitations, future scope; p8 test passes); PPT by the user; no demo video | `test_p7_p8_release.py` (p8) | README with real numbers; 7-slide PPT; backup video |
| P9 Submit | submit | Not started | (checklist) | form submitted with problem ID FIN06 |

### What P0 delivered (19 Dec)
- Read DETAILS.md (v5 spec), BUILD_PHASES.md and the v2/v3 drafts; repo laid out at this folder's root per DETAILS A7 (`gen/ core/ xbank/ eval/ api/ ui/ ui_fallback/ data/ results/ tests/ tools/`).
- `gen/config.yaml`: B1.1 numbers (`full`) + a `small` test scale, seed `20261219`, split and held-out rules, min ring size 4 for split/two-bank.
- Real already: `gen.generator.load_config`, `eval/split.py` (month arithmetic, train 1–4 / test 5–6), `core.score.band_of` + cut-offs, `core.links.combined_strength` / `is_strong` + weights. Everything else is a typed stub naming its phase.
- Tests for **every** phase written up front (74 test functions, ~95 cases with parameters, P0–P8). `tasks.py` (Windows-friendly runner, `Makefile` wraps it), `tools/phase_report.py` (gates + reports), `requirements.txt`, `pyproject.toml` (markers), `.gitignore`, `.env.example`.
- `.venv` (Python 3.13.2) with every package in `requirements.txt`; leidenalg imports, so Leiden is used (no Louvain fallback).
- `ui/`: Vite React template (Node 26.8.2, npm 11.19.1) + `react-force-graph-2d`, `recharts`; `npm run build` works.
- Gate p0 PASS (23 passed); P1+ tests red as expected (`NotImplementedError`).
- Git: https://github.com/harsha160507/axentra, branch `main`, 8 commits. The two old `.docx` drafts are gitignored (`/*.docx`, local reference only).

### What P1 delivered (19 Dec)
- `gen/generator.py`: 40,000 accounts (A 24,000 / B 16,000), 2,406,016 txns (10.03/account/month), 264 rings (130/130/4), 2,295 mules (1,062 rented / 1,233 fresh, see rented-mules fix below), 4,325 victims; lookalikes first (all 8 meet B1.3); evasions with size ≥ 4 and held-out (month 5+) rules; deterministic (identical parquet hashes across runs); ~65 s for `tasks.py data`.
- `gen/attacker.py`: `eligible`, `apply_scenario` (15 scenarios; victims and amounts kept; planted world never mutated; no txn before open_date; moved members get a branch/agent at their new bank, cohorts kept together).
- `eval/baseline.py`: `baseline_features`, `baseline_auc` → **0.841** on months 1–4 (0.840 before the rented-mules fix) (< 0.95), no leakage (tester-checked). `baseline_scores` stays a P6 stub.
- `results/p1_data_summary.md` (counts vs B1.1, rings per bucket × evasion, volume by month/archetype, lookalike table, baseline AUC). `tasks.py data --small` → `data/sample/` (gitignored).
- Agent loop: builder → tester (5 faults) → builder 2 → tester (1 fault: attacker branch/bank mismatch) → fix → targeted tester (no faults) → reviewer (approved). Tests 17 → 34 in p1 (regressions for pre-open txns, amounts ≥ 1, split_clean pairs sharing nothing, branch matches bank).
- Known gaps (notes only): mules 2,295 vs "about 2,380" (ring sizes drawn within B1.1 ranges); fresh mule accounts and no-income honest accounts may spend slightly more than they receive in months 1–4.

### What P2 delivered (19 Dec)
- `core/features.py`: vectorised features at 1h/1d/7d/30d (+90d pass-through), peer percentiles within (date, bank, type, income_band, age bucket); 78 scoring dates (weekly months 1–4, daily months 5–6), 3,098,843 rows, 34 model features; no lookahead (`ts <` scoring date, tested). `sync_score`, `xbank_ring_neighbours`, `passport_weight` neutral until P3/P4.
- `core/score.py`: LightGBM (deterministic) on 643,074 rows dated ≤ 2026-04-30; held-out rings and pre-first-inflow mule rows get no label. **Train AUC 0.980 (in-sample), test-month AUC 0.977** (rented vs honest 0.967, fresh vs honest 0.986; P1 baseline 0.841). Bands (strongest day, test months): clear 35,846 / monitor 1,439 / freeze 687 / escalate 2,028; 2,980 accounts at freeze+ over all dates. (Before the rented-mules fix: 0.997 / 0.986, 2,835 at freeze+.)
- `core/reasons.py`: B4.1 codes + `YOUNG_IN_COHORT`, `YOUNG_SHARED_ID` (user-approved extension); every freeze+ account has 3–6 codes citing 31,581 own txn IDs + all 4 counter-evidence checks. Codes fired at threshold per flag: 0 → 611, 1 → 1,221, 2 → 724, ≥ 3 → 424; the rest are fillers marked "(below threshold)" (accepted; demo may show them as "model flag, weak rule support").
- Outputs: `data/features.parquet`, `scores.parquet` (`score_alone`), `account_scores.parquet`, `reasons.parquet`, `counter_evidence.parquet`, `results/p2_score_summary.md` (top flag AC036611, p_mule 1.000, 5 codes). `tasks.py features` ≈ 5.5–6 min on full data, so the gate (p0 runs `tasks.py all`) takes ≈ 10 min.
- Agent loop: builder → tester (6 faults: no identity code, repeat-counterparty fired for 77%, held-out label filter by luck, LightGBM non-deterministic, FAST_FORWARD 30d only, shared IDs not named) → builder 2 (6 regression tests) → targeted tester (no faults) ∥ reviewer (approved).
- Known for P6: median 1,118 accounts/day at freeze+ in test months, but only 25 newly flagged/day (K = 40): count new alerts per day. 718 honest accounts at freeze+ in months 5–6 (466 regular, 129 slow_saver, 66 device_sharing, 49 household).

### Rented-mules fix (20 Dec 00:10–01:05, done)
- Why: mules were young (median 183 d vs ~1,000 d honest; age alone AUC 0.73; identity-only LightGBM 0.879), breaking B1.3 and DETAILS line 13. Decision bullet "rented vs fresh mules" under Decisions has the rules.
- Generator: `rented_share: 0.5`; rented members open 1–5 y before month 1, keep honest branch/income/KYC, income-source mix, payroll jobs and everyday spend, no cohort, no rare email, operator phone p 0.2 (fresh 0.6), never in a salary drive. Fresh as before. Every split_shared pair keeps a fresh member carrying the shared traces. Ground truth `accounts.mule_kind` (forbidden as a feature, test greps core/ and eval/). Attacker keeps the flag and never makes a rented member young.
- Numbers: 1,062 rented / 1,233 fresh (every split pair needs a fresh member, so fresh > 50%); median age on 1 Jan honest 882 d, rented 1,092 d, fresh 43 d; **age-only AUC 0.596** (≤ 0.65 test); pre_period_in AUC rented vs honest 0.521; baseline 0.841; test-month AUC 0.977 (rented vs honest 0.967); freeze+ recall in test months rented 0.829 / fresh 0.906.
- Not as expected: test AUC stayed high (expected 0.92–0.96) because fresh mules are still young by design; `account_age_days` is still the top split feature. Accounts at freeze+ on any date before their ring's first inflow rose 215 → 345 (308 fresh, 37 rented; 10 on the strongest-day basis): age and cohort now point only at fresh members. YOUNG_IN_COHORT fires for 406, YOUNG_SHARED_ID for 662 of 2,980 flags.
- Note for P3: rented payroll staff now have `payroll_regular = 1`, a growth stop condition, so ring growth through rented members may be slightly weaker. The small-world rented-income test passes with a 0.015 AUC margin: an RNG change in the generator can trip it.
- Agent loop: builder (7 commits) → tester (1 minor fault: rented members kept the mule income mix, pre_period_in AUC 0.57) → builder 2 (5 commits) → targeted tester (no faults) ∥ reviewer (approved; gate p2 PASS 91/91).

### What P3 delivered (20 Dec)
- `core/links.py`: money edges per (src, dst) with median forwarding delay (1,278,244); link edges via inverted indexes among 4,154 candidates (test-month p >= 0.30) + 1-hop money neighbours: 280,238 links (common_exit 163,519, common_source 102,736, opening_cohort 12,904, shared_fingerprint 1,075, sync_timing 4); none parallel to a money edge; 5,804 strong pairs, 97.9% inside one planted ring. Each link carries its evidence (exit ref + txn ids; labelled agent/branch/open dates; device id + IP prefix). `sync_pairs` in 512-row blocks (bounded memory, bit-identical).
- `core/rings.py`: B7.1 growth (seeds >= monitor; money share >= 5% or strong link; p >= 0.30 or strong; stop at clear AND steady/passport/payroll), Leiden (ModularityVertexPartition, fixed seed) on growable edges, size-free ring score 0.5/0.3/0.2, `ring_stats`. Rings found 696 (links off) → 628 (links on); planted recovered (Jaccard >= 0.5) 167 → 184 of 264 (active in months 5–6: 162 → 177 of 252); split_shared 8 → 22 of 59. Deterministic.
- Spine demo `results/spine_demo.md`: R172 (split_shared, 13 accounts: 6 pairs + 1 single) = 6 separate rings with links off → one ring FR0077 of exactly 13 (0 outsiders), score 0.813 (freeze); 96 cross-pair links with type + evidence, 17 strong (0.613 = exit + cohort + fingerprint). `tasks.py rings` ≈ 106 s.
- `tasks.py` prints UTF-8 (the gate used to exit 1 on Windows after writing a PASS report, cp1252 vs '→').
- Agent loop: builder (8 commits, 28 min) → tester (no blockers; 1 major: stop rule untested; 4 minor: coverage, demo wording, cohort evidence, sync memory) → builder 2 (6 commits) → targeted tester (5 fixes mutation-checked; 1 low coverage gap, fixed in main) ∥ reviewer (approved; gate PASS). A usage limit stopped both checkers 02:07–03:30.
- Known weak spots (for P6 / the pitch): split_shared rejoins only when a cross-pair pair reaches 0.55 (victims + devices = 0.545, just under; victims pay different pairs 3–15 days apart vs the 7-day common_source window); small rings can be absorbed into larger communities with honest candidates; `sync_score` in `sync_scores.parquet` is the max over all candidates incl. money-edge partners (B3 says pairs with no money edge; the sync *links* do exclude them): fix before anything reads it.
- **Open design questions (asked 20 Dec ~02:00, awaiting the user; recommendation in brackets):** sync_timing 0.8 barely fires [keep]; split_shared weights / 0.55 [keep, show in the attacker table]; common_exit extended to wallet ids and external bank-transfer payees [keep]; Leiden graph without weak links [accept]; ring score correlates 0.22 with size via forwarded share [keep formula, say so in the demo].

### What P4 delivered (20 Dec)
- `xbank/tokens.py`: `tokenize` (HMAC-SHA256 hex[:32]), `tokenize_many`, `join_key()` (env, hex or utf-8, >= 32 bytes, strict), `env_file_key()` (local `.env`, gitignored). `join.main` uses env → `.env` → one-off random key with a notice (so `tasks.py all` runs from a clean checkout).
- `xbank/join.py`: `shared_payload` = exactly SHARED_FIELDS; (a) own accounts >= threshold with band, reason-code names, **tokenised** evidence refs (`ref:` + key, so merchant refs never show an account id), passport claim; (b) counterparty tokens on its cross-bank payments with no fields. `MatchingService` (no key) returns tokens both banks sent, columns `<field>_<bank>`; rejects any other field. `JoinContext` + `score_with_context(ctx, t, passports, min_strength)`; `joined_scores` wraps it. Output `data/joined_scores.parquet` (`account_id, bank, token, score_alone, score_joined, band_alone, band_joined, xbank_ring_neighbours, disclosed`), `data/passports.parquet`.
- `xbank/disclosure.py`: `sweep` / `sweep_with_context`, `active_rings`, `alone_rate`, `operating_point` (least disclosure at the best detection; ties fewer FPs), `headline`, `plot` (joined, loose variant with FP labels, alone line, operating point).
- `xbank/passport.py`: `eligible_merchants` (3 complete months before as_of with >= 5 payments/month and CV <= 0.5, repeat share >= p50 of merchants, KYC, flagged inflow < 5%), `issue`, `apply` (x0.4 on links whose evidence names the merchant, never drops), `withdrawals` (flagged inflow >= 5% since issue → first flagged payment date; repeat share < p25 of all merchant payees in the window → as_of).
- **Result (full data):** headline "we catch 95.6% of rings while sharing 4.7% of customers (share threshold 0.9, 0 honest accounts added to freeze+ by the join) - the same as each bank alone". The strict curve is **flat at 95.6%** (= each bank alone, 241/252 active rings) from 4.7% to 19.5% disclosed, 0–5 honest accounts added. Loose variant: 98.0% at 10.4% disclosed but **+1,230 honest accounts frozen** (+290 at 7.6%, +2,426 at 19.5%). Passports: 555 of 1,200 issued at 1 May, 41 withdrawn by 30 Jun (28 flagged inflow, 13 repeat share); passports on vs off identical on the curve (no band changes; the summary says so). `tasks.py join` ≈ 60 s.
- Build (main session as builder, then tester agent ∥ gate): first version (every cross-bank trace counted, money edge 0.5 alone) added 1,554 honest accounts for 102 mules at 0.3; "any flagged payment" left 7 passports, all withdrawn. Fixed by the two rules below; 7 regression tests. Tester (no blockers, 6 minor) → fixed: only ref-carrying link types (source/exit/fingerprint) count across banks; the service rejects non-hex tokens, unknown bands and raw refs; one retail (merchant_qr) population for p50/p25; withdrawal date = when the cumulative flagged share (incl. 90 days before issue) reaches 5%; summary states the passport has no band effect; tests for eligibility, passports end to end, cohort/sync not crossing (18 p4 fast tests).

### What P5 delivered (20 Dec, parallel builder agent)
- `api/main.py` (FastAPI, B10): `/queue?bank=`, `/account/{token}`, `/ring/{id}?view=&links=&bank=`, `/case` + approve/challenge/reverse/uphold, `/case/{id}`, `/notices`, `/notices/filed`, `/dashboard`, `/lookalike`, `/results/{metrics|attacker|crossbank|disclosure}`, `/attacker/animation`, `/health`. 404 unknown token/ring/case/missing results file, 400 bad bank/view/links, 409 bad transition or same-user approve.
- `api/store.py`: token-keyed (joined_scores tokens); raw `AC…` ids refused and scrubbed from evidence/reason text and case free text (any case, glued to text, never inside a hex token). Big parquets read per request with row filters. Queue = joined freeze/escalate, ranked by the ring's money still reachable. `/ring` links=off shows the same accounts with money edges and their links-off ring ids (FR0077 → 6 rings + 1). `Store.mock()` = one split 2+2 two-bank ring (`api/mock_data.py`).
- `api/cases.py` (B9): state machine with timestamps; maker-checker on stripped, case-folded users, blank refused; reversal notice `{token, case_id, from_bank, to_bank}` filed per flagging bank; reverse returns `ring_rescored` (ring mean joined p without the account, model not re-run). Cases live in memory (lost on restart).
- `ui_fallback/app.py` (Streamlit 1.68, `streamlit run ui_fallback/app.py`): queue + bank switcher, evidence panel with counter-evidence and the left-out honest merchant lookalike (passport + 5 checks), ring view FR0077 links off/on + alone/joined (caption: FR0077 is all bank B; FR0006 is the two-bank case), attacker sliders (speed, size) + detection chart with Wilson bars, cost panel (passports off/on, loose curve +1,230), cases with reversal + rescore, results + disclosure curve + novelty sentence. All 6 B11 demo beats click through (checked headless with AppTest).
- `ui_web/` (20 Dec 08:00–08:40, main session; the demo UI): static `index.html` + `styles.css` + `app.js`, no build step, served by FastAPI at `/app/` (`/` redirects there; `api/main.py` `WEB_DIR` mount). Look modelled on the user's reference case console: white surfaces, navy ink #13233A, blue #1D5FE0 for actions, red for money moving, green for money still reachable, IBM Plex Sans (Google Fonts; offline = system font), amounts in lakh/crore. Pages: **Mule alerts** (hero from the top alert's ring FR0006: 38 accounts, two banks, Rs 1.02 crore still reachable; bank A/B queue, reason codes with txn chips, counter-evidence, honest shop left out, "Request a hold" → Cases), **Ring view** (FR0077: six links-off pairs animate into one ring; FR0006, >16 nodes = dot mode: "Bank A sees 30 / Bank B sees 8" → one ring; at rest only cross-bank link edges are bold, money and in-bank links faded; one floating hover label kept inside the canvas; click a line for its evidence; "What joins" panel per link type), **Attacker test** (grouped bars + Wilson whiskers, speed/size selectors), **Privacy and results** (disclosure curve strict vs loose +1,230, alone vs joined, targets table with missed in red), **Cases** (step track, same-user approve refused, reverse → notice + ring rescored). `test_web_desk_is_served_and_root_redirects` in `test_p5_api_extra.py`. User feedback (08:40): the big ring was a hairball and hover labels unreadable → fixed (commit 045564e); the other pages are dense but OK.
- `tools/p5_smoke.py` → `results/p5_api_smoke.md` (every endpoint 200 on the real store with P6 results; same-user approve 409).
- Agent loop: builder (10 commits) → tester (2 major: 500 on bank=C, raw ids in case free text; 3 minor) ∥ reviewer (gaps: no restaurant beat, no rescore, no cost panel, no sliders, no novelty line) → builder 2 (7 commits, regression tests) → targeted retest + review APPROVED (2 low → fixed in main).

### What P6 delivered (20 Dec, main session)
- `python tasks.py eval` (`eval/run.py`, ~10-15 min): cross-bank table, metric table, attacker table + slider frames, `results/p6_eval_summary.md` (+ `p6_attacker_summary.md`, `attacker_table_extra.csv`).
- `eval/metrics.py`: Wilson (exact z, = statsmodels), rate-or-count (< 30 = count), `alerts_at_budget`, `new_alerts_at_budget` (K new alerts/day, never repeats), `metric_table` on daily test-month scores. `eval/baseline.py` `baseline_scores`: logistic regression on one-month windows of months 1-4; a test date gets its whole month's score (favours the baseline).
- **Metric table (test months):** ring detection 95.6% [92.4-97.5] (241/252), account recall 89.9%, baseline gap **+17.9 points** at K = 40 new alerts/day (ours 240 rings, baseline 195; alert precision 0.748 vs 0.380). **Missed, stated plainly:** precision 73.6% (target 0.85), FPR 5.4% (1%), genuine touched 190/10k (20): any one of 61 daily dates at freeze+ counts; 718 honest accounts (regular 466, slow_saver 129, device_sharing 66, household 49). Time to catch 20.1 h (59 rings started May-Jun, caught after first inflow; 43 more flagged before it, counted apart). Money not recovered Rs 30.0 lakh per 1,000 accounts (ring flow only), 46 victims still paying, analyst hours saved 317.6 (2,715 alerts → 1,127 cases).
- `eval/crossbank_table.py`: bank A alone 97.4% (187/192), B alone 93.5% (144/154) (denominator = rings with a member in that bank), joined passports off = on 95.6%, 0 honest added, 4.7% disclosed (passports change no band).
- `eval/attacker_table.py`: every scenario world rescored with the saved P2 model (`data/model_lgbm.txt`, identical to stored scores) on 16 eval dates (every 4 days); plain = rings rebuilt with no evasion (reference row, not the headline). plain 98.8%, split_shared 98.6%, split_clean 97.6%, two_banks 98.6%, multi_exit 98.8%, slow days/weeks/months 97.2 / 92.5 / **86.5%** (costliest evasion), all_evasions 93.9%, size 3-5 98.4%, 6-20 99.2%, 50-100 3 of 3 (count; one large ring ended before May), held-out trading 30/30, merchant hubs 0/300 at freeze+ (off and on). No-identity ablation (age, shared fingerprint, cohort at median) 98.4%: detection does not rest on identity traces. Ring set per row = planted dates (documented).
- Agent loop: build → tester (stale results, money counted everyday flows +43%, idle rings in analyst cases, ring dates, n=3) ∥ reviewer (missed targets not stated, 0 h time-to-catch from a clamp, plain vs headline, hub units, passports, rupee units) → fixes + 4 regression tests → eval rerun → targeted retest + review APPROVED.

### Re-plan (decided 20 Dec 06:35, after the code freeze slipped)
Why: the P4 gate (`tasks.py gate p4`, started 04:14) stalled in the features/reasons step of `tasks.py all` from 04:18 to 06:33 (about 9 min of CPU, then idle; laptop sleep or a hang) and never wrote a report; it was stopped. `data/` was partly rewritten by it (same seed, so consistent). Code freeze 06:30 has passed with P5 and P6 not started.

| When | Main session | Parallel builder agent | Notes |
|---|---|---|---|
| now | P4 commit: reviewer's 3 fixes (headline says "same as each bank alone"; plot labels not clipped, strict-curve FP labels; numbers here) | | Evidence = 18 p4 fast tests + reviewer approval; **no full gate for P4** (15 min; P7 reruns everything) |
| ~06:45–07:45 | **P6** (never cut): attacker table + cross-bank table (+ metrics/baseline gap if time) | **P5**: FastAPI endpoints (B10) on `Store.mock()` and real files, maker-checker 409, `tests/test_p5_api.py`; minimal **Streamlit** page in `ui_fallback/` (queue, ring view links off/on, disclosure curve). `pip install streamlit` first | P5 and P6 touch separate files (`api/`, `ui_fallback/` vs `eval/`). Only one process may regenerate `data/`: the P5 agent must not run `tasks.py data/all/gate` or p0/full tests |
| ~07:45–08:30 | merge, targeted tests, one gate if time allows | | Agent loop shortened: one tester round per phase at most, targeted |
| **08:30 hard stop** | P8: README with real numbers, 7-slide PPT, backup video | | Whatever state the build is in; cut list applies (React UI stays cut) |
| 09:30 | P9: submit (problem ID FIN06) | | Do not use the last 30 min |

### Target push (20 Dec 09:30-10:30, time-boxed; user decision)
Submission deadline moved: the user has until **11:00**. PPT done by the user, no demo needed. The remaining time goes to the three missed targets.

- **Goal:** meet precision at freeze >= 0.85, false positive rate <= 1% (counts the **monitor** band, >= 0.30), genuine touched <= 20 / 10k, while ring detection and account recall stay >= 0.70 and the baseline gap stays > 0. Current: 73.6% / 5.4% / 190 (ring detection 95.6%, recall 89.9%, gap +17.9).
- **Hard stop 10:30 IST.** If the targets are not all met by then: stop everything, `git reset --hard f80805c` (last pushed state before this task, the commit that recorded this section; README and results already say the targets are missed), drop any uncommitted work, and the user submits as is. Do not push partial results.
- **Rollback point:** `f80805c` (`P8: record the time-boxed target push ...`; code and results as of `e6fafb3`), everything pushed, results regenerate byte-identical from `tasks.py all` (P7).
- **Cause (from `eval/metrics.py metric_table`):** an account counts as actioned if its **strongest** test-month day (`top` = idxmax p_mule over 61 daily dates) is at freeze+; FPR uses monitor+ on the same day. 718 honest accounts reach freeze+ on at least one day (regular 466, slow_saver 129, device_sharing 66, household 49). Median 1,118 accounts/day at freeze+, only ~25 newly flagged/day.
- **Levers, cheapest first:** (1) persistence: an account is actioned only if it stays at the band on >= N consecutive daily dates (N = 2 or 3), for both the freeze and the monitor counts; (2) ring gating: freeze only accounts inside a detected ring (`rings_found.parquet`) with ring score >= freeze, single-account alerts stay monitor; (3) counter-evidence demotion (passport, payroll_regular, steady_history drop one band); (4) a higher freeze cut. Prefer (1)+(2): both are design rules ("a hold needs evidence that lasts / a ring"), not threshold fitting.
- **Honesty rules:** nothing was meant to be tuned on months 5-6. Any rule added now was chosen after seeing test-month results: pick it on principle (not by sweeping N or cuts to the target), report **old and new** numbers side by side, and say in the README and `p6_eval_summary.md` that the rule was added after the first evaluation. Never change TARGETS, the any-day definition silently, or the denominators.
- **Fast loop:** compute the metric table straight from `data/scores.parquet` + `rings_found.parquet` in a scratch script (seconds) before touching `eval/`; only then change `eval/metrics.py` (+ a regression test), rerun `python tasks.py eval` (~14 min, the only process touching `data/`/`results/`), update README Results/Limitations, CLAUDE.md, commit (`P8:` prefix) and push. Leave ~20 min for the eval rerun: if the rule is not settled by ~10:05, stop.

### Target push result (20 Dec 10:05, user decisions: ship partial rule, variant A)
- Rule (`eval/metrics.py` `held_bands`, `HOLD_DAYS = 3`, `RING_GATE = 0.60`; `metric_table(..., ring_stats=, hold=True)`, old numbers in `detail["any_day"]`): a band counts after 3 consecutive daily dates at it; freeze+ only inside a found ring with ring score >= 0.60, else monitor. Actioned = strongest **held** band on any day (not the band on the top-score day: that bug gave recall 60.6% in the first rerun). Baseline gap uses the raw score queue. Disclosure curve, cross-bank and attacker tables unchanged (any-day).
- Before -> after: precision 73.6% -> **96.7%**, genuine 190 -> **15**/10k, ring detection 95.6% -> 89.3%, recall 89.9% -> 75.7%, FPR 5.4% -> **2.6% (still missed)**, time to catch 20.1 h -> 122.5 h, victims still paying 46 -> 108. Variant B (any found ring) kept 94.4% / 81.0% but genuine 25; only a ~14-day monitor hold reaches FPR 1% (rejected as fitting). README and `p6_eval_summary.md` show both sets and say the rule came after the first evaluation.

### What is next
1. P4, P5, P6 done (07:42); web desk `ui_web/` done (08:40, past the 08:30 hard stop). Next: P8: README with the real numbers above (must contain "% of rings" and "% of customers"; use the web desk screenshots), 7-slide PPT, backup video recorded by the user on the web desk (`/app/`; Streamlit as fallback). P7 clean run only if time allows (`tasks.py all` ~25 min). Submit (FIN06) by about 09:30; the form closes around 10:00 (check it).
2. P6 cross-bank table can reuse `xbank.join.build_context` / `score_with_context` and `xbank.disclosure.active_rings`.
3. P6 notes (user decision): the attacker table gets a row "without identity features (account age, shared fingerprint, cohort)", because fresh mules are young (median 43 d vs 882 d honest; before the rented-mules fix all mules were, identity-only LightGBM 0.879, now about 0.85). Report the gap either way.
4. P3 / P4 / P6: filter `account_scores` to months 5-6 (or rebuild it from `scores` on test dates): 37.7% of strongest days fall in training months, where scores are in-sample.

## Build plan (timeline, IST)

| Time | Track D (data, model) | Track U (API, UI, slides) | Checkpoint |
|---|---|---|---|
| 19:20–20:00 | P0 | P0 | gate p0 |
| 20:00–22:00 | P1 generator + attacker | P5a UI shell on `Store.mock()` JSON | **CP1** data + baseline < 0.95 |
| 22:00–00:00 | P2 features, score, reasons | P5a queue + evidence panel | **CP2** every flag has codes |
| 00:00–02:00 | P3 edges, growth, Leiden | P5b ring view, toggles | **CP3** split ring rejoins |
| 02:00–03:30 | P4 tokens, join, disclosure, passport | P5c API on real files | **CP4** disclosure curve |
| 03:30–05:30 | P6 evaluation tables | P5d attacker + cost panels, cases | **CP5** 3 tables, one run |
| 05:30–06:30 | P7 clean `tasks.py all`, fixes | P7 demo run ×2 | **CP6** code freeze |
| 06:30–08:30 | P8 README, numbers into slides | P8 PPT (7 slides), video | |
| 08:30–09:30 | P9 submit | | 30 min spare |

This original timeline is superseded from 06:35 by the Re-plan table under Progress.

### Phase details

| Phase | Files | DETAILS | Done when | If late |
|---|---|---|---|---|
| P1 | `gen/generator.py`, `gen/attacker.py`, `eval/baseline.py` (AUC only) | B1, B8.4 | 4 parquet tables; counts match; evasion and held-out rules; baseline AUC < 0.95 on months 1–4 | halve to 20,000 accounts |
| P2 | `core/features.py`, `core/score.py`, `core/reasons.py` | B2, B4 | `features.parquet`, `scores.parquet`; every freeze+ account has 3–6 codes citing its own txn IDs; trained on months 1–4 only | 1d and 30d windows only |
| P3 | `core/links.py`, `core/rings.py` | B3, B7 | spine demo: split ring as pairs (links off) → one ring (links on), each link printing its reason | skip `sync_timing` |
| P4 | `xbank/tokens.py`, `join.py`, `disclosure.py`, `passport.py` | B5, B6 | curve plotted; `score_alone` + `score_joined` for all 40k; headline sentence | cut passport ("designed, not built") |
| P5 | `api/main.py`, `api/store.py`, `api/cases.py`, `ui/` | B9, B10, B11 | endpoints on real results; approve by same user → 409; 3-minute demo clicks through | Streamlit + pyvis in `ui_fallback/` |
| P6 | `eval/metrics.py`, `baseline.py`, `attacker_table.py`, `crossbank_table.py` | B8 | 3 tables + slider frames from one command; Wilson intervals; < 30 units = count | keep plain, split shared/clean, two banks, multi-exit, slowed, combined |
| P7 | all | B12 | `tasks.py all` from clean checkout; no stubs left; demo ×2 with timer | crash fixes only after 6:30 |
| P8 | `README.md`, PPT, video | A1–A3, C1, C2 | README sections + real numbers; 7 slides in mandated order | — |

**Cut list (only when a checkpoint is missed, in order):** reversal animations (keep event + notice) → merchant passport → held-out archetype/evasion → `sync_timing` → React UI (Streamlit) → halve dataset. **Never cut:** link edges, disclosure curve, attacker table, baseline comparison.

## Key numbers (from DETAILS.md Part B)

- **World:** Bank A 24,000 / Bank B 16,000; 6 months; ~10 txns/account/month (~2.4M); rings 130 × 3–5, 130 × 6–20, 4 × 50–100 (~2,380 mules); 1,200 legit + 40 colluding merchants; 300 ATMs, 6 exchanges, 4 wallets. Lookalikes (each ≥ 300 accounts or 30 entities): payroll, household, merchant_retail, merchant_clique, aggregator, device_sharing, slow_saver, small_business. Rings and lookalikes matched on degree, volume, channel mix.
- **Evasions:** `split_shared`, `split_clean` (held out, from month 5), `two_banks`: ring size ≥ 4 only; `multi_exit`, `slow` (days/weeks/months): any size; `trading_wash` archetype held out, months 5–6 only.
- **Split:** train/tune months 1–4, test 5–6; nothing tuned on 5–6. Own-history baseline = months 1–2 + synthetic pre-period.
- **Bands:** clear < 0.30 ≤ monitor < 0.60 ≤ freeze < 0.85 ≤ escalate. Actioned = freeze/escalate. Alert budget K = 40/day.
- **Links:** common_source 0.35, common_exit 0.35, shared_fingerprint 0.30, opening_cohort 0.15, sync_timing 0.25 (corr ≥ 0.8 over ≥ 7 days); combined `1 − Π(1 − w)`; strong ≥ 0.55. Only among candidates (≥ 0.30) + 1-hop money neighbours, via inverted indexes. Never parallel to a money edge.
- **Growth:** seeds band ≥ monitor; follow money edges ≥ 5% of flow or strong links; add if score ≥ 0.30 or link ≥ 0.55; stop at clear AND (steady_history OR passport OR payroll_regular). Leiden `ModularityVertexPartition`, fixed seed. Ring score = 0.5 mean p + 0.3 forwarded share + 0.2 mean inner link strength.
- **Join:** token = HMAC-SHA256(K_join, account_id) hex[:32]; matching service never holds K_join. Crosses per token: band, reason code names, link evidence refs, passport claim only. Sweep thresholds 0.9 → 0.1.
- **Passport:** ≥ 3 months steady retail, repeat share ≥ p50, KYC, no inflow from freeze+; ×0.4 on links through it; withdrawn on freeze+ inflow or repeat share < p25; rescoring forward only.
- **Metrics targets (test months):** precision (freeze) ≥ 0.85, ring detection ≥ 0.70, account recall ≥ 0.70, FPR ≤ 1%, genuine touched ≤ 20 / 10k, baseline gap > 0. Wilson 95%; < 30 units → count. 12 min per review.
- **Cases:** `flagged → hold_requested → held → challenged → reversed | upheld`; approver ≠ requester; reversal notice (token + case_id) to the other bank.

## Decisions (do not relitigate)
- Python 3.13 in `.venv` (3.14 is the machine default but lightgbm / python-igraph / leidenalg wheels may lag).
- `tasks.py` is the orchestrator because this Windows machine has no `make` (`mingw32-make` exists; the `Makefile` just calls `tasks.py`). "`make all`" in the docs = `python tasks.py all`.
- Repo root is this folder (DETAILS A7's `fin06/` = here).
- Passport: the ×0.4 multiplier is the rule; B3.2's "0.15 for common_exit through a passport merchant" is that rounded (0.35 × 0.4 = 0.14).
- Reason code `COUNTER_EVIDENCE_CHECKED` is listed always and does **not** count toward the 3–6 codes.
- API cases and payloads use tokens, never raw account IDs. API tests run on `Store.mock()`; its JSON shapes (docstrings in `api/store.py`) are the Track D ↔ Track U contract.
- Accounts are scored daily in test months; `core.score.account_scores` collapses to one row per account (strongest day) for rings, join and the queue.
- `K_join` comes from `AXENTRA_JOIN_KEY` (`.env`, never committed); tests use a fixed key.
- P1 data contract (later phases rely on it):
  - `accounts.pre_period_in` / `pre_period_out`: B1.5 synthetic pre-period averages for the own-history baseline.
  - Account ids are neutral (`AC000123`); the bank is only in `accounts.bank`. Colluding merchants are **external** QR payees (`CM…`, not accounts); legit merchants are accounts (`type == merchant`).
  - External ids: victims `V…`, ATMs `ATM…`, exchanges `EXn` (deposit ref in `exit_ref` as `EXn-<ref>`), wallets `WALn` (`WALn-<id>`), ring operator accounts `XO…`, suppliers `SUP…`, clients `CLI…`, employers `EMP…`, people `XP…`, billers `BILL…`.
  - `exit_type`/`exit_ref` are set on every outflow from a bank account (bank_transfer ref = payee id; CARD purchases count as `merchant_qr`) and null when the payer is external. `device_id`/`ip_prefix` are the payer's, null for external payers.
  - Extra ground-truth columns: `rings.bucket, slow_level, shared_traces, last_active_ts, txn_ids` (the ring's planted flow, for P6 money-not-recovered; never a feature); `victims.amount_per_payment, interval_days, still_paying` (fixed schedules, so the attacker keeps victims and amounts).
  - `baseline_auc` leaves out mules of rings whose first inflow is after the months it scores (nobody can catch a ring before it exists); this makes the < 0.95 check stricter, not looser.
  - split_clean pairs share no victim, exit_ref (ATMs and colluding merchants drawn disjoint per pair), device, IP prefix or rare email pattern, in the planted world and in the attacker's rebuild. They do keep their victims' fixed schedules, so payments into different pairs can still line up in time: that lockstep is inherent to "same victims and amounts" (B8.3) and is left as is.
  - Rented vs fresh mules (user decision, 20 Dec): each ring member is `rented` (an ordinary customer's existing account: opening 1-5 years before month 1, honest branch/agent, income band, KYC, income-source mix (can be payroll staff, outside the salary-drive cohorts) and everyday spend; no opening cohort, no throwaway email; on the operator phone with p 0.2 instead of 0.6) or `fresh` (as before: cohorts, young, shared phones), `rented_share: 0.5` in `gen/config.yaml`. split_shared rings make every pair keep a fresh member, which carries the operator phone and the onboarding cohort (`G.operator_member`). Ground truth `accounts.mule_kind` ("rented" / "fresh" / null), in `GROUND_TRUTH_COLUMNS` and `core.features.FORBIDDEN_COLUMNS`, never a feature. The attacker keeps the flag; a rented member keeps its opening date, branch and email, and never joins a rebuilt cohort.
  - Ring members are in account-id order (generator and attacker), so a split ring's pairs are `ring_networks(sorted member ids)`.
  - No transaction predates its account's `open_date` (day-floored) in any world: the attacker opens split_clean members before their first remaining transaction and, like the generator, drops a cohort member's background rows from before its new opening day.
  - Lookalike tests check the B1.3 rule itself (≥ `min_accounts` accounts OR ≥ `min_entities` entities; payroll/aggregator = one entity per account, households by home IP, device-sharing groups by shared phone, merchant cliques by accounts only), not accounts ≥ `min_entities` (test strengthened in the P1 fix pass).
  - Attacker: each eligible ring gets exactly that scenario's evasions; scenarios without `two_banks` put all members in one bank (scenario worlds' bank counts shift a little); `size_*`, `held_out_trading_wash` and `merchant_hub_*` return the planted world unchanged; `merchant_hub_*` eligibility is all False (those rows use lookalike merchants).
- P2 feature / score / reason contract (later phases rely on it):
  - A scoring date is a midnight timestamp; its features use only transactions with `ts <` that date. Scoring dates (`core.features.scoring_dates()`): weekly in months 1–4, daily in months 5–6 (1 May–30 Jun). Accounts not open yet get no row for that date.
  - The 1h window = the account's busiest hour on the day before the scoring date. 90d pass-through fills the part before 1 Jan from the pre-period monthly averages. `pass_through_*` is NaN when there was no inflow in the window (LightGBM handles NaN).
  - Percentiles are ranks within (scoring date, bank, type, income_band, age bucket), `method="min"` (ties take the lowest rank). `forwarded_share_w` = min(pass-through, 1). Own baseline = pre-period monthly throughput (weight 6 months) plus months 1–2 seen before the date, floored at Rs 1,000/month; ratios capped at 100.
  - Email patterns are not used for `shared_fp_undeclared` (all 16 patterns are shared by ≥ 171 accounts); IP prefixes count at 1/typical prefix size. No declared relationships exist in the data, so every sharing counts.
  - `nonretail_merchant_share` judges merchants from transactions before the scoring date's month start (month 1: before the date). `payroll_regular` = one payment per month from one source in ≥ 2 of the last 3 complete months, amounts within 25%.
  - `sync_score` 0 (P3 fills it for candidates), `xbank_ring_neighbours` 0 (P4), `passport_weight` 0 = neutral (P4).
  - `features.parquet` also carries raw helper columns (`in_30d`, `out_30d`, `outflow_cps_pct_30d`, `exit_types_30d`, `cohort_size`, `shared_fp_undeclared`); the model reads `feature_columns()` only.
  - `fit_and_score(features, accounts, rings=None)`: additive kwarg. Training rows = scoring dates < 1 May. Mule rows with no own flow in the last 30 days are left out of training; with `rings`, so are mule rows before the ring's first inflow (labels only, never a feature).
  - Outputs: `data/scores.parquet` (daily: account_id, scoring_date, p_mule, band, score_alone = p_mule), `data/account_scores.parquet` (strongest day per account, incl. `scoring_date`), `data/reasons.parquet` (account_id, code, strength, txn_ids, text, fired), `data/counter_evidence.parquet`, `data/model_lgbm.txt`. `account_scores` takes the strongest day over **all** dates (train-month rows are in-sample); P6 should filter to test months itself.
  - Reasons are explained at the account's strongest day and cite its txns from the 30 days before (widened to 90). B4.1 thresholds are kept as written (p95 / p99 / p5, ≥ 0.8, ≥ 0.9, 30 d and 10×). When fewer than 3 rules fire, the strongest remaining rules **with evidence** fill to 3, marked `fired = False` and "(below threshold)" in the text, strength kept below every fired code. `CROSS_BANK_LINK` never fires before P4.
  - Reason-code extension of the B4.1 table (user decision, P2 tester round): `YOUNG_IN_COHORT` (account age <= p25 of all accounts of the same bank and type on that date, and `cohort_size_pct` >= p75; cites the account's earliest txns) and `YOUNG_SHARED_ID` (same age test, and `shared_fp_undeclared_pct` >= p75; names the shared device/IP ids and cites txns made from them, else the earliest txns). They explain the model's top features (`account_age_days`, `shared_fp_undeclared_pct`, `cohort_size_pct`), which no B4.1 code covered. `SHARED_FINGERPRINT` text names the shared device/IP ids. `FAST_FORWARD` takes the strongest (lowest peer percentile) of its 1d / 7d / 30d median-delay windows. Counter-evidence `repeat_counterparties` fires at >= p90 of peers (was p50).
  - Training labels: every row of a held-out ring (`rings.held_out`, else the `trading_wash` archetype in `accounts`) is NaN, whatever its timing. LightGBM runs with `deterministic=True, force_row_wise=True`.
- P3 links / rings contract (later phases rely on it):
  - Candidates, seeds and ring scores use `core.links.test_month_account_scores(scores)` (strongest day in months 5-6), not `account_scores` (all dates, in-sample). Full data: 4,154 candidates (p >= 0.30).
  - Additive kwargs (tests unchanged): `link_edges(..., with_sync_score=False)` returns `(links, sync_score)` when True; `ring_stats(..., links=None)` takes the inner link strengths (without it the link term is 0).
  - Link scope: every link has a candidate at one end, the other end a candidate or a 1-hop money neighbour; `sync_timing` among candidates only. A key used by more than `MAX_KEY_ACCOUNTS = 100` accounts inside its window (common_source also over the whole period: employers) is public infrastructure, not a trace.
  - common_exit: ATM **and merchant QR** within 24 h (a shop or ATM sees ~200-300 honest payers over 6 months), merchant-QR pairs only between two candidates; crypto / wallet refs and external bank-transfer payees match exactly at any time. Evidence starts with the exit_ref (`xbank.passport.apply` reads `evidence[0]`).
  - Evidence lists read in triples `[key, ref_a, ref_b, ...]` (no dedupe across keys) for common_source / common_exit; shared_fingerprint lists the shared device keys then shared IP prefixes (no txn refs); opening_cohort evidence = labelled keys then both open dates once: `agent=B-AG0242, branch=B-BR024, opened=2026-01-14/2026-01-08`.
  - shared_fingerprint = same device or phone hash. IP prefixes (ISP blocks, ~6 unrelated accounts each) and email patterns (>= 122 each) alone are not fingerprints; a shared IP prefix is appended to the evidence of a device link.
  - sync_timing = Pearson correlation of hourly transaction counts over the days both were active (>= 7 co-active days), threshold 0.8 as specified: only 4 pairs on full data (planted lockstep gives same-ring correlation ~0.3 vs ~0.02 for others). `data/sync_scores.parquet` = each candidate's highest correlation (the `sync_score`); `features.parquet` is not rewritten (the P2 model was trained with it at 0).
  - Growth nodes: `steady_history` = feature >= `STEADY_MIN = 0.5` (weekly CV <= 0.5) at the account's strongest test-month day; `payroll_regular` = feature == 1; passport False until P4. The stop rule stops 2.3% of rented and 0.9% of fresh members.
  - Leiden graph = money edges with share >= 5% (larger of the two ends' shares) + strong links only (the edges growth follows). With all weak links the full data collapsed into 18 blobs of up to 849 accounts. Communities of one account are dropped (an account alert, not a ring). Ring ids `FR0001...` in order of their smallest member id.
  - Outputs: `data/money_edges.parquet`, `link_edges.parquet`, `sync_scores.parquet`, `rings_found.parquet` (links on), `rings_found_links_off.parquet`, `ring_stats.parquet`, `results/spine_demo.md`.

- P4 join / disclosure / passport contract (later phases rely on it):
  - Joined rescoring does not re-run the model (trained with `xbank_ring_neighbours = 0`): noisy-OR `score_joined = 1 - (1 - score_alone) * prod(1 - strength(x, y) * v(y))` over cross-bank neighbours y; v = disclosed band midpoint (clear 0, monitor 0.45, freeze 0.725, escalate 0.925). A pair counts only with **both ends disclosed** and combined strength **>= 0.55** (P3 strong rule); a cross-bank money edge (>= 5% of x's flow, y's token matched) is one trace of 0.35. `score_joined >= score_alone` always. `xbank_ring_neighbours` = counted neighbours at freeze+. `features.parquet` is not rewritten.
  - `pct_customers_disclosed` = accounts whose band crossed / all 40k (counterparty tokens carry no fields: 39,785 accounts have a cross-bank payment, so counting them would make disclosure ~100% at every threshold).
  - Ring detection on the curve = B8.1 over planted rings active in months 5-6 (`last_active_ts >= 1 May`, 252), test-month scores. False positives added = honest accounts at freeze+ joined but not alone.
  - Cross-bank link types: only common_source, common_exit, shared_fingerprint (their refs meet at the service); opening_cohort and sync_timing never cross. The service rejects tokens that are not 32 hex chars, bands outside the four, untokenised refs.
  - Passport "receives from flagged accounts" = flagged payers' share of the merchant's retail (`merchant_qr`) inflow amount >= 5% (`FLAGGED_INFLOW_SHARE`), at issue (all history) and withdrawal (cumulative since issue, denominator includes the 90 days before issue; `withdrawn_at` = the payment that crosses 5%); p50 (issue) and p25 (withdraw) over merchants with retail payments; flagged = first scoring date at freeze/escalate (daily scores). Issued at 1 May; the joined score honours passports not withdrawn by 30 Jun (simplification of "forward only"). `passport_weight` feature stays 0.
  - Results files: `results/disclosure_curve.csv` (passports on, the default), `disclosure_curve_passports_off.csv`, `disclosure_curve_loose.csv`, `disclosure_curve.png`, `p4_join_summary.md`.

## Commands
- `python tasks.py check | data [--small] | features | rings | join | eval | all | api | gate pN | status`
- `pytest -m "pN and not full"`: fast phase loop. `pytest -m pN`: incl. full-data checks.
- `uvicorn api.main:app --reload` (port 8000), then open http://localhost:8000/app/ (web desk, the demo UI). React `ui/` is cut.
- `streamlit run ui_fallback/app.py`: Streamlit fallback UI.

## Gotchas
- `ui_web/` is served as static files: edits show on browser refresh, no server restart. Cases live in API memory and reset on restart.
- `eval/` is a package name that shadows the builtin `eval` inside modules that `import eval`; always `from eval import x` / `import eval.metrics`.
- `tests/test_p7_p8_release.py` greps shipped code for `NotImplementedError` (the `except` in `gen.generator.main` is gone since P1).
- Since P1, `test_pipeline_runs_end_to_end_doing_nothing` (p0) runs `tasks.py all`, which regenerates the full data (about 1 min), so the p0 tests take 1-2 min.
- The P0 gate passes with P1+ tests red: the gate only runs markers up to the phase being gated.
- Only one process at a time may regenerate `data/` (`tasks.py data`/`all`, `pytest -m p0`, `gate`): parallel agents must not both do it.
- The attacker's output for a given seed changed with the P1 branch fix (extra random draws); compare scenario worlds only within one code version.
- The generator's random IPs must come from the ISP pool (`G` pools); IDs or values drawn outside the pools of honest accounts leak the mule label.
- 40k accounts × daily scoring dates in months 5–6 is ~2.4M feature rows: vectorise in pandas, compute link edges only among candidates.

## Commit plan (target: 180–200 commits for the whole project)

The whole project should land in **about 180–200 commits**. Commit small: one logical change per commit (a function, a test fix, a UI component, a config tweak, a doc section), never a whole phase in one commit. Never pad with empty or cosmetic commits to hit the number; if a phase runs under budget, split real work finer, not fake it.

| Phase | Commit budget | Cumulative |
|---|---|---|
| P0 Setup | 8 | 8 |
| P1 Generator + attacker | 25 | 33 |
| P2 Features, score, reasons | 25 | 58 |
| P3 Edges, growth, Leiden | 25 | 83 |
| P4 Join, disclosure, passport | 20 | 103 |
| P5 API + UI | 40 | 143 |
| P6 Evaluation | 20 | 163 |
| P7 Freeze | 10 | 173 |
| P8 Submission materials | 15 | 188 |
| P9 Submit | 2 | 190 |

- Status after P1: 41 commits vs 33 target (+8: the tester/fix rounds). Within the ±10 band; keep P2 at about its 25.
- Status after P2: 54 commits (incl. the gate commit) vs 58 target (−4). Within the band; P3 can split a little finer.
- Status after P3: 86 commits (incl. the gate commit) vs 83 target (+3). Within the band.
- Check the running count with `git rev-list --count HEAD`; every gate report prints it next to the budget. If a gate finishes more than 10 commits off its cumulative target, adjust the next phases' granularity.
- Every commit leaves the earlier phases' gates green (the current phase's tests may still be red mid-phase).
- Messages: imperative, prefixed with the phase, e.g. `P3: add common_exit link edges via exit_ref index`. The phase's last commit is `P3: gate PASS` together with its report and the Progress row update.

## Repo rules
- Never commit `.env`, generated parquet, or anything with a real person's data (all data is synthetic).
- No AI/tool attribution in commits, code or docs.
