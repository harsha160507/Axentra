<div align="center">

<h1>Axentra</h1>

<h3>Split the ring. Slow it down. Spread it across banks. Still caught.</h3>

<p>Cross-bank money-mule ring detection where banks share only scrambled tokens, never customer lists.</p>

<p><a href="#results"><b>See the results</b></a></p>

<p>
<img alt="Python 3.13" src="https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white">
<img alt="pandas 3.1" src="https://img.shields.io/badge/pandas-3.1-150458?logo=pandas&logoColor=white">
<img alt="NumPy 2.5" src="https://img.shields.io/badge/NumPy-2.5-013243?logo=numpy&logoColor=white">
<img alt="LightGBM 4.7" src="https://img.shields.io/badge/LightGBM-4.7-2E7D32">
<img alt="scikit-learn 1.10" src="https://img.shields.io/badge/scikit--learn-1.10-F7931E?logo=scikitlearn&logoColor=white">
<img alt="igraph + Leiden" src="https://img.shields.io/badge/igraph%20%2B%20Leiden-1.0%20%2F%200.12-5C6BC0">
<img alt="NetworkX 3.7" src="https://img.shields.io/badge/NetworkX-3.7-4B8BBE">
<img alt="FastAPI 0.168" src="https://img.shields.io/badge/FastAPI-0.168-009688?logo=fastapi&logoColor=white">
<img alt="Streamlit 1.68" src="https://img.shields.io/badge/Streamlit-1.68-FF4B4B?logo=streamlit&logoColor=white">
<img alt="HMAC-SHA256" src="https://img.shields.io/badge/privacy-HMAC--SHA256%20tokens-13233A">
<img alt="pytest 182 tests" src="https://img.shields.io/badge/pytest-182%20tests-0A9EDC?logo=pytest&logoColor=white">
</p>

<img alt="Axentra analyst desk: mule alerts queue with the evidence panel" src="docs/img/alerts.png" width="900">

</div>

**Built with:** Python 3.13 · pandas · NumPy · PyArrow · Faker · PyYAML · LightGBM · scikit-learn · SciPy · statsmodels · NetworkX · python-igraph · leidenalg · matplotlib · FastAPI · Uvicorn · Pydantic · HMAC-SHA256 · vanilla HTML/CSS/JavaScript web desk · Streamlit (fallback UI) · pytest

Hackathon problem FIN06 (FinTech / fraud track). All data in this repo is synthetic.

---

## The problem

Money mules are bank accounts that receive stolen money and pass it on until it is cashed out. A group working together for one operator is a **mule ring**.

- **Rings span banks.** Each bank sees only a fragment of the ring, and that fragment often looks like nothing at all.
- **Operators adapt on purpose.** They split the ring into 2-account pairs that never pay each other, spread it across banks, cash out many ways (QR shops, ATM/branch, crypto, wallets), slow down to days, weeks or months so "in and out within minutes" rules never fire, and pick any size from 3 to 100 accounts.
- **Banks may not share customer lists.** Privacy law and competition rule out simply pooling the data.
- **Honest lookalikes exist.** A restaurant, a payroll account or a wholesaler can look exactly like a ring fragment: many payers in, money passed straight on.

So the task is: detect mule rings across a boundary banks may not dissolve, against an opponent that changes shape on purpose, without freezing honest customers. The user is a bank fraud analyst with hundreds of alerts each morning who must pick the few worth an hour and defend each hold, and the customer held by mistake needs a way back.

## The solution

Two simulated banks run a joint system, neither exposing its customer list:

1. **Shape-free account scoring.** Each bank scores its own accounts on behaviour (pass-through, retained balance, forwarded share, exit diversity, dormancy bursts, history change, peer percentiles at 1 hour / 1 day / 7 days / 30 days). No fixed count, size or time limit. A LightGBM model gives `p_mule`, mapped to bands: clear / monitor / freeze / escalate.
2. **Link edges.** Accounts that never pay each other are linked through traces one operator leaves behind: a common victim, a common cash-out point, a shared phone or device, the same opening cohort (agent, branch, dates), synchronised timing. These rejoin split rings.
3. **Rings grow from seeds.** Starting at flagged accounts, rings grow along money edges and strong links and stop where the evidence stops. Leiden community detection then splits regions into rings. The ring score is normalised, so it does not grow with ring size.
4. **Cross-bank join on HMAC tokens.** Each bank shares only accounts above a score threshold, as keyed tokens. A matching service with no key returns only tokens both banks sent. The **disclosure budget curve** measures rings caught against customers shared.
5. **Merchant passport.** A steady shop's own bank vouches for it; link weights through it are multiplied by 0.4 (never dropped), and the passport is withdrawn when its behaviour changes.
6. **Reasons, not just a score.** Every flag carries 3 to 6 reason codes, each citing transaction IDs, plus the counter-evidence that was checked (business billing, repeat customers, salary, passport).
7. **A way back.** Holds need two people (maker-checker), the customer can challenge, and a reversal is recorded and sent to the other bank.
8. **Adaptive attacker.** Every planted ring is rebuilt under each evasion and rescored, and we report what each evasion costs us.

