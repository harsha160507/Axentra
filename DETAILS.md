# FIN06 Cross-Bank Mule Network Detection

HACKDAY 2.0 · project details and build spec · derived from solution draft v5 · 19 December 2026

**How to read this file.** Part A explains the project: the problem, the proposed solution, what is novel, two walkthroughs (one plain, one technical), the tech stack and the architecture. Part B is the build spec with every number and rule the code needs. Part C, at the end, lists limitations and future work. Where v5 left a value open, Part B gives a default marked `(default, tune)`.

---

# Part A: The project

## A1. The problem

Criminals who steal money online need somewhere to put it. They use **money mules**: bank accounts, often rented from or opened in the name of ordinary people, that receive stolen money and quickly pass it on until it is cashed out. A group of mule accounts working together is a **mule ring**.

A ring does not sit inside one bank. Money from victims enters through several accounts, hops between them, and leaves through other accounts, shops' QR codes, cash machines and crypto exchanges, often at other banks. Each bank sees only a fragment. A restaurant, a salary account and a wholesale supplier can all look exactly like that fragment, so a bank that freezes on fragments hurts honest customers, and a bank that waits lets the money go.

Banks are not allowed to simply hand each other their customer lists to see the whole picture. And the people running rings adapt to whatever is watching them:

- **They split the ring** into small networks of two accounts that never pay each other, or spread it across banks so each bank sees two quiet accounts.
- **They cash out many ways**: QR payments, ATM and branch withdrawals, crypto, wallets, instead of one collector account.
- **They slow down**, forwarding money over days or weeks so "money in, money out within minutes" rules never fire.
- **They use any number of accounts**, from 3 to 100, so rules that assume a ring size miss them.

So the problem is: **detect mule rings across a boundary the banks may not dissolve, against an opponent who changes shape on purpose, without freezing honest customers.**

**Who uses it.** A fraud analyst in a bank's risk team. She opens a queue of about four hundred alerts each morning and can't work them all. She needs to know which three deserve an hour, and a reason she can defend to her fraud cell after she holds an account. The second person in the story is the customer whose account was held by mistake, and the reversal path exists because of her.

## A2. The proposed solution

A system that two banks run together, without either one exposing its customer list, that:

1. **Scores every account on behaviour that holds whatever the ring's shape.** Does the money stay in the account or pass straight through? Does it leave by many unrelated exits? Has the account suddenly changed character? Is it out of line with similar accounts? No rule uses a fixed count, size or time limit.
2. **Connects accounts that never pay each other** through the traces one operator leaves: the same victims, the same cash-out points, the same phone or device, accounts opened together, or money moving in lockstep. These are **link edges**, and they rejoin split rings.
3. **Grows rings outward from suspicious accounts** by following money and strong links, and stops where the evidence stops. A 3-account ring and a 100-account ring come out of the same procedure.
4. **Joins the two banks on scrambled tokens**, not names or account numbers, and shares only what is needed. The **disclosure budget** curve shows how many rings are caught for how many customers shared.
5. **Protects honest merchants** with a **merchant passport**: a busy, steady shop's own bank vouches for it, so its traffic doesn't glue unrelated customers into a fake ring.
6. **Gives the analyst reasons, not just a score**: every flag carries 3 to 6 reason codes, each pointing at the actual transactions, plus the counter-evidence that was checked.
7. **Builds in the way back**: a second reviewer must approve every hold, the customer can challenge, a reversal is recorded and sent to the other bank.
8. **Proves itself against an attacker**: a script replays the planted rings using all four evasions above and reports how much detection each one costs.

Everything runs on synthetic data: two simulated banks, 40,000 accounts, about 2.4 million transactions over six months, 264 planted rings.

## A3. What is novel

The measured metrics, reason codes, time-based test split and reversal path are rigour that any serious team will attempt. The new parts are:

| Novel part | Why it matters |
|---|---|
| **Link edges that rejoin split networks** | A ring cut into pairs that never pay each other is still rejoined through shared victims, exits, devices, onboarding and timing, and each link says why it exists |
| **Size-free and speed-free ring detection** | No rule assumes how many accounts a ring has or how fast it moves; rings grow from seeds and the ring score does not grow with size |
| **Disclosure budget curve** | Privacy as a measured number: "we catch X% of rings while sharing Y% of customers" |
| **Merchant passport as weighted counter-evidence** | Fixes the false positives a cross-bank join creates, without letting a passport become a blanket pass |
| **What a missed ring costs** | Reports money not recovered and victims still paying, not just precision and recall |
| **Evaluation against an adaptive attacker** | The answer to "you planted the rings yourself": the rings fight back with the four evasions, and the table shows the cost of each |

