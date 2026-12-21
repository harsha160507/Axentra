# Judge 6: Practical Value

**Criterion:** how useful is each entry to a real bank fraud team, and to the hackathon audience? I weighed five things: analyst usefulness (reason codes tied to evidence, triage, case and cluster views), how honest merchants are treated, governance (audit, maker-checker, appeal, rate limits), how quickly someone can run it and see value, and how far it respects real bank constraints. A detector that works counts for more than presentation. I spot-checked the claims below in the repos themselves, and nothing was modified.

## 1. Score table

| Repo | Score (1-10) | Rank | One-line verdict |
|---|---|---|---|
| Axentra | 8 | 1 | Most complete analyst desk over a detector that works: evidence-cited reasons, money-reachable queue, maker-checker, challenge and reversal with a notice to the other bank. Held back by a ~25-minute pipeline before the desk shows anything, and by in-memory cases. |
| MuleScope | 7 | 2 | Best for the audience: a live static site with a guided demo, plus evidence sentences, a clear-with-reason path, a per-bank case file and a victim call list. Governance is browser storage only. |
| SENTRY | 6 | 3 | Most polished full-stack case management (append-only audit log, reopen, live demo). At the default threshold it misses 81% of mules. |
| MuleGuard | 5 | 4 | Trustworthy label-free scorecard, plain-English reasons, uploads your own CSVs, case file names the banks to notify. No review workflow, audit or privacy. |
| MuleTrace | 4 | 5 | Slick deployed UI with evidence packets and money-flow traces. The detector rests on ~270-account worlds with 78% blind precision, and notes are not durable. |
| CHAKRA-DPI | 3 | 6 | Best governance in the field (no freeze routes, hash-chained ledger, 60-day SLA, notices in three languages) around a detector that misses ~88-90% of mules. Demo ring badges are hard-coded. |
| MND | 2 | 7 | A sensible ranked queue at real scale, delivered as CLI and SQL only: no UI, no cluster view, no governance, no merchant false-positive breakdown. |

## 2. Per-repo reasoning

### Axentra: 8
**What the analyst gets.** `api/cases.py` implements a real case state machine: flagged, hold requested, held, challenged, then reversed or upheld. The approver must differ from the requester (CaseError, mapped to 409 in `api/main.py`). A reversal needs a reason, emits a notice to the other bank and rescores the ring. The web desk (`ui_web/app.js` lines 152 and 565-567) drives this whole flow, so it is more than an API.

**Triage and evidence.** `api/store.py::queue` ranks the queue by money still reachable in the ring, which is the right triage key. `/lookalike` shows the honest merchant that was left out of the queue, and why. 0/300 merchant-hub lookalikes reach freeze+.

**Advocate arguments.** I accept the rivals' charge that reasons are padded: only 424 of 2,980 freeze+ accounts have 3 or more codes that actually fired (`results/p2_score_summary.md` line 28). The padding is marked as such, so it is not deceptive. I accept the missed FPR target (2.6% against 1%). I reject the "join is worse than Bank A alone" attack, because the two rates use different denominators.

**Practical weaknesses.**
- No precomputed data is committed (`data/` holds only `.gitkeep`), so the desk needs `python tasks.py all`, about 25 minutes, before it shows anything.
- Cases live in memory, users are free-text strings with no authentication, and there is no hosted demo.

### MuleScope: 7
**For the audience.** Nothing in the field is easier to show. It has a live URL, a 60-second guided demo, a "live month" replay, a deck and a video (README lines 5-29), and it is a static build with no server.

**For an analyst.**
- `Dossier.tsx` shows each reason's point contribution with an evidence sentence.
- `Review.tsx` offers confirm, or clear with a structured reason (CLEAR_REASONS). Clearing removes the account from rings, which is a real way back for a wrongly flagged customer.
- `caseFile.ts` gives a printable case file per ring, and `exportCsv.ts` exports scores without PII.
- The victim call list and the golden-hour figure (91-93% of cash-out still stoppable) speak directly to recovery.

**Honest merchants.** Mitigating codes M01-M04 are backed by an ablation: switching them off doubles false alarms.