The synthetic world: 2 banks, 40,000 accounts, about 2.4 million transactions over 6 months, 264 planted rings, plus honest lookalikes.

## What is unique

| Novel part | Why it matters |
|---|---|
| Link edges that rejoin split networks | A ring cut into pairs is rejoined through shared victims, exits, devices, onboarding and timing, and each link says why |
| Size-free and speed-free ring detection | No rule assumes a ring size or speed; rings grow from seeds and the ring score does not grow with size |
| Disclosure budget curve | Privacy as a number: "we catch X% of rings while sharing Y% of customers" |
| Merchant passport as weighted counter-evidence | A way to stop the join from freezing honest shops without becoming a blanket pass |
| What a missed ring costs | Money not recovered and victims still paying, not just precision and recall |
| Evaluation against an adaptive attacker | Answers "you planted the rings yourself": the rings fight back with split, cross-bank, multi-exit and slow-down evasions |

## Screenshots

### Mule alerts

![Mule alerts: queue and evidence panel](docs/img/alerts.png)

The analyst's morning queue for Bank A, ranked by money still reachable in each account's ring (here ring FR0006: 38 accounts across both banks, Rs 1.02 crore still reachable). The right panel explains the flag: own-bank score, score with the other bank, the reason codes with their measured values, and the counter-evidence that was checked and not seen. Accounts appear only as tokens.

### Ring view: links off vs links on

![Ring FR0077, money edges only](docs/img/ring_links_off.png)

With money edges only, ring FR0077 looks like 6 unrelated pairs and one lone account: no money crosses between them, so each looks like a small, harmless alert.

![Ring FR0077 with link edges](docs/img/ring_links_on.png)

Switch link edges on and the same 13 accounts become one ring, joined by 96 link edges (same cash-out point, opened together, same phone or device). Each link type lists its evidence, for example "Both paid out at ATM0075".

### Attacker test

![Attacker test](docs/img/attacker.png)

Every planted ring rebuilt under each evasion an operator would try, then scored by the same model. Bars show the share of rings caught with 95% intervals; the panels on the right let the analyst slide through speed (normal, days, weeks, months) and ring size.

### Privacy and results

![Privacy and results: disclosure curve](docs/img/privacy.png)

The disclosure budget curve: rings caught against the share of customers disclosed to the other bank. The strict rule we ship (blue) stays at 95.6% from 4.7% disclosed with 0 honest accounts added; the loose rule (red) gains a few points but freezes up to 2,426 honest accounts. Below it, the bank-alone vs joined table and the test-month metric table, missed targets included.

### Cases

![Cases](docs/img/cases.png)

The hold workflow: the analyst who requests a hold cannot approve it, a customer can challenge, and a reversal sends a notice to the other bank and rescores the ring without the account. The "Cost of being wrong" panel shows how many honest accounts each join rule would freeze.

## System architecture

![System architecture](docs/img/architecture.png)

The analyst UI shipped as a no-build web desk (`ui_web/`, plain HTML/CSS/JavaScript served by FastAPI at `/app/`) with a Streamlit fallback (`ui_fallback/`); the React UI shown in the diagram was cut.

## How it works