One-line pitch: **a mule operator who splits the ring, slows it down, cashes out several ways and picks any ring size from 3 to 100 is still caught, across two banks joined without either exposing its customer list, and we measure what each evasion costs us.**

## A4. Walkthrough without jargon

Imagine two banks, Bank A and Bank B.

1. **We make a pretend world.** A program creates 40,000 fake customers split across the two banks and six months of fake payments: salaries, rent, shopping, family transfers, busy restaurants. Hidden in it are 264 groups of criminals' accounts moving stolen money. We know exactly which accounts are criminal, so we can mark our own homework.
2. **We look at each account's habits.** For every account we ask simple questions. Does money that comes in leave again almost straight away? Does the account keep almost nothing? Does it send money to cash machines and crypto more than similar people do? Did it wake up after months of silence? We ask these questions over an hour, a day, a week and a month, so going slowly doesn't help the criminal hide.
3. **We give each account a risk level**: clear, watch, freeze or escalate. Each level only allows certain actions.
4. **We look for hidden connections.** Two accounts that never paid each other may still have been paid by the same victim, used the same phone, cashed out at the same machine, or been opened the same week at the same branch. We draw a line between them and write down why.
5. **We grow groups.** Starting from a risky account, we follow money and strong hidden connections outward, adding accounts that also look risky, and stop when we reach clearly normal accounts. Whatever size the group is, the same steps find it.
6. **The two banks compare notes without revealing customers.** Each bank turns account numbers into scrambled codes that only match if they're the same account. They share codes only for accounts that already look risky, plus accounts that already paid each other across banks. A group that looked harmless inside each bank becomes visible once both halves are joined.
7. **We protect honest busy shops.** A shop with months of normal, repeat customers gets a "known business" badge from its own bank, so it doesn't make its customers look connected. The badge is taken away if the shop starts behaving oddly.
8. **The analyst sees a ranked list**, biggest amount of money still recoverable first. Clicking a case shows the reasons in plain words, the exact payments behind each reason, and the checks that came back clean.
9. **Nobody gets frozen on one person's say-so.** One analyst asks for a hold, a second approves it. If the customer complains and it was a mistake, the hold is reversed, recorded, and the other bank is told.
10. **We test against a cheating criminal.** A program re-runs every criminal group using the tricks: splitting up, slowing down, many cash-out routes, different sizes. We publish how well we still catch them, including where we fail.

## A5. Walkthrough with jargon (and where each tool is used)

1. **Synthetic data generation** — *Python, NumPy, pandas, Faker; output as Parquet via PyArrow.* `gen/generator.py` builds `accounts`, `transactions`, `rings` and `victims` tables from a seeded config: 2 banks, 40k accounts, ~2.4M transactions, legit lookalikes matched to rings on degree, volume and channel mix. `gen/attacker.py` applies evasions (`split_shared`, `split_clean`, `two_banks`, `multi_exit`, `slow`) and the held-out `trading_wash` archetype.
2. **Feature engineering** — *pandas (rolling windows, groupby), NumPy.* `core/features.py` computes multi-scale (1h/1d/7d/30d) behavioural features: pass-through ratio, retained-balance ratio, forwarded share, exit diversity, cash/crypto share, dormancy burst, cohort size, history change. Counts become peer-group percentiles (bank × type × income band × age bucket), so no absolute thresholds exist.
3. **Account scoring** — *LightGBM.* A gradient-boosted classifier trained on months 1–4 outputs `p_mule`; band cut-offs (clear/monitor/freeze/escalate) are frozen on train months. **Reason codes** — *pandas rule engine in `core/reasons.py`* — fire on peer percentiles and cite transaction IDs.
4. **Graph construction** — *NetworkX.* Money edges (aggregated payments) and link edges (`common_source`, `common_exit`, `shared_fingerprint`, `opening_cohort`, `sync_timing`) built from inverted indexes over candidates only; combined link strength `1 − Π(1 − wᵢ)`. Lockstep timing uses NumPy correlation of hourly activity series.
5. **Ring discovery** — *NetworkX BFS for seed growth, python-igraph + leidenalg for community detection.* Seeds at monitor band or above grow along money edges and strong links with a stop rule; Leiden splits candidate regions into rings; ring score is a normalised mix of member score, forwarded share and link strength.
6. **Privacy-preserving join** — *Python `hmac` + `hashlib` (HMAC-SHA256).* Both banks tokenise IDs with a shared key the matching service never holds. `xbank/disclosure.py` sweeps the share threshold to plot the disclosure budget curve (*Matplotlib*). Each account gets `score_alone` and `score_joined`.
7. **Merchant passport** — *`xbank/passport.py`.* Issued by the merchant's own bank on history rules; multiplies link weights through that merchant by 0.4; withdrawn on behaviour change with forward rescoring.
8. **Evaluation** — *scikit-learn (logistic-regression baseline, metrics), statsmodels (Wilson intervals), Matplotlib.* Out-of-time split (train months 1–4, test 5–6), held-out archetype and evasion, ring-level and account-level rates with intervals, baseline compared at the same alert budget K, attacker table and cross-bank table written to `results/`.
9. **Serving** — *FastAPI + Uvicorn, Pydantic models.* Precomputed scores, rings, cases and result tables served over REST; case endpoints enforce maker-checker.
10. **Analyst UI** — *React + Vite, `react-force-graph-2d` for the ring view, Recharts for the attacker and disclosure charts.* Queue, evidence panel, ring view with alone/joined and links on/off toggles, attacker sliders (precomputed frames), cost panel. Fallback if time runs out: *Streamlit + pyvis*.
11. **Orchestration** — *Make.* `make all` regenerates everything from the fixed seed.

