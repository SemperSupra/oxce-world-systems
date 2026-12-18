#!/usr/bin/env python3
"""R25 DOE Arm D: the belief arm (design section 8, Arm D), run as an
extension of doe.py. 4 cells (8 parity executions): belief {off, on} x
drift {off-equivalent (drift_rate 0), on (0.002/yr)} at the 1000-year
horizon, on the Arm A/B base scenario (generation x fusion-torch,
branching, tech emergent [T1, T2], civ full).

Hard gates, any failure aborts nonzero and nothing is written as PASS:
  - The full doe.py run (which itself re-runs the R23 slice-2
    byte-for-byte regeneration gate with civ off) reproduces the
    committed results.json BYTE-FOR-BYTE with the belief machinery in
    place: gate (a) civ off == slice-2, gate (b) belief off (resources
    + drift on) == the committed 18-cell results.
  - Go == Python (parsed-JSON equality) on every Arm D cell.
  - The belief-off drift-on cell is scenario-identical to Arm B's
    B-r1-e3400 cell: its ledger digest must equal the committed one.
"""
import argparse, hashlib, importlib.util, json, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from oracle import compute as r25_compute

def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

doe = load_module("r25_doe", HERE / "doe.py")

def canon(obj):
    def norm(o):
        if isinstance(o, float) and o.is_integer():
            return int(o)
        if isinstance(o, dict):
            return {k: norm(v) for k, v in o.items()}
        if isinstance(o, list):
            return [norm(v) for v in o]
        return o
    return json.dumps(norm(obj), sort_keys=True, separators=(",", ":"))

def digest(obj):
    return hashlib.sha256(canon(obj).encode()).hexdigest()

PKG = "belief:aurora"

def cells(geom):
    base = {"geometry": geom, "branching": True, "maturation_years": 15,
            "launch_interval_years": 5, "max_leg_ly": 25, "start_year": 2400,
            "end_year": 3400, "propulsion_profile": "fusion-torch",
            "payload_profile": "generation", "tech_mode": "emergent",
            "tech_tiers_enabled": ["T1", "T2"], "civ_mode": "full"}
    return [
        ("D-off-drift0", dict(base, civ={"drift_rate": 0})),
        ("D-off-drift1", dict(base, civ={"drift_rate": 0.002})),
        ("D-on-drift0", dict(base, civ={"drift_rate": 0, "belief_packages": [PKG]})),
        ("D-on-drift1", dict(base, civ={"drift_rate": 0.002, "belief_packages": [PKG]})),
    ]

def metrics(got):
    counts = {}
    for e in got["events"]:
        t = e.get("type", "SETTLE")
        counts[t] = counts.get(t, 0) + 1
    schism_belief = sum(1 for e in got["events"]
                        if e.get("type") == "SCHISM" and e.get("cause") == "belief")
    secede_belief = sum(1 for e in got["events"]
                        if e.get("type") == "SECEDE" and e.get("cause") == "belief")
    refuse_adoption = {}
    for e in got["events"]:
        if e.get("type") == "REFUSE" and e.get("refused") == "adoption":
            r = e.get("reason", "ABSENT")
            refuse_adoption[r] = refuse_adoption.get(r, 0) + 1
    rejected_gates = {}
    for e in got["events"]:
        if e.get("type") == "REJECTED":
            g = e.get("gate", "ABSENT")
            rejected_gates[g] = rejected_gates.get(g, 0) + 1
    reach = sorted({c["id"] for c in got["colonies"] if c.get("belief")})
    return {"events": counts,
            "belief_forks": counts.get("BELIEF_FORK", 0),
            "schisms_belief": schism_belief,
            "secessions_belief": secede_belief,
            "refuse_adoption_by_reason": refuse_adoption,
            "rejected_by_gate": rejected_gates,
            "adoption_reach_systems": reach,
            "adoption_reach": len(reach)}