1. **Synthetic world and attacker** (`gen/`). The generator builds two banks, 40,000 accounts, about 2.4M transactions over 6 months, 264 planted rings (sizes 3 to 100, half the mules "rented" older accounts, half fresh) and honest lookalikes (restaurants, payroll, wholesalers, households, device sharing). The attacker module rebuilds any ring under an evasion: split into pairs, spread over two banks, cash out many ways, slow down, resize. Months 1-4 train, months 5-6 (May-June) test.
2. **Per-bank features, scores and reasons** (`core/features.py`, `core/score.py`, `core/reasons.py`). Each bank computes behaviour features at four windows with peer percentiles and no lookahead. LightGBM gives `p_mule` and a band. Every freeze+ account gets 3 to 6 reason codes citing its own transaction IDs, plus counter-evidence checks.
3. **Link edges** (`core/links.py`). Among candidate accounts, inverted indexes find common source (victim), common exit, shared fingerprint, opening cohort and synchronised timing. Each link carries its evidence and a strength; a pair is a strong link at 0.55.
4. **HMAC tokens and the disclosure threshold** (`xbank/tokens.py`, `xbank/join.py`). Each bank shares only its own accounts scoring at or above the threshold (operating point 0.9), as HMAC-SHA256 tokens under a join key both banks hold, with band, reason-code names and tokenised evidence references. Counterparty tokens on cross-bank payments carry no fields.
5. **Matching service and passports** (`xbank/join.py`, `xbank/passport.py`). The matching service holds no key; it only returns tokens both banks sent and rejects any other field. Each bank issues passports for its own steady merchants (555 of 1,200 at 1 May, 41 withdrawn by 30 June).
6. **Joined rescoring, seed growth and Leiden rings** (`xbank/join.py`, `core/rings.py`). Accounts are rescored with cross-bank evidence. Rings grow from seeds along money edges and strong links and stop at clear, steady, passport or payroll accounts; Leiden splits regions into rings; each ring gets a size-free score.
7. **Evaluation** (`eval/`). Metric table on the test months with Wilson intervals, a baseline at the same alert budget, the cross-bank table and the attacker table (every evasion rescored with the saved model).
8. **API and analyst desk** (`api/`, `ui_web/`). FastAPI serves the queue, accounts, rings (links on/off, alone/joined), results and cases. The desk shows alerts with evidence, ring views, attacker and privacy results. A hold needs a second analyst to approve (same user gets 409), the customer can challenge, and a reversal files a notice to the other bank and rescores the ring.

## Results

All numbers below are on **synthetic data**, test months May-June. The model and thresholds were fixed on months 1-4; one counting rule (the **hold rule**, below) was added after the first evaluation had been seen, and both sets of numbers are shown.

**Headline: we catch 95.6% of rings while sharing 4.7% of customers** (share threshold 0.9, 0 honest accounts added to freeze+ by the join). The disclosure curve and the cross-bank and attacker tables count a ring as caught when a member reaches freeze on any day; under the stricter hold rule of the metric table, ring detection is 89.3%.

### Metric table

| Metric | Value | 95% interval | Target | Met |
|---|---|---|---|---|
With the hold rule (a band counts only after 3 consecutive daily scoring dates at it, and freeze or above only inside a found ring with ring score >= 0.60; other flags stay monitor alerts):

| Metric | Value | 95% interval | Target | Met | First evaluation (any single day) |
|---|---|---|---|---|---|
| Ring detection rate | 89.3% (225/252) | 84.9%-92.5% | >= 70% | Yes | 95.6% |
| Account recall | 75.7% | 73.8%-77.4% | >= 70% | Yes | 89.9% |
| Baseline gap (rings, same alert budget) | +17.9 points | | > 0 | Yes | +17.9 points |
| Precision at freeze | 96.7% | 95.7%-97.4% | >= 85% | Yes | 73.6% (No) |
| False positive rate | 2.6% | 2.4%-2.7% | <= 1% | **No** | 5.4% (No) |
| Genuine customers touched per 10k | 15 | | <= 20 | Yes | 190 (No) |
| Time to catch (65 rings started May-June) | 122.5 h | | reported | | 20.1 h |
| Money not recovered | Rs 32.3 lakh per 1,000 accounts | | reported | | Rs 30.0 lakh |
| Victims still paying | 108 | | reported | | 46 |
| Analyst hours saved | 262 h | | reported | | 317.6 h |

- **Baseline:** at the same budget of 40 new alerts a day for 61 days, we reach 240 of 252 active rings, a logistic-regression baseline 195 (+17.9 points); alert precision 0.748 vs 0.380.
- **Hold rule, stated plainly:** under the first evaluation an account counted as actioned if it reached freeze on any one of 61 daily dates, and 718 honest accounts did so at least once, so precision (73.6%), false positive rate (5.4%) and genuine customers touched (190 per 10k) all missed. After seeing that, we added one rule on principle, "a hold needs evidence that lasts and a ring" (3 days, ring score at the freeze cut), without sweeping its settings to the targets. It meets precision and genuine-touched; the price is lower recall (75.7%) and ring detection (89.3%), slower catches (122.5 h median) and more victims still paying (108).
- **Still missed:** false positive rate 2.6% vs 1%. It counts the monitor watchlist (score >= 0.30), which the hold rule does not gate; only a ~14-day monitor hold reached 1%, and choosing that would be fitting to the target.