## A6. Tech stack and where it is used

| Layer | Technology | Used in | What it does there |
|---|---|---|---|
| Language | Python 3.11 | everything except the UI | one language for data, model, graph, eval, API |
| Data generation | NumPy, pandas, Faker | `gen/generator.py`, `gen/attacker.py` | fake banks, customers, payments, rings and evasions |
| Storage | Parquet via PyArrow | `data/`, `results/` | fast load/save of 2.4M rows; no database needed |
| Features | pandas, NumPy | `core/features.py` | rolling multi-window features, peer percentiles |
| Account model | LightGBM | `core/score.py` | `p_mule` per account, bands |
| Reason codes | pandas rules | `core/reasons.py` | human-readable reasons citing transaction IDs |
| Graph | NetworkX | `core/links.py`, `core/rings.py` | money and link edges, seed growth |
| Communities | python-igraph + leidenalg | `core/rings.py` | Leiden split of candidate regions into rings |
| Privacy | `hmac`, `hashlib` (HMAC-SHA256) | `xbank/tokens.py`, `xbank/join.py` | scrambled cross-bank tokens |
| Baseline and metrics | scikit-learn | `eval/baseline.py`, `eval/metrics.py` | logistic-regression baseline, precision/recall |
| Intervals | statsmodels | `eval/metrics.py` | Wilson 95% intervals |
| Charts (offline) | Matplotlib | `eval/*`, `xbank/disclosure.py` | disclosure curve, attacker chart PNGs for slides |
| API | FastAPI, Uvicorn, Pydantic | `api/main.py` | serves queue, accounts, rings, cases, results |
| UI | React, Vite, react-force-graph-2d, Recharts | `ui/` | analyst screens and the demo |
| UI fallback | Streamlit, pyvis | `ui_fallback/` | only if the React UI runs late |
| Orchestration | Make | `Makefile` | one command regenerates everything |

## A7. System architecture

```mermaid
flowchart LR
  subgraph GEN[Synthetic world]
    G[generator.py] --> D[(accounts / transactions / rings / victims .parquet)]
    ATK[attacker.py] --> D
  end

  subgraph BA[Bank A side]
    FA[features + LightGBM score + reason codes] --> EA[money + link edges]
    EA --> TA[tokenise HMAC]
  end
  subgraph BB[Bank B side]
    FB[features + LightGBM score + reason codes] --> EB[money + link edges]
    EB --> TB[tokenise HMAC]
  end

  D --> FA
  D --> FB

  TA -- tokens within disclosure budget + passports --> M[Matching service: tokens only]
  TB -- tokens within disclosure budget + passports --> M
  M --> J[Joined graph: rescore, seed growth, Leiden rings]

  J --> EV[Evaluation: metrics, attacker table, cross-bank table, disclosure curve]
  J --> API[FastAPI]
  EV --> API
  API --> UI[React analyst UI: queue, evidence, ring view, attacker, cost]
  UI -- hold / approve / challenge / reverse --> API
  API -- reversal notice --> M
```

Plain-text version:

```
generator + attacker ──► parquet tables
        │
        ├─► Bank A: features → score → reasons → edges → tokens ─┐
        └─► Bank B: features → score → reasons → edges → tokens ─┤ (disclosure budget, passports)
                                                                  ▼
                                         matching service (tokens only)
                                                                  ▼
                                joined graph → rescore → seed growth → Leiden rings
                                       │                                  │
                                       ▼                                  ▼
                              evaluation tables                FastAPI ◄──► React UI
                                                       (queue, evidence, ring view, cases)
```

**Repo layout**

```
fin06/
  gen/            generator.py, attacker.py, config.yaml
  data/           generated parquet (git-ignored) + small committed sample
  core/           features.py, links.py, rings.py, score.py, reasons.py
  xbank/          tokens.py, join.py, disclosure.py, passport.py
  eval/           split.py, metrics.py, baseline.py, attacker_table.py, crossbank_table.py
  api/            main.py
  ui/             React app
  results/        tables (CSV/JSON) and figures (PNG), regenerated by one command
  Makefile        make data / features / rings / eval / demo / all
```

