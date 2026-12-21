#!/usr/bin/env python3
"""R29 Iterative Rotations DOE: demonstrates multi-rotation convergence on Go+Python."""
import argparse
import copy
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import rotations as rot  # noqa: E402


def run(go_r23: Path, out_path: Path) -> dict:
    # Rotation 1: chem-ion by 2401 -> INFEASIBLE-IN-SPACE (binding-modeled-law)
    # Rotation 2: minimal delta upgrades propulsion_profile -> legacy-ftl -> FEASIBLE
    spec1 = {
        "id": "rotation-propulsion-convergence",
        "title": "Iterative propulsion feasibility rotation",
        "description": "Start with chem-ion by 2401; if infeasible by travel time, rotate propulsion to legacy-ftl.",
        "engine": "r23-expansion",
        "fixture": "r18-8-site",
        "subject": {"selector": "any"},
        "pattern": [{"id": "c1", "event": "SETTLE", "when": {"by_year": 2410}, "count": {"min": 1}}],
        "forbidden": [],
        "aggregates": [],
        "search_space": {
            "axes": [
                {"parameter": "propulsion_profile", "values": ["chem-ion"]},
                {"parameter": "payload_profile", "values": ["robotic"]},
                {"parameter": "max_leg_ly", "values": [11]},
                {"parameter": "launch_interval_years", "values": [5]},
            ]
        },
        "budget": {"max_cells": 8, "max_executions": 32},
        "breakthrough_policy": {"allowed": False, "classes_allowed": [], "max_candidates": 0},
    }

    def propose(rec, cur_spec):
        if rec.diagnostic_class == "binding-modeled-law":
            nxt = copy.deepcopy(cur_spec)
            nxt["search_space"]["axes"][0] = {"parameter": "propulsion_profile", "values": ["legacy-ftl"]}
            return nxt, {"parameter": "propulsion_profile", "from": "chem-ion", "to": "legacy-ftl"}
        return None

    sess = rot.RotationSession(go_r23)
    history = sess.run_sequence(spec1, propose, max_rotations=3)
    assert len(history) == 2
    assert history[0].verdict == "INFEASIBLE-IN-SPACE" and history[0].diagnostic_class == "binding-modeled-law"
    assert history[1].verdict == "FEASIBLE" and history[1].reproducible
    doc = sess.summary()
    out_path.write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return doc


def main() -> int:
    ap = argparse.ArgumentParser(description="Run R29 iterative rotations DOE.")
    ap.add_argument("--go-r23", required=True, help="Path to r23 Go expansion binary")
    ap.add_argument("--out", default=str(HERE / "results-rotations.json"))
    args = ap.parse_args()
    doc = run(Path(args.go_r23), Path(args.out))
    print(f"R29_ROTATIONS_PASS: {len(doc['rotations'])} rotations, digest={doc['digest'][:16]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
