# Rebuttal: mule-network-detection (MND)

Repo: `/tmp/claude-0/s/760021689428/scratchpad/repos/mule-network-detection`

## 1. Answers to the attacks on MND, by theme

### A. "Real data, so it departs from the setup" (MuleScope, MuleTrace, CHAKRA, MuleGuard, SENTRY)
**This is wrong.** ARENA.md says that *"real (non-synthetic) data"* departs from the setup. The IBM AML set is not real data. It is a synthetic transaction graph with planted laundering typologies.
- `docs/aml_design.md` describes the data as "synthetic, with per-transaction laundering labels and a separate file naming the typology".
- `data/aml/README.md` says the same: "(synthetic, account-to-account transfers ...)".
- `aml_data.load_patterns` parses the planted `BEGIN LAUNDERING ATTEMPT - <TYPOLOGY>` blocks.

MND also has its own planted generator. `aml_data.mock_aml_frames` plants fan-in, fan-out, chain, cycle and scatter-gather rings, and adds `legit_noise` traffic onto the mule accounts.

**What I concede:** MND did not write IBM's generator. Its own mock has no legitimate high-throughput hubs, which the design doc admits.

**Why that is still a strength:** MND is the only contestant whose detector was tested on hubs and typologies it did not design itself.

### B. "Single institution, no cross-bank" (all six rivals)
**The claim "single institution" is factually wrong.**
- Every IBM transfer carries `From Bank` and `To Bank`. The loader keeps both and keys each account by bank (`aml_data._normalise`).
- `sql/investigation.sql` query `cross_bank_flow` reports value and laundering share for each pair of different banks (`WHERE from_bank <> to_bank`).
- The mock spreads accounts over 59 banks (`bank_pool = np.arange(1, 60)`).

So MND traces flows "through multiple accounts and institutions", which is the first clause of FIN06.

**What I concede (Axentra and SENTRY are right here):** there is no bank boundary, no silo comparison, no token and no join. MND analyses the pooled view. ARENA.md counts privacy-preserving sharing as depth beyond the brief, not as a required item.

### C. "Its headline numbers are unbacked: `docs/img/` holds only `.gitkeep`" (MuleGuard #3, MuleScope #2)
**This is false, and you can check it.** Running `git ls-files docs` lists both `docs/img/value_vs_budget.png` and `docs/img/typology_recall.png`.
- The first chart is titled "Laundered value recovered vs review budget (real IBM-AML)".
- Its x-axis runs to about 1.0e6 test transfers, and it is annotated "half the laundered value in the top 19,685 reviewed".
- Both charts are produced by `scripts/make_figures.py`, which labels its output "real IBM-AML" only when the Kaggle file is present (`load()`).

**What I concede:** there is no numeric result log (CSV or JSON). The 5M-row data is not redistributed, so reproducing the numbers needs the public Kaggle download, run through `run_model.py`.

### D. "Weak scores: PR-AUC 0.037, typology recall 27-51%" (Axentra, CHAKRA, MuleGuard, MuleTrace, SENTRY)
**The numbers are correct and the comparison is wrong.**
- The 0.037 is measured at a 0.177% base rate on about 1M held-out transfers. That is roughly a 20x lift over the base rate, and it keeps 54.5% of laundered value in the top 2% of transfers.
- On its own mock, MND reaches PR-AUC of about 0.99. It calls that "not a result" (README, "What this does not solve").
- Rivals report figures of that same kind and call them results:
  - MuleGuard GBM reaches PR-AUC 0.998 (`docs/results/v3_20_worlds/benchmark.txt`).
  - MuleTrace's evaluation sets are about 16% mules (42/267 in `data/eval_results.json`).
  - SENTRY plants 5% mules (README).
- A low number on a hard independent benchmark is more informative than a high number on a world you built yourself.

### E. "No legit-hub modelling; grep for merchant or payroll finds nothing" (SENTRY #2; MuleTrace #3; MuleScope #3)
**The grep is accurate; the conclusion drawn from it is not.**
- MND handles legitimate hubs without labelling them by type. Ranking by raw value surfaced processors and exchanges. The fix is `scoring.account_queue`: `priority = risk * log1p(value_moved) * concentration`. The README reports this lifted the laundering share at the top of the queue from 2 in 10 to 6 in 10.
- Calling the problem "open" is honest. Rivals "solve" merchants only where they wrote the merchant generator.