---

# Part B: Build spec

## B1. Synthetic world

### B1.1 Scale

| Quantity | Value |
|---|---|
| Banks | 2: **Bank A** 24,000 accounts, **Bank B** 16,000 accounts |
| Accounts | 40,000 total |
| Period | 6 months (month 1 to month 6), timestamps to the second |
| Transactions | **about 10 per account per month → about 2.4M transactions** (added; v5 did not state volume) |
| Planted rings | 264: 130 of size 3–5, 130 of size 6–20, 4 of size 50–100 |
| Mule accounts | about 520 + 1,560 + 300 = about 2,380 |
| Legitimate accounts | about 37,600 |
| Merchants (QR) | 1,200 legitimate + 40 colluding/fake |
| Exits | ATM locations 300, crypto exchanges 6 (each with many deposit references), wallets 4 |
| Seed | fixed in `config.yaml`; every run reproducible |

Real-looking volume: most legit accounts 3–15 txns/month, merchants and payroll many more. Keep the 10/account/month average.

### B1.2 Tables (parquet)

**accounts**
| column | type | notes |
|---|---|---|
| account_id | str | raw ID, never leaves its bank |
| bank | A / B | |
| open_date | date | can predate month 1 (up to 5 years) |
| branch_id, onboarding_agent_id | str | for opening-cohort links |
| type | individual / business / merchant | |
| income_band | 1–5 | for peer groups |
| kyc_verified | bool | |
| device_ids, ip_prefixes, phone_hash, email_pattern | list/str | for fingerprint links; innocent sharing is planted too |
| is_mule | bool | ground truth, never a feature |
| ring_id | str or null | ground truth |
| archetype | str | ground truth label (B1.3) |

**transactions**
| column | type | notes |
|---|---|---|
| txn_id | str | cited by reason codes |
| ts | datetime | |
| src_account, dst_account | str | dst may be at the other bank |
| src_bank, dst_bank | A / B / external | |
| amount | float, INR | |
| channel | UPI / IMPS / NEFT / QR / ATM / CRYPTO / WALLET / CARD | |
| exit_type | null / bank_transfer / merchant_qr / cash / crypto / wallet | set for outflows |
| exit_ref | str | merchant_id, ATM location, exchange deposit reference, wallet ID |
| device_id, ip_prefix | str | |

**rings** (ground truth): ring_id, size, archetype, evasions (list), first_inflow_ts, month_introduced, held_out (bool).

**victims**: victim_id, ring_id, payment schedule (needed for "money not recovered" and "victims still paying").

### B1.3 Legit lookalikes (must exist, each at least 300 accounts or 30 entities)

payroll employers, household expense sharing, restaurants and shops (QR merchants with repeat customers), a dense merchant clique, payment aggregators (connect unrelated merchants across banks), innocent device sharing (families, shared phones), slow savers (monthly in, monthly out), small businesses paying suppliers.

**Matching rule (from v5):** rings and lookalikes are matched on degree, volume and channel mix, so only relational and behavioural signals separate them. Check it: the baseline (B8.4) must not score near-perfect. If it does, the generator is too easy; fix the generator, not the model.

### B1.4 Ring archetypes and evasions

Base patterns: chain, hub-and-spoke (collector), fan-out (smurfing), circular. Victims pay in; money exits through one or more exit types.

Evasions (each ring gets zero or more; the attacker in B8.3 applies them systematically):

| Evasion | Generator behaviour | Constraint |
|---|---|---|
| `split_shared` | Ring is cut into networks of two accounts that never pay each other, but share victims, exits, devices, onboarding or lockstep timing (at least 2 of 5) | **Ring size ≥ 4** (added) |
| `split_clean` | Same cut, but each network gets its own victims, exits, devices, onboarding and schedule | **Ring size ≥ 4** (added). Held out: first appears in month 5 |
| `two_banks` | Members placed two at each bank (or as evenly as possible) | **Ring size ≥ 4** (added) |
| `multi_exit` | Outflow spread over QR, cash and crypto (and wallet) | any size |
| `slow` | Forwarding delay drawn from days / weeks / months (three levels) | any size |
| `trading_wash` | Money passes through a real-looking trading business with supplier payments and stock purchases between in and out | **Held-out archetype**, months 5–6 only |

**Fix to v5:** the split and two-bank scenarios can't apply to 3-account rings. They apply to rings of 4 or more. With 130 rings of 6–20, plus the 4–5 rings in the small bucket, every cell stays above 30 rings.

### B1.5 Time split