### Attacker table (adaptive attacker)

Every planted ring rebuilt under each evasion and scored with the same model on 16 dates. `plain` is the no-evasion reference for the other rows, not the headline.

| Scenario | Rings caught [95% Wilson] | Precision | Median hours to catch |
|---|---|---|---|
| plain (reference) | 98.8% [96.6-99.6] (249/252) | 0.819 | 65 |
| split into pairs, shared traces | 98.6% [95.9-99.5] (209/212) | 0.829 | 60 |
| split into pairs, nothing shared (held out) | 97.6% [94.6-99.0] (207/212) | 0.732 | 64 |
| spread over two banks | 98.6% [95.9-99.5] (209/212) | 0.818 | 65 |
| cash out many ways | 98.8% [96.6-99.6] (249/252) | 0.820 | 79 |
| slowed to days | 97.2% [94.4-98.6] (245/252) | 0.810 | 210 |
| slowed to weeks | 92.5% [88.5-95.1] (233/252) | 0.798 | 410 |
| **slowed to months** | **86.5% [81.7-90.2] (218/252)** | 0.736 | 351 |
| size 3-5 | 98.4% [94.3-99.6] (122/124) | 0.819 | 71 |
| size 6-20 | 99.2% [95.6-99.9] (124/125) | 0.819 | 58 |
| size 50-100 | 3 of 3 (count) | 0.819 | |
| held-out trading-wash rings | 100.0% [88.6-100.0] (30/30) | 0.819 | 110 |
| all evasions at once | 93.9% [89.8-96.4] (199/212) | 0.809 | 262 |
| merchant hubs put at freeze+ (lower is better) | 0.0% [0.0-1.3] (0/300) | | |

Slowing down to months is the costliest evasion: detection drops to 86.5% and catching takes far longer.

### Cross-bank table

| View | Ring detection | 95% interval | Precision | Honest accounts added | % of customers disclosed |
|---|---|---|---|---|---|
| Bank A alone | 97.4% (187/192) | 94.0%-98.9% | 0.716 | 0 | 0.0 |
| Bank B alone | 93.5% (144/154) | 88.5%-96.4% | 0.761 | 0 | 0.0 |
| Joined, passports off | 95.6% (241/252) | 92.3%-97.5% | 0.736 | 0 | 4.7 |
| Joined, passports on | 95.6% (241/252) | 92.3%-97.5% | 0.736 | 0 | 4.7 |

The strict disclosure curve is flat at 95.6% from 4.7% to 19.5% of customers disclosed, with 0-5 honest accounts added. A loose rule (every cross-bank trace counts) reaches 98.0% of rings at 10.4% disclosed but freezes 1,230 extra honest accounts, which is why we ship the strict one. The join reaches the same rings as both banks' own scores combined; what it adds is the cross-bank evidence and the whole-ring view.

## Tech stack

| Technology | Used for | Why we chose it |
|---|---|---|
| Python 3.13 | Whole pipeline and API | One language for data, models, graphs and the service; 3.13 has Windows wheels for LightGBM, igraph and leidenalg |
| pandas, NumPy, PyArrow | Features over ~2.4M transactions and ~3M feature rows, parquet storage | Vectorised windows and peer percentiles run in minutes; parquet is fast and typed |
| Faker, PyYAML | Synthetic accounts, names, devices; generator config | Realistic synthetic data with one seed and one config file, fully reproducible |
| LightGBM | Account scoring (`p_mule`) | Fast, strong on tabular data, deterministic mode, handles mixed feature scales |
| scikit-learn | Logistic-regression baseline, AUC | Standard, simple baseline to compare against at the same alert budget |
| SciPy | Sparse matrices for synchronised-timing links | Keeps pairwise timing comparisons within memory |
| statsmodels | Wilson confidence intervals (cross-check) | Honest intervals for small counts in the attacker table |
| NetworkX | Money and link graphs, ring growth | Easy graph traversal for seed growth and evidence |
| python-igraph, leidenalg | Leiden community detection | Leiden gives well-connected communities and is fast on large graphs; better than Louvain |
| HMAC-SHA256 (Python `hmac`) | Cross-bank tokens | Banks can match the same account without revealing it; the matching service holds no key |
| matplotlib | Disclosure curve and result plots | Static figures for the report and slides |
| FastAPI, Uvicorn, Pydantic | Analyst API and static web desk | Typed endpoints, automatic validation, one process serves API and UI |
| HTML, CSS, vanilla JavaScript | Analyst web desk (`ui_web/`) | No build step, nothing to install, loads from the API at `/app/` |
| Streamlit | Fallback UI (`ui_fallback/`) | Backup demo path in pure Python if the web desk fails |
| pytest, httpx | Phase-gated acceptance tests, API tests | Tests written before code per phase; markers run each phase fast |

