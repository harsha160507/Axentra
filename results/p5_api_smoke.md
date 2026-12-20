# P5 API smoke run (real store: data/ + results/)

Run: `python tools/p5_smoke.py` at 2026-12-20 06:50. FastAPI TestClient over `create_app()` (no mock). 404 on `/results/*` or `/attacker/animation` = the P6 file is not written yet. Every payload uses tokens; `/account/AC000001` (a raw id) is refused.

| request | status | time (s) | sample |
|---|---|---|---|
| `GET /health` | 200 | 0.08 | `{"ok": true, "phase": 5}` |
| `GET /queue?bank=A&limit=5` | 200 | 0.14 | `{"n": 5, "first": {"token": "68a4ca394c4c2494971fda91ff0f433b", "bank": "A", "band": "escalate", "band_alone": "escalate", "score_alone": 0.99115, "score_joined": 0.99115, "ring_id": "FR0006", "money_reachable": 10163845.16}}` |
| `GET /queue?bank=B&limit=5` | 200 | 0.02 | `{"n": 5, "first": {"token": "c6d00c71f6be1cb54e8b051f791a85f4", "bank": "B", "band": "escalate", "band_alone": "escalate", "score_alone": 0.981261, "score_joined": 0.981261, "ring_id": "FR0006", "money_reachable": 10163845.16}}` |
| `GET /account/68a4ca394c4c2494971fda91ff0f433b` | 200 | 0.69 | `{"token": "68a4ca394c4c2494971fda91ff0f433b", "band": "escalate", "score_alone": 0.99115, "score_joined": 0.99115, "ring_id": "FR0006", "reasons": [["FAST_FORWARD", ["T02263468", "T02268472"]], ["MANY_IN_FEW_OUT", ["T02085760", "T02164949"]], ["PASS_THROUGH", ["T02023805", "T02073125"]]], "counter_e ...` |
| `GET /account/AC000001` | 404 | 0.01 | `{"detail": "unknown token (the API takes tokens, never account ids)"}` |
| `GET /ring/FR0077?view=joined&links=off` | 200 | 0.19 | `{"nodes": 13, "money_edges": 12, "link_edges": 0, "rings_links_off": ["FR0081", "FR0274", "FR0506", "FR0626", "FR0631", "FR0659"], "ring_score": 0.812636, "first_link": null}` |
| `GET /ring/FR0077?view=joined&links=on` | 200 | 0.42 | `{"nodes": 13, "money_edges": 12, "link_edges": 96, "rings_links_off": ["FR0081", "FR0274", "FR0506", "FR0626", "FR0631", "FR0659"], "ring_score": 0.812636, "first_link": {"source": "1b76e59a3d82f3d69e890bf809b33cb0", "target": "7f263036c675037e5e1cc5a9baab8af8", "kind": "link", "type": "common_exit" ...` |
| `GET /ring/FR0077?view=alone&links=on` | 200 | 0.42 | `{"nodes": 13, "money_edges": 12, "link_edges": 96, "rings_links_off": ["FR0081", "FR0274", "FR0506", "FR0626", "FR0631", "FR0659"], "ring_score": 0.812636, "first_link": {"source": "1b76e59a3d82f3d69e890bf809b33cb0", "target": "7f263036c675037e5e1cc5a9baab8af8", "kind": "link", "type": "common_exit" ...` |
| `POST /case {"token": "68a4ca394c4c2494971fda91ff0f433b", "user": "analyst1"}` | 200 | 0.45 | `{"case_id": "C00001", "token": "68a4ca394c4c2494971fda91ff0f433b", "band": "escalate", "reason_codes": ["FAST_FORWARD", "MANY_IN_FEW_OUT", "PASS_THROUGH"], "state": "hold_requested", "flagged_at": "2026-12-20T01:20:18.435497+00:00", "requested_by": "analyst1", "approved_by": null, "challenge_note":  ...` |
| `POST /case/C00001/approve {"user": "analyst1"}` | 409 | 0.02 | `{"detail": "maker-checker: the approver must differ from the requester"}` |
| `POST /case/C00001/approve {"user": "analyst2"}` | 200 | 0.02 | `{"state": "held"}` |
| `POST /case/C00001/challenge {"note": "customer: this is my restaurant"}` | 200 | 0.01 | `{"state": "challenged"}` |
| `POST /case/C00001/reverse {"user": "analyst3", "reason": "restaurant lookalike"}` | 200 | 0.01 | `{"state": "reversed", "notice": {"token": "68a4ca394c4c2494971fda91ff0f433b", "case_id": "C00001", "reason": "restaurant lookalike", "sent_at": "2026-12-20T01:20:18.486968+00:00"}}` |
| `GET /dashboard` | 200 | 0.01 | `{"flags": 1, "reversals": 1, "reversals_per_100_flags": 100.0, "median_hold_to_reversal_h": 5.159444444444445e-06, "analyst_minutes_per_case": 36.0, "queue_cost_per_day_min": 480}` |
| `GET /results/metrics` | 404 | 0.01 | `{"detail": "results/metrics.csv not written yet"}` |
| `GET /results/attacker` | 404 | 0.01 | `{"detail": "results/attacker_table.csv not written yet"}` |
| `GET /results/crossbank` | 404 | 0.01 | `{"detail": "results/crossbank_table.csv not written yet"}` |
| `GET /results/disclosure` | 200 | 0.02 | `{"rows": 9, "first": {"threshold": 0.9, "pct_customers_disclosed": 4.71, "ring_detection_rate": 0.9563, "false_positives_added": 0}}` |
| `GET /attacker/animation` | 404 | 0.01 | `{"detail": "results/attacker_frames.json not written yet"}` |

**Maker-checker:** approve by the requester (analyst1) -> **409**; by a second analyst -> 200.