- Train / tune: months 1–4. Test: months 5–6. **Nothing is tuned on months 5–6**: features, weights, thresholds, band cut-offs.
- Held out of training entirely: `trading_wash` archetype and `split_clean` evasion. Report them in separate rows.
- For "change from own history", months 1–2 of each account are its baseline, plus a synthetic pre-period summary (average monthly in/out over the prior 6 months) stored on the account.

---

## B2. Features (per account, per scoring date)

Every feature is computed at four windows: **1h, 1d, 7d, 30d** (pass-through also at 90d using the pre-period). The account's score uses the strongest window. **No feature uses an absolute count threshold**: every count is converted to a percentile within the account's peer group.

Peer group = (bank, type, income_band, age bucket: <90d, 90d–1y, 1–3y, 3y+).

| Group | Feature | Definition |
|---|---|---|
| Flow balance | `pass_through_w` | outflow_w / inflow_w (capped at 1.5) |
| | `retained_ratio` | mean daily balance / monthly throughput |
| | `inflow_sources_pct` | distinct inflow counterparties in window, as a peer percentile |
| | `forwarded_share_w` | share of inflow that left by any exit type within window |
| Timing | `velocity_pct_w` | throughput in window as peer percentile |
| | `dormancy_burst` | days idle before burst, and burst volume / own baseline |
| | `sync_score` | max correlation of this account's hourly in/out series with any other account it has no money edge to (computed only for candidates, B3) |
| Exits | `exit_diversity` | number of distinct exit types used, as peer percentile |
| | `cash_crypto_share` | share of outflow to cash + crypto |
| | `nonretail_merchant_share` | share of outflow to merchants with no repeat retail pattern |
| Lifecycle | `account_age_days` | |
| | `cohort_size_pct` | accounts opened within ±14 days at same branch or agent, as percentile |
| | `history_change` | current 30d throughput / own baseline throughput |
| Identity | `shared_fp_undeclared` | number of other accounts sharing device / IP prefix / phone / email pattern with no declared relationship, as percentile |
| Cross-bank | `xbank_ring_neighbours` | share of linked accounts (money or link edge) at the other bank, via tokens |
| Counter-evidence | `steady_history`, `repeat_counterparty_share`, `business_like_flows`, `payroll_regular`, `passport_weight` | lower the score |

Store as `features.parquet` keyed by (account_id, scoring_date). Scoring date = daily in test months.

---

## B3. Edges

### B3.1 Money edges

A → B for each payment, aggregated per (A, B): total amount, count, first and last ts, median delay between A's inflow and this outflow. Cross-bank money edges are stored at both banks under the counterparty's **token** (B5).

### B3.2 Link edges (the spine)

Undirected edge between accounts with **no money edge between them**. Each link edge stores `type`, `weight`, and `evidence` (IDs that prove it).

| Link type | Fires when | Default weight `(default, tune)` | Evidence stored |
|---|---|---|---|
| `common_source` | both received from the same victim or the same upstream account within 7d | 0.35 | victim / source IDs, txn IDs |
| `common_exit` | both paid the same merchant QR, the same ATM location within 24h, or the same crypto deposit reference | 0.35 (0.15 if exit is a passport merchant, B6) | exit_ref, txn IDs |
| `shared_fingerprint` | same device / IP prefix / phone / email pattern, no declared relationship | 0.30 | device/IP IDs |
| `opening_cohort` | opened within 14 days at the same branch or through the same agent | 0.15 | open dates, branch/agent |
| `sync_timing` | correlation of hourly activity ≥ 0.8 over ≥ 7 active days | 0.25 | the two series |

Combined link strength between two accounts = `1 − Π(1 − w_i)` over the link types present. **Strong link** = combined ≥ 0.55 (two independent mid links). One weak link alone never merges two networks.

To keep this tractable at 40k accounts: compute link edges only among **candidate accounts** (account score ≥ monitor-low, B4) plus their 1-hop money neighbours, and use inverted indexes (by victim, exit_ref, device, branch+week) instead of all pairs.

---

## B4. Account score and bands

- **Model:** LightGBM classifier on the B2 features, trained on months 1–4 labels (`is_mule`). Output `p_mule` in [0, 1].
- **Bands** (cut-offs fixed on months 1–4, then frozen):

| Band | Cut-off `(default, tune)` | Permitted action |
|---|---|---|
| clear | p < 0.30 | none |
| monitor | 0.30 ≤ p < 0.60 | watch list; tokens may cross (B5.2) |
| freeze | 0.60 ≤ p < 0.85 | hold request, needs maker-checker |
| escalate | p ≥ 0.85 | hold + fraud cell referral |

- The freeze cut-off is also checked against the **alert budget K** (B8.4): K = alerts one analyst can work per day `(default 40)`.

### B4.1 Reason codes

Reason codes are **rules evaluated on the account's own data**, separate from the model. Each fired rule cites transaction IDs. Show 3–6 per flag, ordered by strength. Rules use peer percentiles, never fixed counts.

