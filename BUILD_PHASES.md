# FIN06 build phases

HACKDAY 2.0 · build plan for the spec in DETAILS.md · drafted 19 Dec, 7:18 PM IST

**Clock.** The hackathon started 19 Dec at 10:00 AM IST and runs 24 hours, so submission closes around **20 Dec, 10:00 AM IST** (check the official form for the exact cut-off). That leaves about **14.5 hours**. This plan finishes building by **6:30 AM** and keeps the last 3.5 hours for the PPT, the demo video and submission, with slack for things going wrong.

**The spine.** Three things must exist whatever happens: **link edges that rejoin split rings**, **the disclosure budget curve**, and **the attacker table**. Every phase says which of the three it serves. If a phase overruns, cut from the "cut first" list, never from the spine.

**Tracks.** Phases are written so two people can work in parallel: **Track D** (data, model, graph, evaluation, Python) and **Track U** (API, UI, slides). If you're solo, do Track D first, then the API, then the Streamlit fallback UI instead of React.

---

## Timeline at a glance (IST)

| Time | Track D (data and model) | Track U (API, UI, slides) | Checkpoint |
|---|---|---|---|
| 7:20 – 8:00 PM | P0 Setup | P0 Setup | repo runs `make` |
| 8:00 – 10:00 PM | P1 Generator + attacker | P5a UI shell on mock JSON | **CP1, 10:00 PM:** data exists, baseline not near-perfect |
| 10:00 PM – 12:00 AM | P2 Features, score, reasons | P5a continued: queue + evidence panel | **CP2, 12:00 AM:** every flag has reason codes |
| 12:00 – 2:00 AM | P3 Edges, seed growth, Leiden | P5b ring view with toggles | **CP3, 2:00 AM:** a split ring rejoins on link edges |
| 2:00 – 3:30 AM | P4 Tokens, join, disclosure, passport | P5c API wired to real files | **CP4, 3:30 AM:** disclosure curve plotted |
| 3:30 – 5:30 AM | P6 Evaluation tables | P5d attacker + cost panels, cases | **CP5, 5:30 AM:** all three tables from one run |
| 5:30 – 6:30 AM | P7 Freeze: `make all` from clean, fix bugs | P7 Freeze: demo run-through | **CP6, 6:30 AM:** code freeze |
| 6:30 – 8:30 AM | P8 README, results into slides | P8 PPT, demo video | |
| 8:30 – 9:30 AM | P9 Submit | P9 Submit | submitted with 30 min to spare |

Sleep: if two people, take 90-minute turns between 2 AM and 6 AM. The checkpoints decide who sleeps when, not the clock.

---

## P0. Setup (7:20 – 8:00 PM)

- Create the repo with the layout in DETAILS.md A7.
- `requirements.txt`: numpy, pandas, pyarrow, faker, lightgbm, scikit-learn, statsmodels, networkx, python-igraph, leidenalg, matplotlib, fastapi, uvicorn, pydantic.
- `pip install`, and check that `import leidenalg` works (it is the one most likely to fail; if it does, fall back to `networkx.community.louvain_communities` and note it).
- `Makefile` with empty targets: `data`, `features`, `rings`, `join`, `eval`, `api`, `all`.
- `gen/config.yaml` with the numbers from B1.1 and a fixed seed.
- UI: `npm create vite@latest ui -- --template react`, add `react-force-graph-2d` and `recharts`.

**Done when:** `make all` runs end to end (doing nothing) and the UI dev server shows a blank page.

---

## P1. Generator and attacker (8:00 – 10:00 PM) · serves all three

Files: `gen/generator.py`, `gen/attacker.py`.

1. Accounts: 40,000 across Bank A (24,000) and Bank B (16,000), with open dates, branch, agent, type, income band, KYC, device/IP/phone fingerprints (B1.2).
2. Legit lookalikes first (B1.3): payroll, households, restaurants and shops with repeat customers, merchant clique, aggregators, innocent device sharing, slow savers.
3. Background transactions: about 10 per account per month for 6 months, about 2.4M rows.
4. Rings: 264 (130 of size 3–5, 130 of size 6–20, 4 of 50–100), with victims and exits (bank transfer, QR, cash, crypto, wallet).
5. Evasions as flags on each ring; the split and two-bank evasions only for rings of 4 or more; `split_clean` and `trading_wash` only from month 5.
6. Write `accounts`, `transactions`, `rings`, `victims` as parquet.
7. **Quick check:** fit the logistic-regression baseline (B8.4) on months 1–4. If its AUC is above about 0.95, the rings are too easy: make the lookalikes match the rings more closely on degree, volume and channel mix, then re-run.

**CP1 (10:00 PM).** Data exists, ground-truth counts match B1.1, baseline is not near-perfect. **If late:** halve accounts to 20,000 and keep going; intervals widen, but the spine survives.

---

## P2. Features, score, reason codes (10:00 PM – 12:00 AM) · serves all three

Files: `core/features.py`, `core/score.py`, `core/reasons.py`.

1. Features at 1h, 1d, 7d and 30d windows (B2): pass-through, retained ratio, forwarded share, exit diversity, cash/crypto share, dormancy burst, cohort size, history change, fingerprint sharing. Turn counts into peer percentiles.
2. LightGBM on months 1–4 → `p_mule`. Freeze band cut-offs (B4) on months 1–4.
3. Reason-code rules (B4.1), each citing transaction IDs; always list the counter-evidence checked.
4. Write `features.parquet` and `scores.parquet` with `score_alone`.

