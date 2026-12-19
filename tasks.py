"""Task runner (works on Windows without make). The Makefile calls this.

    python tasks.py check            P0 environment report
    python tasks.py data [--small]   P1 generate the world into data/ (--small: data/sample/)
    python tasks.py features         P2 features + scores + reasons
    python tasks.py rings            P3 edges + rings + spine demo
    python tasks.py join             P4 tokens, join, disclosure curve, passport
    python tasks.py eval             P6 metrics, attacker, cross-bank tables
    python tasks.py all              data -> features -> rings -> join -> eval
    python tasks.py api              serve the API (uvicorn, port 8000)
    python tasks.py gate pN          run phase N's tests + check its artifacts, write results/reports/pN.md
    python tasks.py status           one line per phase gate
"""
from __future__ import annotations

import subprocess
import sys
import time

from tools import phase_report

# Windows consoles and pipes default to cp1252, which cannot print '→' from the reports; without
# this the gate exits 1 after writing a PASS report.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")


def step(name: str, fn) -> None:
    t0 = time.perf_counter()
    print(f"== {name}")
    fn()
    print(f"   {name} done in {time.perf_counter() - t0:.1f}s")


def run_data(small: bool = False) -> None:
    from gen import generator
    generator.main("small" if small else "full")


def run_features() -> None:
    from core import features, score
    features.main()
    score.main()


def run_rings() -> None:
    from core import links, rings
    links.main()
    rings.main()


def run_join() -> None:
    from xbank import join
    join.main()


def run_eval() -> None:
    from eval import attacker_table
    attacker_table.main()


PIPELINE = [("data", run_data), ("features", run_features), ("rings", run_rings),
            ("join", run_join), ("eval", run_eval)]


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(__doc__)
        return 0
    cmd, rest = argv[0], argv[1:]
    if cmd == "check":
        print(phase_report.env_check())
    elif cmd == "data":
        step("data", lambda: run_data("--small" in rest))
    elif cmd in dict(PIPELINE):
        step(cmd, dict(PIPELINE)[cmd])
    elif cmd == "all":
        for name, fn in PIPELINE:
            step(name, fn)
    elif cmd == "api":
        return subprocess.call([sys.executable, "-m", "uvicorn", "api.main:app", "--reload", "--port", "8000"])
    elif cmd == "gate":
        if not rest:
            print("usage: python tasks.py gate pN")
            return 2
        return 0 if phase_report.gate(rest[0].lower()) else 1
    elif cmd == "status":
        phase_report.status()
    else:
        print(f"unknown command {cmd!r}\n{__doc__}")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