| Code | Fires when | Cites |
|---|---|---|
| `MANY_IN_FEW_OUT` | inflow sources ≥ p95 of peers and outflow counterparties ≤ p25, forwarded_share ≥ 0.8 | inbound txn IDs, outbound txn IDs |
| `PASS_THROUGH` | pass_through ≥ 0.9 at any window and retained_ratio ≤ p5 | the in/out pairs |
| `FAST_FORWARD` | median in→out delay ≤ p5 of peers (at its strongest window) | delays per txn |
| `EXIT_DIVERSITY` | ≥ p95 exit diversity and no business flag | one txn per exit type |
| `CASH_CRYPTO_EXIT` | cash + crypto share ≥ p95 | those txns |
| `COHORT_OPENING` | cohort_size ≥ p99 | open dates, tokens |
| `SHARED_FINGERPRINT` | shared_fp_undeclared ≥ p99 | device/IP IDs |
| `DORMANT_BURST` | idle ≥ 30d then history_change ≥ 10× | burst txns |
| `CROSS_BANK_LINK` | xbank_ring_neighbours > 0 via join | tokens, link evidence |
| `COUNTER_EVIDENCE_CHECKED` | listed always: which counter-evidence rules were checked and whether they fired | billing pattern, repeat counterparties, passport |

---

## B5. Cross-bank join

### B5.1 Tokens

- `token = HMAC-SHA256(K_join, account_id)`, hex, first 32 chars.
- `K_join` is a secret both banks hold; the **matching service never holds it** and only sees tokens. (v5 leaves the scheme open; this is the default.)
- Each bank tokenises the counterparty side of its own cross-bank payments, so a payment A→B names the same token at both banks.
- Raw `account_id`, names, balances never cross. What crosses per token: band, reason codes (names only), link evidence refs, passport claim.

### B5.2 Disclosure budget

- Each bank shares tokens for: (a) all accounts at or above a **share threshold** on its own score, plus (b) tokens already present on its cross-bank payments.
- Sweep the share threshold over `[0.9, 0.8, 0.7, 0.6, 0.5, 0.4, 0.3, 0.2, 0.1]` and record, for each: share of customers disclosed, ring detection rate, false positives added.
- Output `results/disclosure_curve.csv` and `disclosure_curve.png`: x = % customers disclosed, y = ring detection rate. Pitch line: "we catch X% of rings while sharing Y% of customers".

### B5.3 Joined scoring

After the join, recompute `xbank_ring_neighbours` and link edges that cross banks, then rescore. Every account has **two scores**: `score_alone` (own bank only) and `score_joined`. The UI shows both.

---

## B6. Merchant passport

| Item | Rule |
|---|---|
| Issued by | the merchant's own bank, for its own merchant accounts |
| Criteria | ≥ 3 months of steady retail activity, repeat-customer share ≥ p50 of merchants, `kyc_verified`, no inbound from accounts in freeze/escalate at either bank |
| Carries | merchant token + claim + issue date; no customer data |
| Honoured by the other bank | without verification, as weighted counter-evidence |
| Effect | multiplies weight of link edges through that merchant by **0.4** `(default, tune)`; never blocks a link; merchant's own counter-evidence feature `passport_weight = 1` |
| Withdrawn when | merchant starts receiving from flagged accounts at either bank, or repeat-customer share drops below p25 |
| On withdrawal | affected links rescored from that point forward; reported scores are not rewritten |

Run the cross-bank table with passports **off** and **on**.

---

## B7. Rings

### B7.1 Seed growth (no size parameter anywhere)

```
seeds = accounts with band ≥ monitor (score_joined)
for each seed not yet in a ring:
    frontier = {seed}; ring = {seed}
    while frontier:
        a = frontier.pop()
        for b in neighbours(a) via money edges (amount share ≥ 5% of a's flow) or strong link edges:
            if b in ring: continue
            if stop(b): continue           # clear band AND (steady_history OR passport merchant OR payroll_regular)
            if score(b) ≥ monitor_low (0.30) or link_strength(a,b) ≥ 0.55:
                ring.add(b); frontier.add(b)
    candidate_regions.append(ring)
```

### B7.2 Leiden split

On the union of candidate regions, build a weighted graph (money edge weight = amount share, link edge weight = combined link strength) and run Leiden (`leidenalg.ModularityVertexPartition`, seed fixed). Each community is a ring candidate. This stops one big blob being called one ring and stops two rings touching through a shared exchange from merging.

### B7.3 Ring score (normalised, does not grow with size)

```
ring_score = 0.5 * mean(member p_mule)
           + 0.3 * forwarded_share(ring)        # share of ring inflow that exited the ring
           + 0.2 * mean(link strength inside ring)
```
Ring band uses the same cut-offs as accounts. Ring stats for the UI: size, banks involved, density, total volume, money still reachable, exit types used, first inflow time.

