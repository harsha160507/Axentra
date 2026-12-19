"""Phase gates: tests (this phase + all earlier ones) + required result artifacts -> report.

`python tasks.py gate pN` runs this and writes results/reports/pN.md, printing the same text.
A phase is done only when its gate says PASS.
"""
from __future__ import annotations

import importlib
import importlib.metadata as md
import platform
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
REPORTS = RESULTS / "reports"

PHASES: dict[str, dict] = {
    "p0": {
        "name": "Setup",
        "done_when": "all packages import (leidenalg or the Louvain fallback), config holds the B1.1 "
                     "numbers, `python tasks.py all` runs end to end doing nothing, the UI dev "
                     "server shows a blank page",
        "artifacts": ["results/p0_env.md"],
    },
    "p1": {
        "name": "Generator + attacker",
        "done_when": "`python tasks.py data` writes the 4 tables; counts match B1.1; evasion rules hold; "
                     "baseline AUC on months 1-4 < 0.95",
        "artifacts": ["data/accounts.parquet", "data/transactions.parquet", "data/rings.parquet",
                      "data/victims.parquet", "results/p1_data_summary.md"],
    },
    "p2": {
        "name": "Features, score, reason codes",
        "done_when": "features.parquet and scores.parquet exist; every account at freeze or above has "
                     "3-6 reason codes citing its own transaction IDs; trained on months 1-4 only",
        "artifacts": ["data/features.parquet", "data/scores.parquet", "results/p2_score_summary.md"],
    },
    "p3": {
        "name": "Edges, seed growth, Leiden (spine: link edges)",
        "done_when": "a split_shared ring shows as separate pairs with links off and one ring with "
                     "links on, each link printing its reason",
        "artifacts": ["data/money_edges.parquet", "data/link_edges.parquet", "data/rings_found.parquet",
                      "results/spine_demo.md"],
    },
    "p4": {
        "name": "Tokens, join, disclosure budget, passport (spine: disclosure curve)",
        "done_when": "disclosure_curve.png plotted; score_alone and score_joined for every account; "
                     "headline sentence written",
        "artifacts": ["results/disclosure_curve.csv", "results/disclosure_curve.png",
                      "data/joined_scores.parquet", "results/p4_join_summary.md"],
    },
    "p5": {
        "name": "API + analyst UI",
        "done_when": "every B10 endpoint answers from real results; maker-checker enforced; the "
                     "3-minute demo path clicks through in the UI",
        "artifacts": ["results/p5_api_smoke.md"],
    },
    "p6": {
        "name": "Evaluation (spine: attacker table)",
        "done_when": "metrics.csv, attacker_table.csv, crossbank_table.csv regenerate from one command; "
                     "baseline gap positive or reported as a failed row",
        "artifacts": ["results/metrics.csv", "results/attacker_table.csv",
                      "results/crossbank_table.csv", "results/attacker_frames.json"],
    },
    "p7": {
        "name": "Freeze",
        "done_when": "`python tasks.py all` from a clean checkout succeeds; demo run twice with a timer",
        "artifacts": ["results/p7_clean_run.md"],
    },
    "p8": {
        "name": "Submission materials",
        "done_when": "README with pitch, how to run, real result numbers and limitations; 7-slide PPT; "
                     "backup demo video",
        "artifacts": ["README.md"],
    },
}
ORDER = list(PHASES)

REQUIRED_PACKAGES = (
    "numpy", "pandas", "pyarrow", "faker", "lightgbm", "scikit-learn", "statsmodels", "networkx",
    "python-igraph", "leidenalg", "matplotlib", "fastapi", "uvicorn", "pydantic", "pyyaml",
    "pytest", "httpx",
)


def marker_expr(phase: str) -> str:
    """This phase and every earlier one (regression)."""
    upto = ORDER[: ORDER.index(phase) + 1]
    return " or ".join(upto)


def run_tests(phase: str) -> dict:
    REPORTS.mkdir(parents=True, exist_ok=True)
    xml = REPORTS / f"{phase}_junit.xml"
    cmd = [sys.executable, "-m", "pytest", "-m", marker_expr(phase), "-q", "-p", "no:cacheprovider",
           f"--junitxml={xml}"]
    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    counts = {"tests": 0, "failures": 0, "errors": 0, "skipped": 0}
    failed: list[str] = []
    if xml.exists():
        root = ET.parse(xml).getroot()
        suites = [root] if root.tag == "testsuite" else list(root)
        for s in suites:
            for k in counts:
                counts[k] += int(s.get(k, 0))
            for case in s.iter("testcase"):
                if case.find("failure") is not None or case.find("error") is not None:
                    failed.append(f"{case.get('classname')}::{case.get('name')}")
    counts["passed"] = counts["tests"] - counts["failures"] - counts["errors"] - counts["skipped"]
    return {"cmd": " ".join(cmd[2:]), "counts": counts, "failed": failed,
            "tail": "\n".join(proc.stdout.strip().splitlines()[-5:]), "code": proc.returncode}