**CP2 (12:00 AM).** Every account at freeze or above has 3–6 reason codes with transaction IDs. **If late:** compute only the 1d and 30d windows, and add the others later if time allows.

---

## P3. Edges, seed growth, rings (12:00 – 2:00 AM) · serves link edges

Files: `core/links.py`, `core/rings.py`.

1. Money edges, aggregated per account pair (B3.1).
2. Link edges among candidates only (score at monitor or above, plus 1-hop money neighbours), using inverted indexes by victim, exit_ref, device, and branch+week. Five types with the default weights in B3.2, combined as `1 − Π(1 − w)`.
3. `sync_timing` last: hourly activity correlation among candidates only. **If it's slow, skip it;** the other four links still rejoin most split rings.
4. Seed growth (B7.1), then Leiden (B7.2), then ring score (B7.3).
5. **Spine test:** pick a `split_shared` ring, show it as separate pairs with links off and one ring with links on, and print each link's reason.

**CP3 (2:00 AM).** The spine test passes. This is the demo's best moment, so do not move on until it does.

---

## P4. Cross-bank join, disclosure budget, passport (2:00 – 3:30 AM) · serves disclosure curve

Files: `xbank/tokens.py`, `xbank/join.py`, `xbank/disclosure.py`, `xbank/passport.py`.

1. HMAC-SHA256 tokens with a shared key (B5.1).
2. Join: tokens from both banks inside the share threshold, plus tokens on cross-bank payments; rescore to get `score_joined`.
3. Disclosure sweep over thresholds 0.9 → 0.1; save `disclosure_curve.csv` and `.png`.
4. Passport issue, honour (0.4 link-weight multiplier) and withdraw (B6). **First to cut if behind.**

**CP4 (3:30 AM).** The disclosure curve is plotted, and scores alone vs joined exist for every account. **If late:** cut the passport (cut list item 2) and note it as "designed, not built".

---

## P5. API and UI (Track U, 8:00 PM – 5:30 AM in parallel)

| Sub-phase | When | What |
|---|---|---|
| P5a | 8:00 PM – 12:00 AM | UI shell on mock JSON: queue, evidence panel. Agree the JSON shapes with Track D at 8:00 PM (B10 endpoints). |
| P5b | 12:00 – 2:00 AM | Ring view: force graph, toggles for **Bank A only / joined** and **links off / on**, edges coloured by type, evidence on hover |
| P5c | 2:00 – 3:30 AM | FastAPI (`api/main.py`) serving the real parquet/JSON; swap the mocks for real data |
| P5d | 3:30 – 5:30 AM | Attacker panel (sliders over precomputed frames, Recharts), cost panel, case workflow (request → approve by a different user → challenge → reverse → notice) |

**If late by 3:30 AM:** drop React and build the Streamlit + pyvis fallback on the same JSON. Ring view, queue and evidence panel first.

---

## P6. Evaluation (3:30 – 5:30 AM) · serves attacker table

Files: `eval/split.py`, `eval/metrics.py`, `eval/baseline.py`, `eval/attacker_table.py`, `eval/crossbank_table.py`.

1. Test on months 5–6 only. Nothing re-tuned.
2. Metric table (B8.2), with ring-level and account-level rates and Wilson intervals; fewer than 30 in a cell → report a count.
3. Baseline gap at the same alert budget K = 40 per day.
4. Attacker table (B8.3): run `attacker.py` per scenario, rescore, record the ring detection rate. The 50–100 row is a count. Precompute the slider frames for the UI.
5. Cross-bank table (B8.5): A alone, B alone, joined with passports off and on.
6. Money not recovered and time to catch.

**CP5 (5:30 AM).** `results/` holds all tables, and they regenerate from one command. **If late:** keep the attacker rows for plain, split shared, split clean, two banks, multi-exit, slowed and combined; drop the size and held-out rows to counts.

---

## P7. Freeze (5:30 – 6:30 AM)

- From a clean checkout: `make all`. Fix whatever breaks.
- Full 3-minute demo run-through twice, with a timer.
- **Code freeze at 6:30 AM.** After this, only fixes for crashes.

---

## P8. Submission materials (6:30 – 8:30 AM)

- **README**: one-paragraph pitch, how to run (`make all`, `uvicorn`, `npm run dev`), results tables, limitations. Pull from DETAILS.md A1–A3 and C1.
- **PPT, 7 slides** (mandatory order): Problem (A1) · Proposed solution (A2) · Target users (fraud analyst, wrongly held customer) · Technical approach (A5, A7 diagram) · Market & business potential · Scalability & future scope (C2) · If we had more time (cut list items that were cut, plus C2).
- Put real numbers in: ring detection rate by evasion with intervals, the disclosure-curve sentence "we catch X% of rings while sharing Y% of customers", and the baseline gap. If a target was missed, say so.
- **Demo video**: record the 3-minute run (B11 script) as a backup, even if the demo is live.

---

## P9. Submit (8:30 – 9:30 AM)

- Push the repo; if private, grant judges access.
- Deploy link if you have one (optional).
- Fill in the official form with the problem ID **FIN06**, repo link, PPT and video.
- Submit by 9:30 AM. Don't use the last 30 minutes unless something is broken.

---

## Cut list (in this order, only when a checkpoint is missed)

1. Reversal animations (keep the reversal event and the notice to the other bank)
2. Merchant passport (report join false positives without it; "designed, not built")
3. Held-out archetype and evasion (report the familiar rings; say held-out was cut)
4. `sync_timing` link type
5. React UI → Streamlit fallback
6. Halve the dataset to 20,000 accounts

**Never cut:** link edges, the disclosure budget curve, the attacker table, the baseline comparison.