**Advocate arguments.** I accept the conceded attacks:
- The "keyed-hash" tokens are cosmetic (FNV-1a, `generate.ts:83`).
- Decisions persist only in `localStorage` (`src/App.tsx` lines 79-91), so there is no audit trail, no maker-checker and no multi-analyst accountability.
- The world is small (10 rings per world).

These keep it below Axentra. The detector does work on its own world (P 0.98 / R 0.92 over five seeds), so the UI sits on something real.

### SENTRY: 6
**Governance.** Best in the field after CHAKRA's:
- `services/audit_service.py` is append-only, with no update or delete route (line 5), and exports to CSV.
- `review_service.py` supports start, dismiss, escalate, reopen and priority changes, with structured reasons, version checks and idempotency keys.
- There is a live Vercel/Render demo (README line 29) and a React UI with pages for investigation, audit log, comparison and heatmap.

**Evidence and merchants.** Reason codes carry each reason's point share and are built from the account's own figures (`engines/reason_codes.py`). Merchant false positives are 0/180.

**What holds it back.** The prompt's warning applies here: at the shipped threshold, recall is 19%, and DMR and RBF are 0/13 and 0/19. A fraud team would miss four in five mules unless it moved the slider, and the better threshold (48) is in-sample.

**Advocate arguments.**
- Accepted: identity is simulated ("SIMULATED IDENTITY - NOT AUTHENTICATION", `core/identity.py`), so there is no real maker-checker.
- Accepted: the default secret is `dev-only-change-me`.
- Rejected: the "cosmetic pseudonyms" attack, because the engines do read pseudonymous IDs in the shared scope.

Strong plumbing over a weak default detector puts it third.

### MuleGuard: 5
**Strengths.**
- `app.py` (Streamlit, `streamlit run app.py`) accepts a bank's own accounts and transactions CSVs (`file_uploader`, line 175). Bad rows are counted in `ingest.py`. This is the most direct "try it on your data" path in the field.
- Every score point traces to a named signal or reduction with a plain sentence (`scoring.py:_signal_text`).
- `dashboard/casefile.py` builds a Markdown case file per ring that names the banks to notify.
- Budget-matched evaluation and money-weighted recall (0.91 on `hard`) are the metrics a fixed-capacity team actually works to.
- The detector is credible across 20 worlds (P 0.929 / R 0.794 on `hard`).

**Weaknesses.**
- No review, dismiss, audit, appeal or maker-checker exists. A grep of `app.py` finds only download buttons.
- There is no privacy boundary (README line 362).
- The no-report payroll-mimic loophole is a real operational hole.

**Advocate arguments.** I accepted MuleGuard's self-correction on MND's `.gitkeep` claim, which counts in its favour. It is useful as a detection workbench, not as a case tool.

### MuleTrace: 4
**What the analyst gets.** Presentation is strong:
- a live deployment (`muletrace-five.vercel.app`) with nine committed screenshots, including case detail, network reveal and swimlanes;
- a case list, reason codes with points and evidence transaction IDs (`scoring.py`);
- a money-flow trace that conserves money exactly (`evidence.py::trace_money_flow`), CSV case export, and an allowlisted evidence packet for the counterpart bank (`novelties.py::build_evidence_packet`);
- the Blind Merchant Challenge, a good teaching tool for the audience.

**Weaknesses.**
- Governance is session-scoped notes. The README (line 83) admits that the SQLite store resets on instance recycling.
- There is no audit, maker-checker or appeal.
- The detector is measured on 230-295-account cohorts with ~16% prevalence, and precision on the blind cohort is 78.1%.

**Advocate arguments.**
- Accepted MuleScope's "1/72 is merchants only; FP=10 overall" attack, which MuleTrace conceded as framing.
- Accepted that the TOK pseudonyms are unkeyed SHA-256.
- Rejected the "crippled local baseline" attack: MuleTrace showed budget-matched arms (`evaluation.py` lines 116-129).

The UI outruns the evidence beneath it.

