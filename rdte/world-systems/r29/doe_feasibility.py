#!/usr/bin/env python3
"""R29 Acceptance DOE: Known-Answer Studies K1-K4 (README §13 + feasibility.json).

Executes all 4 known-answer studies using real Go + Python dual-engine
runs, records deterministic reports, and verifies expected verdicts.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import feasibility as f  # noqa: E402


def build_studies() -> list[tuple[str, dict, bool]]:
    examples = {e["id"]: e for e in f.FEASIBILITY_DOC["examples"]}

    # K1: section 10.1 panspermia study (from spec alone) -> FEASIBLE-WITH-BREAKTHROUGHS
    k1 = examples["seed-ship-that-cannot-land"]

    # K2: trivially feasible R18 reference cell -> FEASIBLE
    k2 = {
        "id": "r18-reference-feasible",
        "title": "R18 reference cell settled_count >= 6 by 2470",
        "description": "Verify R18 branching reference cell settles >= 6 colonies by 2470.",
        "engine": "r23-expansion",
        "fixture": "r18-8-site",
        "subject": {"selector": "any"},
        "pattern": [{"id": "c1", "event": "SETTLE", "when": {"by_year": 2470}, "count": {"min": 6}}],
        "forbidden": [],
        "aggregates": [{"metric": "settled_count", "subject": "?subject", "op": ">=", "value": 6}],
        "search_space": {
            "axes": [
                {"parameter": "propulsion_profile", "values": ["legacy-ftl"]},
                {"parameter": "payload_profile", "values": ["legacy-unspecified"]},
                {"parameter": "max_leg_ly", "values": [11]},
                {"parameter": "speed_c", "values": [2]},
                {"parameter": "maturation_years", "values": [15]},
                {"parameter": "launch_interval_years", "values": [5]},
                {"parameter": "failure_rate_per_year", "values": [0]},
            ]
        },
        "budget": {"max_cells": 4, "max_executions": 16},
        "breakthrough_policy": {"allowed": False, "classes_allowed": [], "max_candidates": 0},
    }

    # K3: impossible chem-ion by 2401 -> INFEASIBLE-IN-SPACE with nearest misses
    k3 = {
        "id": "chem-ion-2401-impossible",
        "title": "Impossible chem-ion settlement by 2401",
        "description": "Target SETTLE at any site by 2401 under chem-ion on the R18 fixture.",
        "engine": "r23-expansion",
        "fixture": "r18-8-site",
        "subject": {"selector": "any"},
        "pattern": [{"id": "c1", "event": "SETTLE", "when": {"by_year": 2401}, "count": {"min": 1}}],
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

    # K4: section 10.2 Long Silence spec -> now runnable against landed R28 in r25-civ
    k4 = examples["the-long-silence"]

    return [("K1", k1), ("K2", k2), ("K3", k3), ("K4", k4)]


def run(go_r23: Path, go_r25: Path, out_path: Path) -> dict:
    studies = build_studies()
    rows = []
    for kid, spec in studies:
        go_bin = go_r23 if spec["engine"] == "r23-expansion" else go_r25
        rep = f.run_study(spec, go_bin, repo_head="r29-doe")
        rows.append({
            "study": kid,
            "scenario_id": rep["scenario_id"],
            "spec_digest": rep["spec_digest"],
            "verdict": rep["verdict"],
            "reason": rep["reason"],
            "cells_executed": rep["provenance"]["cells_executed"],
            "executions": rep["provenance"]["executions"],
            "feasible_cells": [c["cell_id"] for c in rep["feasible_region"]["cells"]],
            "gaps": [{"signature": g["signature"], "class": g["class"], "kind": g["blocking_fact"]["kind"]} for g in rep["gaps"]],
            "breakthroughs": [{"id": b["candidate"]["id"], "role": b["role"], "tier": b["tier"], "side_effects": b["side_effects"]} for b in rep["breakthroughs"]],
            "nearest_misses_count": len(rep["nearest_misses"]),
            "parity_failure": rep["provenance"].get("parity_failure"),
        })

    by_id = {r["study"]: r for r in rows}
    assert by_id["K1"]["verdict"] == "FEASIBLE-WITH-BREAKTHROUGHS", by_id["K1"]
    assert any(b["id"] == "directed-panspermia" and b["role"] == "load-bearing" for b in by_id["K1"]["breakthroughs"]), by_id["K1"]
    assert by_id["K2"]["verdict"] == "FEASIBLE", by_id["K2"]
    assert len(by_id["K2"]["feasible_cells"]) == 1, by_id["K2"]
    assert by_id["K3"]["verdict"] == "INFEASIBLE-IN-SPACE", by_id["K3"]
    assert by_id["K3"]["nearest_misses_count"] >= 1, by_id["K3"]
    assert by_id["K4"]["cells_executed"] == 4 and by_id["K4"]["executions"] == 8, by_id["K4"]
    assert by_id["K4"]["verdict"] == "INFEASIBLE-IN-SPACE", by_id["K4"]
    assert by_id["K4"]["parity_failure"] is None, by_id["K4"]

    doc = {
        "schema": "public.world-systems.r29.doe-feasibility.v1",
        "studies": rows,
    }
    doc["digest"] = hashlib.sha256(f.canon(rows).encode("utf-8")).hexdigest()
    out_path.write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return doc


def main() -> int:
    ap = argparse.ArgumentParser(description="Run R29 acceptance DOE (K1-K4).")
    ap.add_argument("--go-r23", required=True, help="Path to r23 Go expansion binary")
    ap.add_argument("--go-r25", required=True, help="Path to r25 Go civ expansion binary")
    ap.add_argument("--out", default=str(HERE / "results-feasibility.json"), help="Output JSON path")
    args = ap.parse_args()

    doc = run(Path(args.go_r23), Path(args.go_r25), Path(args.out))
    print(f"R29_DOE_PASS: {len(doc['studies'])} studies, digest={doc['digest'][:16]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