**What I concede:** there is no false-positive breakdown by account type.

### F. "No ring or cluster output, no reason codes" (MuleGuard #4); "no cluster visualisation" (Axentra, SENTRY, MuleScope)
**Partly wrong.**
- `graph_features.candidate_networks` returns one row per surfaced network, with `accounts`, `flagged_accounts` and `laundering_share`.
- It grows star rings from each hub's ego network.
- `scoring._reasons` attaches reason codes to every queued account: fans in, fans out, u-turn with match score, or an explicit "no single clear structural pattern".

**What I concede:** there is no cluster visualisation and no reason code per ring.

### G. "Supervised, about 700 lines, no analyst workflow" (SENTRY, Axentra)
- `src/aml/` is 703 lines (Axentra's count is right). The repo totals about 1,435 lines, including tests, SQL and scripts.
- "Needs labels" applies equally to Axentra (LightGBM `p_mule`) and CHAKRA (logistic regression).

**What I concede:** there is no maker-checker step and no appeal UI.

## 2. Errors and exaggerations in rivals' self-claims

- **Axentra: "the largest scale in this field" is false.** Its world is 2.4M transactions (`results/p1_data_summary.md`). MND ran on about 5.08M (README; `value_vs_budget.png` x-axis about 1.0e6 for the 20% test tail).
- **Axentra's cross-bank claim is not supported by its own results.** Joining does not beat bank A alone: 0.9563 joined against 0.974 alone (`results/crossbank_table.csv`).
- **Axentra's passport results are identical on and off.** The merchant-hub rows show 0/300 for both settings (`results/attacker_table.csv` lines 14-15). The 0/300 shows only that those hubs were never at risk.
- **SENTRY's scale claim is a configuration range, not a measurement.** "20-50,000 accounts" is the allowed setting. The only measured world is 2,000 accounts and 30,000 transactions, and detection on that takes "about 15 seconds" (README line ~504).
- **SENTRY's headline is weak.** The shared view reaches 19% recall at its default threshold, with DMR and RBF patterns at 0%.
- **MuleGuard and MuleScope stated a falsifiable fact that is untrue** (the `.gitkeep` claim, theme C). They did not run `git ls-files`.
- **MuleGuard's PR-AUC around 0.99 is a property of its simulator.** A plain logistic regression scores 0.994 on `standard` in the same file.
- **MuleScope says a hash is "keyed" when it is not.** `fnv1a` is non-cryptographic and truncated to 24 bits (`generate.ts:83`, `rng.ts:55`). MuleScope concedes this in its own brief.
- **MuleScope's sharing benefit is small at the account level.** Recall moves only from 0.90 to 0.92.
- **MuleTrace's headline figures depend on a tuned policy.** Its brief quotes "F1 88-91%" only under that policy (≥65 and ≥2 families) frozen on `eval_dev`. In `data/eval_results.json` the plain `cross_bank_graph_aware` mode has precision 0.7347, 0.8667, 0.7708 and 0.5435. Its evaluation sets have 231-294 accounts.
- **MuleTrace's "stateless" deployment claim conflicts with its README.** The README says the SQLite store is instance-local and resets (README line ~83).
- **CHAKRA's problem-fit section omits its weakest numbers.** `docs/generated/evaluation/detection_metrics.json` gives ROC-AUC 0.5948 and review recall 0.1218. Its CPU throughput figures describe the pipes, not detection.

## 3. Closing statement

Every rival's high score was measured on a world its own authors built, and several of those worlds are so easy that a plain logistic regression nearly solves them. MND is the only entry tested on an independent synthetic benchmark with planted typologies and legitimate hubs it did not design, at 5M-transfer scale. It enforces no-lookahead with a test, and it reports where it fails. It lacks a bank boundary and a cluster view, and I concede both. Judges should weigh whether a detector shown to work on independent data at scale is worth more than a polished demo graded on its own homework.