### CHAKRA-DPI: 3
**Governance, verified.** CHAKRA has the strongest bank-governance story in the field:
- The middleware returns 404 for any freeze, lien, hold or debit path (`src/risk_service/api.py`, ~line 540).
- The ledger is append-only, enforced by SQLite ABORT triggers (`src/init_dbs.py` lines 255-272).
- There is a 60-day SLA tracker and a notice engine with English, Bengali and Hindi templates (`src/compliance/`, `configs/notice_templates/`).
- Epoch-keyed tokens with revocation and rate limits, Docker Compose and a four-view Streamlit UI round it out.

**The detector.** ROC-AUC is 0.5948 and recall 10-12%, so a bank adopting it would miss ~9 in 10 mules. "Priority precision 1.0" rests on about 16 true positives.

**Advocate arguments.**
- Rejected CHAKRA's request to rank it highest on practical value. Recourse machinery has little value when almost nothing is flagged.
- Accepted SENTRY's attack, verified: the war-room "CRITICAL ILLICIT MULE RING" badges and the Konnagar descriptions are hard-coded scenario text (`ui/data_service.py` lines 159-172), not detector output. That misleads a demo audience.
- No cluster view exists; the subgraph is shown as a table.

The governance layer is reusable, which is why it scores above MND.

### MND: 2
**Strengths.** `scoring.account_queue` is a sensible triage design: `risk * log1p(value) * concentration`, with concentration down-weighting always-busy legitimate hubs. Its reason strings never claim a pattern that was not found ("elevated model score without a single clear structural pattern"). The six DuckDB investigation queries in `sql/investigation.sql` are practical analyst tools. "54.5% of laundered value in the top 2% of transfers" at a 0.177% base rate is the most realistic operating figure in the field.

**Weaknesses.**
- There is no UI, no graph or cluster view, and no case, audit, appeal or maker-checker. MND concedes all of these.
- Reasons cite no transaction IDs.
- There is no per-type merchant false-positive measurement, and MND itself calls mule-versus-hub separation "the central open problem".
- Precision at the 2% budget is ~3.4%, about 30 false alerts per true one, which is costly for a review team.
- The headline figures need a Kaggle download; there is no committed metrics file.

**Advocate arguments.** I accepted MND's correction that its figures are committed as PNGs.

## 3. Debate notes

**Attacks that landed hardest on practical value:**
- **SENTRY's 19% default recall** (everyone). A governance-rich UI that misses 81% of mules at its own default threshold is a hard sell to a fraud team.
- **CHAKRA's near-random detector**, plus SENTRY's find that its demo ring badges are hard-coded text (verified in `ui/data_service.py`). The second is worse for credibility: it presents scripted text as detector output.
- **MuleScope's localStorage decisions** (CHAKRA, SENTRY). This is conceded and real, and it is the main gap between MuleScope and first place.
- **Axentra's padded reasons** (MuleScope). The padding is real, but the file marks it. It dents the "3-6 reason codes" claim, not its honesty.
- **MuleTrace's "1/72 merchant FP" framing** (MuleScope). Overall FP is 10, and blind precision is 78.1%.

**Attacks I rejected:**
- "Axentra's join is worse than Bank A alone." The denominators differ, as Axentra showed from `p6_eval_summary.md`.
- "SENTRY's pseudonyms are cosmetic." The shared-scope engines do read pseudonymous IDs.
- "MuleTrace's local arm is starved." The budget-matched arms exist.

**Who lost credibility:**
- **MuleGuard and MuleScope** both made the false "`docs/img` holds only `.gitkeep`" claim against MND. Both corrected it themselves in rebuttal, which partly restores them.
- **CHAKRA's opening** claimed it "does each" FIN06 item, then conceded the cluster view was missing. Its `eval_report` labels ROC-AUC 0.59 a "PASS".
- **MuleTrace's README** uses superlatives ("Signature Novelties") that its own brief told judges to discount.
- **Axentra's opening** said "3-6 reason codes" without noting that most were filled below threshold.
- **MND's opening** said it was "the only contestant at bank-transaction scale", which overlooks Axentra's 2.4M transactions.

SCORES_JSON: {"Axentra":8,"SENTRY":6,"MuleGuard":5,"MuleScope":7,"MuleTrace":4,"CHAKRA-DPI":3,"MND":2}
