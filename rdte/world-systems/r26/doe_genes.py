#!/usr/bin/env python3
"""R26 slice 2 DOE: Arms B & C — genetic packages, founder effect, and
synthesis gate (design: r26 README §4, §7.2, §8).

Arm B (founder effect): seed payload (with genome-vault-synthesis), 11 seeds
  (0..10) x gene_founder_carry_p {0.5, 0.9} + 2 gene-layer-off controls = 24 cells.
Arm C (synthesis gate): {gate absent, gate present (genome-vault-synthesis)}
  x {transmission-only, carriage} = 4 cells.
Total: 28 cells / 56 Go+Python parity executions.
"""
import argparse, hashlib, json, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
R23 = HERE.parent / "r23"
R16 = HERE.parent / "r16" / "fixtures"
sys.path.insert(0, str(R23))
from oracle import compute as oracle_compute  # noqa: E402

POOL = ["gene:rad-tol", "gene:low-g", "gene:cryo", "gene:metabolic"]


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


def row(cid, arm, res):
    carries = [e["packages_carried"] for e in res["events"] if e["type"] == "GENE_CARRY"]
    ints = sum(1 for e in res["events"] if e["type"] == "GENE_INTEGRATE")
    held = sum(1 for e in res["events"]
               if e["type"] == "GENE_RECEIVE" and e["outcome"] == "held-no-synthesis")
    return {"cell": cid, "arm": arm, "settled": res["settled"], "matured": res["matured"],
            "gene_carries": len(carries),
            "mean_carried": (round(sum(carries) / len(carries), 6) if carries else 0.0),
            "gene_integrates": ints, "gene_held_no_synthesis": held,
            "ledger_sha256": digest(res)}


def run(go_binary, out_path):
    geom = json.loads((R16 / "geometry.json").read_text())
    prof_path = R23 / "profiles.json"
    profs = json.loads(prof_path.read_text())
    base = {
        "geometry": geom,
        "branching": True,
        "max_leg_ly": 11.0,
        "speed_c": 2.0,
        "maturation_years": 15.0,
        "launch_interval_years": 5.0,
        "start_year": 2400.0,
        "end_year": 2500.0,
        "propulsion_profile": "legacy-ftl",
        "payload_profile": "seed",
        "breakthroughs": ["ai-childrearing", "genome-vault-synthesis"],
        "settlement_lifetime_years": None,
        "failure_rate_per_year": 0.0,
        "scenario_seed": 0,
        "tech_mode": "off",
    }

    cells = []
    # Arm B: 2 gene-layer-off controls + 11 seeds x {0.5, 0.9}
    for s in (0, 1):
        cells.append((f"armB-ctrl-s{s}", "B", {**base, "scenario_seed": s, "spread_mode": "legacy"}))
    for p in (0.5, 0.9):
        for s in range(11):
            cells.append((f"armB-p{p}-s{s}", "B",
                          {**base, "scenario_seed": s, "spread_mode": "two-carrier",
                           "gene_packages": POOL, "gene_founder_carry_p": p}))

    # Arm C: {gate absent, gate present} x {transmission-only, carriage}
    for gate in (False, True):
        for cm in ("transmission-only", "both"):
            cells.append((f"armC-gate{1 if gate else 0}-{cm}", "C",
                          {**base, "payload_profile": "generation",
                           "breakthroughs": (["genome-vault-synthesis"] if gate else []),
                           "spread_mode": "two-carrier", "carrier_mode": cm,
                           "gene_packages": POOL}))

    rows = []
    executions = 0
    with tempfile.TemporaryDirectory() as tmp:
        for cid, arm, sc in cells:
            res = paired(go_binary, sc, profs, prof_path, tmp, cid)
            executions += 2
            rows.append(row(cid, arm, res))

    by_cell = {r["cell"]: r for r in rows}
    if by_cell["armC-gate0-transmission-only"]["gene_held_no_synthesis"] == 0:
        raise AssertionError("Arm C gate-absent transmission did not hold sequences")
    if by_cell["armC-gate1-transmission-only"]["gene_held_no_synthesis"] != 0:
        raise AssertionError("Arm C gate-present transmission held sequences")

    result = {"schema": "public.world-systems.r26-doe-slice2.v1",
              "status": "R26_SLICE2_DOE_PASS",
              "cells": len(rows), "parity_executions": executions,
              "rows": rows}
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print(json.dumps({"status": "R26_SLICE2_DOE_PASS", "cells": len(rows)}, sort_keys=True))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--go", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    run(a.go, a.out)