---

## B8. Evaluation

### B8.1 Units and intervals

- **Ring detection rate**: share of planted rings with at least one member actioned (freeze or escalate). Unit: ring. Wilson 95% over rings.
- **Account-level recall**: share of planted mule accounts actioned. Unit: account. Wilson 95% over accounts.
- Any cell with fewer than 30 of its unit is reported as a **count**, not a rate.
- Reported numbers for planning: 130 rings at 70% → 62–77%; 264 rings at 70% → 64–75%; 520 accounts → 66–74%; 1,560 → 68–72%; 1% FPR on 37,600 → 0.9–1.1%.

### B8.2 Metric table (`results/metrics.csv`), test months only

| Metric | Definition | Target |
|---|---|---|
| Precision, freeze band | actioned accounts that are mules / actioned accounts | ≥ 0.85 |
| Ring detection rate | as 8.1 | ≥ 0.70 |
| Account-level recall | as 8.1 | ≥ 0.70 |
| False positive rate | legit accounts at any band ≥ monitor / legit accounts | ≤ 1% |
| Genuine customers touched | legit accounts at freeze or above per 10,000 | ≤ 20 |
| Time to catch | hours from ring first inflow to first member at freeze; money still reachable then | reported |
| Money not recovered | outflow from missed or late rings, first inflow → end of window, per 1,000 accounts; plus victims still paying | reported |
| Analyst hours saved | (alerts before − alerts after) × minutes per review (default 12) | reported |
| Baseline gap | ours − baseline at same alert budget K | must be positive |

### B8.3 Attacker table (`results/attacker_table.csv`)

`attacker.py` takes the 264 planted rings and re-generates them under each scenario (same victims and amounts, new structure). Every scenario has ≥ 30 eligible rings; split and two-bank scenarios use only rings of size ≥ 4.

| Scenario | Rings used |
|---|---|
| Plain rings | all 264 |
| Split into networks of two, shared traces | size ≥ 4 |
| Split, no shared traces † | size ≥ 4 (measures own-behaviour scoring only, not rejoining) |
| Spread over two banks | size ≥ 4 |
| QR, cash and crypto exits | all |
| Slowed to days / weeks / months | all, three rows |
| Ring size 3–5 / 6–20 | by bucket |
| Ring size 50–100 ‡ | the 4 large rings, **count only** |
| Held-out: trading business | held-out archetype |
| Merchant hub lookalike, passports off / on | lookalike merchants |
| All evasions combined | size ≥ 4 |

Columns: ring detection rate (count + interval), precision, time to catch.

### B8.4 Baseline

Logistic regression on degree, volume and channel-mix features only (counterparty count in/out, total in/out, channel shares). Fit on months 1–4, apply to 5–6. Compare at the **same alert budget K per day** (primary) and at the same freeze threshold (secondary). If the baseline matches, the row fails and we say so.

### B8.5 Cross-bank table (`results/crossbank_table.csv`)

Rows: Bank A alone, Bank B alone, joined (passports off), joined (passports on). Columns: ring detection rate, precision, false positives added by the join, % customers disclosed.

---

## B9. Reversal path (data model)

`cases` table: case_id, account token, band, reason codes, requested_by, approved_by (must differ), state (`flagged → hold_requested → held → challenged → reversed | upheld`), timestamps per state, reversal_reason.

On reversal: rescore the account and its ring without it, send a reversal notice (token + case_id) to the other bank, file it against the flagging bank's record (for audit only; trust weighting is future work).

Dashboard numbers: reversals per 100 flags, median time hold → reversal, analyst minutes per case, queue cost per day.

---

## B10. API (FastAPI, serves precomputed results)

| Endpoint | Returns |
|---|---|
| `GET /queue?bank=A` | alerts ranked by money still reachable: account token, band, score_alone, score_joined, ring_id |
| `GET /account/{id}` | features, reason codes with txn IDs, counter-evidence checked |
| `GET /ring/{ring_id}?view=alone|joined&links=on|off` | nodes and edges for the force graph, with edge type and evidence |
| `POST /case` / `POST /case/{id}/approve` / `POST /case/{id}/challenge` / `POST /case/{id}/reverse` | reversal workflow; approve rejects same user |
| `GET /results/{table}` | metrics, attacker, crossbank, disclosure |
| `GET /attacker/animation` | precomputed frames for the speed and size sliders |

---

## B11. UI screens (all from the demo)