## Limitations

- **Synthetic data only.** The banks, customers, rings and lookalikes are generated; results show the method works on a world we built, not on real bank data.
- **Missed target and a late rule.** The false positive rate (2.6% vs 1%, monitor watchlist) still misses. Precision and genuine-touched meet their targets only with the hold rule, which was added after the first test-month evaluation; the first-evaluation numbers (73.6%, 5.4%, 190 per 10k) are shown next to them.
- **Fresh mule accounts are young by design**, so account age still helps the model; an ablation with identity features neutralised still caught 98.4% of plain rings.
- **The merchant passport had no measured effect on bands**: passports on and off give identical curves on this data, because the links it down-weights are not the ones that lift any account.
- **The join added no extra rings** under the ring-detection metric (each bank's own scores already reach them); its value here is cross-bank evidence and the whole-ring view.
- **Synchronised-timing links barely fire** (4 of 280,238 links).
- **Some split rings are not rejoined**: a cross-pair link must reach strength 0.55, and victims plus devices together score just under it.
- **Cases live in API memory** and reset when the server restarts; there is no database.
- **One process plays both banks and the matching service** in the demo; the boundary is in the code, not in separate deployments.

## Future scope

| Direction | What it would add |
|---|---|
| Real cryptographic matching (private set intersection) | Banks learn only the overlap of their flagged accounts, not even each other's tokens. HMAC tokens are enough to show the disclosure budget; PSI would make the matching service blind too. |
| More than two banks | A consortium-wide join. The join already takes any number of banks, so this is integration work rather than a new method. |
| Live streaming scores | Scoring as payments arrive instead of daily batches, so a ring is held before the money leaves, not the next morning. |
| Precision and false-positive work | Learned thresholds per customer segment, counting alerts per day instead of "flagged on any one day", and feedback from upheld or reversed holds, aimed at the missed FPR (1%) target and at winning back the recall the hold rule costs. |
| Learned link weights | Fit the link-edge weights and the 0.55 strong-link cut-off from data instead of defaults, and widen the shared-victim window, so the split rings that sit just under the cut-off are rejoined. |
| Bank trust weighting | Weight another bank's signals by how often its holds stood up, once there is enough history to do it fairly (it must not punish banks honest enough to reverse). |
| Rates for 50-100 account rings | A detection rate with an interval for very large rings (four are planted today and reported as counts), which needs a larger generator. |
| Production case desk | A persistent case store with an audit trail, analyst roles and the customer challenge flow wired to real channels, plus separate deployments for each bank and the matching service. |
| Validation on real data | A pilot with partner banks' historical, anonymised data to test the method beyond the synthetic world, and consortium governance for who runs the matching service and holds the key. |

## How to run locally

Requires Python 3.13 (3.14 may lack wheels for lightgbm, igraph or leidenalg on Windows).

```bash
git clone https://github.com/harsha160507/axentra
cd axentra
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

Optional: set a join key. Copy `.env.example` to `.env` and set `AXENTRA_JOIN_KEY` (at least 32 bytes, hex):

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

Without it, a one-off random key is generated for the run (with a notice).

Run the full pipeline (about 25 minutes on a laptop):

```bash
python tasks.py all
```

Or step by step: `python tasks.py data`, `features`, `rings`, `join`, `eval`. `python tasks.py data --small` builds a small sample world. Windows has no `make`; the `Makefile` only wraps `tasks.py`.

Start the API and the analyst desk:

```bash
uvicorn api.main:app
```

Then open http://localhost:8000/app/.

Streamlit fallback UI:

```bash
streamlit run ui_fallback/app.py
```

Tests (fast loop per phase, small world):

```bash
pytest -m "p1 and not full"
pytest -m "p5 and not full"
```

`pytest -m pN` includes the full-data checks (they need the pipeline output in `data/`), and `python tasks.py gate pN` runs a phase gate with all earlier phases.