# Cumulative commit target at the end of each phase (CLAUDE.md "Commit plan"; total 180-200).
COMMIT_TARGET = {"p0": 8, "p1": 33, "p2": 58, "p3": 83, "p4": 103, "p5": 143, "p6": 163,
                 "p7": 173, "p8": 188}


def commit_count() -> int | None:
    try:
        p = subprocess.run(["git", "rev-list", "--count", "HEAD"], cwd=ROOT, capture_output=True, text=True)
        return int(p.stdout.strip()) if p.returncode == 0 else None
    except (OSError, ValueError):
        return None


def env_check() -> str:
    """Phase 0 result: tool and package versions, leidenalg status, make availability."""
    lines = ["# P0 environment check", "", f"- Python {platform.python_version()} ({sys.executable})"]
    for tool in ("node", "npm", "make", "mingw32-make"):
        path = shutil.which(tool)
        ver = ""
        if path and tool in ("node", "npm"):
            try:
                ver = subprocess.run([path, "--version"], capture_output=True, text=True,
                                     shell=(tool == "npm")).stdout.strip()
            except OSError:
                ver = "?"
        lines.append(f"- {tool}: {ver or ('found' if path else 'missing')}")
    lines += ["", "| package | version |", "|---|---|"]
    for pkg in REQUIRED_PACKAGES:
        try:
            v = md.version(pkg)
        except md.PackageNotFoundError:
            v = "**MISSING**"
        lines.append(f"| {pkg} | {v} |")
    try:
        importlib.import_module("leidenalg")
        community = "leidenalg (Leiden)"
    except ImportError:
        community = "**leidenalg missing: use networkx louvain_communities fallback and note it**"
    lines += ["", f"- community detection: {community}",
              f"- UI scaffold: {'present' if (ROOT / 'ui' / 'package.json').exists() else '**missing** (npm create vite@latest ui -- --template react)'}"]
    text = "\n".join(lines) + "\n"
    (RESULTS / "p0_env.md").write_text(text, encoding="utf-8")
    return text


PRODUCERS = {"p0": env_check}


def _embed(path: Path) -> str:
    if path.suffix in (".md", ".csv", ".txt") and path.exists():
        body = path.read_text(encoding="utf-8").splitlines()
        cut = body[:40] + (["...", f"({len(body) - 40} more lines)"] if len(body) > 40 else [])
        fence = "" if path.suffix == ".md" else "```"
        return "\n".join(([fence] if fence else []) + cut + ([fence] if fence else []))
    if path.exists():
        return f"({path.stat().st_size:,} bytes)"
    return ""


def gate(phase: str) -> bool:
    if phase not in PHASES:
        raise SystemExit(f"unknown phase {phase}; have {', '.join(ORDER)}")
    spec = PHASES[phase]
    if phase in PRODUCERS:
        PRODUCERS[phase]()
    t = run_tests(phase)
    missing = [a for a in spec["artifacts"] if not (ROOT / a).exists()]
    c = t["counts"]
    ok = t["code"] == 0 and c["failures"] == 0 and c["errors"] == 0 and c["tests"] > 0 and not missing
    out = [
        f"# Gate {phase.upper()}: {spec['name']} — {'PASS' if ok else 'FAIL'}",
        "",
        f"{datetime.now():%Y-%m-%d %H:%M}  ·  done when: {spec['done_when']}",
        "",
        "## Tests (this phase + earlier phases)",
        f"`{t['cmd']}`",
        "",
        f"passed {c['passed']} · failed {c['failures']} · errors {c['errors']} · skipped {c['skipped']}",
    ]
    if t["failed"]:
        out += ["", "Failing:"] + [f"- {f}" for f in t["failed"][:30]]
    n = commit_count()
    out += ["", "## Commits",
            f"{n if n is not None else 'no git repo yet'} so far · target by end of {phase.upper()}: "
            f"~{COMMIT_TARGET[phase]} (project total 180-200)"]
    out += ["", "## Result artifacts"]
    for a in spec["artifacts"]:
        out.append(f"- [{'x' if a not in missing else ' '}] {a}")
    for a in spec["artifacts"]:
        emb = _embed(ROOT / a)
        if emb and a.endswith((".md", ".csv", ".txt")):
            out += ["", f"### {a}", "", emb]
    text = "\n".join(out) + "\n"
    REPORTS.mkdir(parents=True, exist_ok=True)
    (REPORTS / f"{phase}.md").write_text(text, encoding="utf-8")
    print(text)
    return ok


def status() -> None:
    for p in ORDER:
        r = REPORTS / f"{p}.md"
        head = r.read_text(encoding="utf-8").splitlines()[0] if r.exists() else f"# Gate {p.upper()}: not run"
        print(head.lstrip("# "))
