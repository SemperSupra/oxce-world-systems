#!/usr/bin/env python3
"""R26 slice 3 DOE: Arm D — machine design packages, lethal-allele stall,
transmission rescue, and radiation corruption (design: r26 README §5, §7.2, §8).

Cells (4, each Go/Python paired = 8 parity executions):
  armD-crit-present-unreach   design_founder_carry_p=1.0, carriage-only
  armD-crit-missing-unreach   design_founder_carry_p=0.0, carriage-only (stalled)
  armD-crit-missing-rescue    design_founder_carry_p=0.0, both (rescued)
  armD-corrupt-stall          design_founder_carry_p=0.0, both, high radiation (held-corrupt)
"""
import argparse, hashlib, json, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
R23 = HERE.parent / "r23"
R16 = HERE.parent / "r16" / "fixtures"
sys.path.insert(0, str(R23))
from oracle import compute as oracle_compute  # noqa: E402

PKGS = [
    {"id": "design:core-fab@v1", "requires_fab": "F2", "replication_critical": True, "fab_lag_years": 1.0},
    {"id": "design:sensor-suite@v1", "requires_fab": "F1", "replication_critical": False, "fab_lag_years": 1.0},
]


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


def go_compute(go_binary, sc, prof_path, tmp):
    p = Path(tmp) / "case.json"
    p.write_text(json.dumps(sc, sort_keys=True))
    out = subprocess.check_output([go_binary, str(p), str(prof_path)], text=True, timeout=120)
    return json.loads(out)


def paired(go_binary, sc, profs, prof_path, tmp, label):
    got = go_compute(go_binary, sc, prof_path, tmp)
    expected = oracle_compute(sc, profs)
    if got != expected:
        raise AssertionError(f"Go/Python parity failure in {label}")
    return got


def row(cid, res):
    carries = [e for e in res["events"] if e["type"] == "DESIGN_CARRY"]
    crit_miss = sum(len(e.get("critical_missing", [])) for e in carries)
    rescues = sum(1 for e in res["events"]
                  if e["type"] == "DESIGN_INTEGRATE" and e["cause"] == "transmission")
    corrupt = sum(1 for e in res["events"]
                  if e["type"] == "DESIGN_RECEIVE" and e["outcome"] == "held-corrupt")
    return {"cell": cid, "settled": res["settled"], "matured": res["matured"],
            "design_carries": len(carries), "critical_missing_total": crit_miss,
            "transmission_rescues": rescues, "held_corrupt": corrupt,
            "ledger_sha256": digest(res)}


def run(go_binary, out_path):
    geom = json.loads((R16 / "geometry.json").read_text())
    prof_path = R23 / "profiles.json"
    profs = json.loads(prof_path.read_text())
    rad_all = {o["id"]: 20.0 for o in geom["objects"] if o["id"] != geom["origin"]}
    base = {
        "geometry": geom,
        "branching": True,
        "max_leg_ly": 11.0,
        "speed_c": 2.0,
        "maturation_years": 15.0,
        "launch_interval_years": 5.0,
        "start_year": 2400.0,
        "end_year": 2470.0,
        "propulsion_profile": "legacy-ftl",
        "payload_profile": "robotic",
        "breakthroughs": [],
        "settlement_lifetime_years": None,
        "failure_rate_per_year": 0.0,
        "scenario_seed": 0,
        "tech_mode": "off",
        "spread_mode": "two-carrier",
        "design_packages": PKGS,
    }

    cells = [
        ("armD-crit-present-unreach", {**base, "carrier_mode": "carriage-only", "design_founder_carry_p": 1.0}),
        ("armD-crit-missing-unreach", {**base, "carrier_mode": "carriage-only", "design_founder_carry_p": 0.0}),
        ("armD-crit-missing-rescue",  {**base, "carrier_mode": "both",          "design_founder_carry_p": 0.0}),
        ("armD-corrupt-stall",        {**base, "carrier_mode": "both",          "design_founder_carry_p": 0.0, "radiation_index": rad_all}),
    ]

    rows = []
    executions = 0
    with tempfile.TemporaryDirectory() as tmp:
        for cid, sc in cells:
            res = paired(go_binary, sc, profs, prof_path, tmp, cid)
            executions += 2
            rows.append(row(cid, res))

    by_cell = {r["cell"]: r for r in rows}
    if by_cell["armD-crit-present-unreach"]["matured"] == 0:
        raise AssertionError("Arm D crit-present failed to mature")
    if by_cell["armD-crit-missing-unreach"]["matured"] != 0:
        raise AssertionError("Arm D crit-missing unreachable should stall maturation")
    if by_cell["armD-crit-missing-rescue"]["matured"] == 0:
        raise AssertionError("Arm D crit-missing rescue failed to mature")
    if by_cell["armD-corrupt-stall"]["held_corrupt"] == 0 or by_cell["armD-corrupt-stall"]["matured"] != 0:
        raise AssertionError("Arm D corrupt stall gate failed")

    result = {"schema": "public.world-systems.r26-doe-slice3.v1",
              "status": "R26_SLICE3_DOE_PASS",
              "cells": len(rows), "parity_executions": executions,
              "rows": rows}
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print(json.dumps({"status": "R26_SLICE3_DOE_PASS", "cells": len(rows)}, sort_keys=True))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--go", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    run(a.go, a.out)