1. **Queue**: ranked by money still reachable; bank switcher.
2. **Evidence panel**: reason codes, each expandable to its transactions; counter-evidence list (the restaurant lookalike left out).
3. **Ring view**: force graph; toggles **Bank A only / joined** and **link edges off / on**; link edges coloured by type, hover shows evidence. The split-ring moment: two pairs per bank, harmless alone, snap into one ring with links on.
4. **Attacker panel**: speed and size sliders playing precomputed frames; chart of detection rate by evasion with intervals.
5. **Cost panel**: false positives added by the join, passports off vs on; one reversal walkthrough.
6. **Results slide**: ring detection rate by evasion, disclosure curve, novelty sentence.

### Demo (3:00)

| Time | Screen |
|---|---|
| 0:00 | Queue, open top case |
| 0:25 | Evidence panel + restaurant counter-evidence |
| 0:55 | Ring view: split ring snaps together with link edges on |
| 1:35 | Attacker panel sliders |
| 2:10 | Cost panel + one reversal |
| 2:40 | Results slide |

Record a backup video of the full run.

---

## B12. Build order and cut list

| Step | Done when | Serves |
|---|---|---|
| 1. Generator + attacker | `make data` writes the tables; baseline is not near-perfect on months 1–4 | all |
| 2. Features + account score + reason codes | `features.parquet`, `scores.parquet`; every flag has 3–6 codes with txn IDs | all |
| 3. Money + link edges, seed growth, Leiden | a split ring rejoined by link edges alone, each edge printing its reason | link edges |
| 4. Tokens, join, disclosure sweep, passport weights | `disclosure_curve.png`; scores alone vs joined | disclosure curve |
| 5. Evaluation | `metrics.csv`, `attacker_table.csv`, `crossbank_table.csv` from one run | attacker table |
| 6. API + UI | the 3-minute demo runs end to end | demo |

**If time runs short, cut in this order:** reversal animations (keep the event and notice) → merchant passport (report join false positives without it; say designed, not built) → held-out archetype and evasion (report familiar rings; say held-out was cut). Never cut: link edges, disclosure curve, attacker table.


---

# Part C: Limitations and future build

## C1. Limitations

| Limitation | What it means | How we report it |
|---|---|---|
| Fully separated networks can't be linked | If each small network has its own victims, exits, devices, onboarding and schedule, no data connects them, for us or anyone. Each is still scored on its own behaviour, so a network moving stolen money is still flagged; only the link between them is lost. | "Split, no shared traces" row in the attacker table |
| Money isn't followed past the exit | Once money is cash or has left a crypto exchange onto a blockchain, the bank's data stops. We catch the account at the exit, which is what a hold needs. | Stated; exit type shown on every case |
| Very slow rings | A ring slowed to months, moving small amounts that fit the account's normal pattern, looks like ordinary saving. Detection falls as the ring slows. | "Slowed to days / weeks / months" rows show where it breaks |
| Passport window | A real business later rented to a ring passes every check when its passport is issued; withdrawal only fires after behaviour changes. The rescore bounds the window but does not close it. | Merchant-hub lookalike row, passports off and on |
| Ring detection rate is generous | It counts a ring as detected if at least one member is actioned. | Account-level recall reported beside it |
| Synthetic data only | Two simulated banks and customers; no real institution. Results describe our generator, which is why the attacker table and held-out cases exist. | Stated on the results slide |
| Tokens are not anonymity | A scrambled token is still personal data to the bank that can map it back. Keyed-token matching is standard; we claim the measurement, not the cryptography. | Stated |
| Legal basis | DPDP Act s.17(1)(c) covers processing for prevention and detection of offences (v5 gives commencement as 13 May 2027; verify before submitting); security safeguards still apply. A real deployment needs a data-sharing agreement and a named fiduciary for the matching service. | Out of scope, stated |
| A flag is not a verdict | Every flag is a candidate with reasons; a human decides, and the reversal path exists because we expect to be wrong. | Reversals per 100 flags on the dashboard |

## C2. Future build

| Item | What it would add | Why it is not in this build |
|---|---|---|
| Bank trust weighting | Weight another bank's signals by how often its holds stood up | Unanswered objections: it punishes banks honest enough to reverse, and small samples swing wildly |
| More than two banks | A consortium-wide join | The join already takes any number of banks, so it's a parameter, but it multiplies integration work without changing the argument |
| A rate for 50–100 account rings | Recall with an interval for large rings | Four large rings are planted to show the method has no size limit, reported as counts; a rate needs a much bigger generator and queue |
| Consortium governance | Who runs the matching service and holds the key | Policy question, not a build question |
| Live streaming scores | Scoring as payments arrive instead of daily batches | Batch is enough to show the method in 24 hours |
| Real cryptographic matching (PSI) | Banks learn only the overlap, not each other's tokens | HMAC tokens are enough to demonstrate the disclosure budget |
| Learned link weights | Fit link weights from data instead of defaults | Defaults are tunable and explainable for the demo |
