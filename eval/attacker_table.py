"""Attacker table: detection per evasion scenario (B8.3). Phase 6. Never cut."""
from __future__ import annotations

COLUMNS = ("scenario", "n_rings", "kind", "ring_detection_rate", "lo", "hi", "detected",
           "precision", "time_to_catch_hours")
CSV = "attacker_table.csv"
FRAMES_JSON = "attacker_frames.json"     # precomputed slider frames for the UI


def attacker_table(tables, seed: int):
    """Run gen.attacker.apply_scenario per SCENARIO, rescore, return a DataFrame with COLUMNS."""
    raise NotImplementedError("phase 6: attacker table")


def main() -> None:
    print("[eval] attacker table not built yet (phase 6)")
