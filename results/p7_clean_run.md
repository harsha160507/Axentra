# P7 clean run

`python tasks.py all` from a fresh `git clone` of commit `087bc20` (empty `data/`, no `.env`, so a one-off join key was generated), 20 Dec 2026 08:53-09:18 IST, Python 3.13.2 (`.venv`), Windows 11.

Result: **exit code 0**, every step completed.

| Step | Time |
|---|---|
| data (40,000 accounts, 2,406,016 txns, 264 rings) | 101 s |
| features + score + reasons (3,098,843 rows x 34 features) | 404 s |
| rings (links, growth, Leiden) | 110 s |
| join (tokens, disclosure curve, passports) | 86 s |
| eval (metrics, attacker table, cross-bank table) | 841 s |
| **total** | **1,548 s (25 min 48 s)** |

Join headline from the clean run: "we catch 95.6% of rings while sharing 4.7% of customers (share threshold 0.9, 0 honest accounts added to freeze+ by the join) - the same as each bank alone".

## Reproducibility

The clean run's outputs were compared byte for byte with the committed `results/`:

- Identical: `metrics.csv`, `attacker_table.csv`, `attacker_table_extra.csv`, `crossbank_table.csv`, `disclosure_curve.csv`, `disclosure_curve_loose.csv`, `disclosure_curve_passports_off.csv`, `attacker_frames.json`, `spine_demo.md`, `p4_join_summary.md`, `p6_eval_summary.md`, `p6_attacker_summary.md`.
- Differ only in the runtime line: `p1_data_summary.md` (69 s vs 65 s), `p2_score_summary.md` (305 s vs 224 s).

So every number shown in the demo and the README regenerates from one command, and the result does not depend on the join key.

## Checks

- No stubs left: no `NotImplementedError` in `gen/ core/ xbank/ eval/ api/` (`test_no_stub_left_in_pipeline`).
- Fast regression suite, phases p0-p7 (`-m "(p0 or ... or p7) and not full"`): **163 passed**, 19 full-data tests deselected, 2 min 57 s. `test_pipeline_runs_end_to_end_doing_nothing` was deselected there because it runs `tasks.py all` itself; the clean run above covers it.
- The full `tasks.py gate p7` (all markers incl. full, which reruns `tasks.py all`, ~40 min) was not run: no time before submission.

## Demo run-through

Two timed run-throughs of the 3-minute demo on the web desk (`/app/`): to be done by the presenter before recording the backup video.