def run(go_binary, fixture, profiles_path, civ_path, out_path):
    geom = json.loads(Path(fixture).read_text())
    profs = json.loads(Path(profiles_path).read_text())
    civ = json.loads(Path(civ_path).read_text())
    # ---- hard gates (a) + (b): the committed 18-cell DOE, byte-for-byte
    with tempfile.TemporaryDirectory() as temp:
        regen = Path(temp) / "results-regen.json"
        doe.run(go_binary, fixture, profiles_path, civ_path, str(regen))
        committed = (HERE / "results.json").read_bytes()
        if regen.read_bytes() != committed:
            raise AssertionError("GATE FAILURE: doe.py output != committed results.json "
                                 "(belief-off reproduction broken)")
    # ---- Arm D cells ----
    rows = []
    with tempfile.TemporaryDirectory() as temp:
        p = Path(temp) / "case.json"
        for cid, sc in cells(geom):
            p.write_text(json.dumps(sc, sort_keys=True))
            got = json.loads(subprocess.check_output(
                [go_binary, str(p), str(profiles_path), str(civ_path)], text=True, timeout=900))
            expected = r25_compute(sc, profs, civ)
            if got != expected:
                raise AssertionError(f"Go/Python parity failure in cell {cid}")
            row = {"cell": cid, "civ_mode": sc.get("civ_mode", "off"),
                   "belief": "on" if sc["civ"].get("belief_packages") else "off",
                   "drift_rate": sc["civ"]["drift_rate"],
                   "end_year": sc["end_year"],
                   "settled": got["settled"], "matured": got["matured"],
                   "warnings": got.get("warnings", []),
                   "ledger_sha256": digest(got)}
            row.update(metrics(got))
            rows.append(row)
    by_id = {r["cell"]: r for r in rows}
    # ---- cross-check: D-off-drift1 is Arm B's B-r1-e3400 scenario ----
    committed_rows = {r["cell"]: r for r in
                      json.loads((HERE / "results.json").read_text())["rows"]}
    if by_id["D-off-drift1"]["ledger_sha256"] != committed_rows["B-r1-e3400"]["ledger_sha256"]:
        raise AssertionError("D-off-drift1 ledger != committed B-r1-e3400 ledger")
    deltas = {
        "fork_occurrence_vs_drift": {
            "belief_on_drift0_forks": by_id["D-on-drift0"]["belief_forks"],
            "belief_on_drift1_forks": by_id["D-on-drift1"]["belief_forks"],
            "belief_off_forks": by_id["D-off-drift1"]["belief_forks"]},
        "schisms_cause_belief": {
            "drift0": by_id["D-on-drift0"]["schisms_belief"],
            "drift1": by_id["D-on-drift1"]["schisms_belief"]},
        "adoption_reach": {
            "drift0_systems": by_id["D-on-drift0"]["adoption_reach_systems"],
            "drift1_systems": by_id["D-on-drift1"]["adoption_reach_systems"]},
        "transplant_ceiling": {
            "refuse_adoption_drift_reason_drift1":
                by_id["D-on-drift1"]["refuse_adoption_by_reason"].get("drift", 0),
            "rejected_retention_ceiling_drift1":
                by_id["D-on-drift1"]["rejected_by_gate"].get("retention-ceiling", 0),
            "note": "the ceiling binds only where a colony holding no variant "
                    "receives one whose issuer gap is at or past "
                    "retention_drift_limit (0.8); refusals by reason drift "
                    "also include section 3.4 case 3b (sender gap past "
                    "belief_tolerance), separated in rejected_by_gate"}}
    result = {"schema": "public.world-systems.r25-doe-belief.v1",
              "status": "R25_DOE_BELIEF_PASS",
              "cells": len(rows), "parity_executions": 2 * len(rows),
              "gates": {"belief_off_reproduction": "doe.py output == committed results.json byte-for-byte (includes the slice-2 civ-off regeneration gate)",
                        "arm_d_off_crosscheck": "D-off-drift1 digest == committed B-r1-e3400 digest"},
              "rows": rows, "deltas": deltas}
    Path(out_path).write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print(json.dumps({"status": "R25_DOE_BELIEF_PASS", "cells": len(rows)}, sort_keys=True))

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--go", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--fixture", default=str(HERE.parent / "r16" / "fixtures" / "geometry.json"))
    ap.add_argument("--profiles", default=str(HERE / "profiles.json"))
    ap.add_argument("--civ", default=str(HERE / "civ.json"))
    a = ap.parse_args()
    run(a.go, a.fixture, a.profiles, a.civ, a.out)
