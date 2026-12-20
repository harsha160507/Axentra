"""P5 smoke run: hit every endpoint on the real store and write results/p5_api_smoke.md.

Run: python tools/p5_smoke.py
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
OUT = ROOT / "results" / "p5_api_smoke.md"
SPINE_RING = "FR0077"


def short(obj, n: int = 300) -> str:
    s = json.dumps(obj, ensure_ascii=False, default=str)
    return s if len(s) <= n else s[:n] + " ..."


def main() -> int:
    from fastapi.testclient import TestClient
    from api.main import create_app

    c = TestClient(create_app())
    rows: list[tuple[str, int, str, float]] = []

    def hit(method: str, path: str, sample=lambda j: j, **kw):
        t = time.perf_counter()
        r = c.request(method, path, **kw)
        dt = time.perf_counter() - t
        try:
            body = r.json()
            s = short(sample(body)) if r.status_code < 400 else short(body)
        except ValueError:
            body, s = None, r.text[:200]
        rows.append((f"{method} {path}" + (f" {short(kw.get('json'), 80)}" if kw.get("json") else ""),
                     r.status_code, s, dt))
        return r.status_code, body

    hit("GET", "/health")
    _, qa = hit("GET", "/queue?bank=A&limit=5", lambda j: {"n": len(j), "first": j[0] if j else None})
    hit("GET", "/queue?bank=B&limit=5", lambda j: {"n": len(j), "first": j[0] if j else None})
    tok = qa[0]["token"]
    hit("GET", f"/account/{tok}", lambda j: {k: j[k] for k in ("token", "band", "score_alone", "score_joined",
                                                                "ring_id")}
        | {"reasons": [(r["code"], r["txn_ids"][:2]) for r in j["reasons"]],
           "counter_evidence": [c["check"] for c in j["counter_evidence"]], "n_features": len(j["features"])})
    hit("GET", "/account/AC000001")
    ring_sample = lambda j: {"nodes": len(j["nodes"]),  # noqa: E731
                             "money_edges": sum(e["kind"] == "money" for e in j["edges"]),
                             "link_edges": sum(e["kind"] == "link" for e in j["edges"]),
                             "rings_links_off": j["stats"]["rings_links_off"],
                             "ring_score": j["stats"].get("ring_score"),
                             "first_link": next((e for e in j["edges"] if e["kind"] == "link"), None)}
    hit("GET", f"/ring/{SPINE_RING}?view=joined&links=off", ring_sample)
    hit("GET", f"/ring/{SPINE_RING}?view=joined&links=on", ring_sample)
    hit("GET", f"/ring/{SPINE_RING}?view=alone&links=on", ring_sample)
    _, case = hit("POST", "/case", json={"token": tok, "user": "analyst1"})
    cid = case["case_id"]
    hit("POST", f"/case/{cid}/approve", json={"user": "analyst1"})
    hit("POST", f"/case/{cid}/approve", json={"user": "analyst2"}, sample=lambda j: {"state": j["state"]})
    hit("POST", f"/case/{cid}/challenge", json={"note": "customer: this is my restaurant"},
        sample=lambda j: {"state": j["state"]})
    hit("POST", f"/case/{cid}/reverse", json={"user": "analyst3", "reason": "restaurant lookalike"},
        sample=lambda j: {"state": j["state"], "notice": j["notice"]})
    hit("GET", "/dashboard")
    for t in ("metrics", "attacker", "crossbank", "disclosure"):
        hit("GET", f"/results/{t}", lambda j: {"rows": len(j), "first": j[0] if j else None})
    hit("GET", "/attacker/animation", lambda j: {"keys": list(j)[:10]} if isinstance(j, dict) else {"n": len(j)})

    lines = ["# P5 API smoke run (real store: data/ + results/)", "",
             f"Run: `python tools/p5_smoke.py` at {time.strftime('%Y-%m-%d %H:%M')}. FastAPI TestClient over "
             "`create_app()` (no mock). 404 on `/results/*` or `/attacker/animation` = the P6 file is not "
             "written yet. Every payload uses tokens; `/account/AC000001` (a raw id) is refused.", "",
             "| request | status | time (s) | sample |", "|---|---|---|---|"]
    for req, code, s, dt in rows:
        lines.append(f"| `{req}` | {code} | {dt:.2f} | `{s.replace('|', '/')}` |")
    mc = [r for r in rows if "approve" in r[0]]
    lines += ["", f"**Maker-checker:** approve by the requester (analyst1) -> **{mc[0][1]}**; "
              f"by a second analyst -> {mc[1][1]}.", ""]
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    return 0 if mc[0][1] == 409 else 1


if __name__ == "__main__":
    raise SystemExit(main())
