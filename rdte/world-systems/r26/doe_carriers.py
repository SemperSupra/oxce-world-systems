#!/usr/bin/env python3
"""R26 slice 1 DOE: Arm A — knowledge carriers (design: r26 README §2, §7.3, §8).

Arm A: generation x fusion-torch, emergent T1+T2, horizon 3400 on the R18
geometry fixture:
  carrier_mode {transmission-only, carriage-only, both}
  x dependency_carriage {false, true}
= 6 cells / 12 Go+Python parity executions, plus 1 legacy control cell.
"""
import argparse, hashlib, json, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
R23 = HERE.parent / "r23"
R16 = HERE.parent / "r16" / "fixtures"
sys.path.insert(0, str(R23))
from oracle import compute as oracle_compute  # noqa: E402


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
    out = subprocess.check_output(
        [go_binary, str(p), str(prof_path)],
        text=True, timeout=120)
    return json.loads(out)


def paired(go_binary, sc, profs, prof_path, tmp, label):
    got = go_compute(go_binary, sc, prof_path, tmp)
    expected = oracle_compute(sc, profs)
    if got != expected:
        raise AssertionError(f"Go/Python parity failure in {label}")
    return got


def row(cid, sc, res):
    causes = {"inheritance": 0, "emergent": 0, "transfer": 0, "carriage": 0}
    recvs = {"transmission": 0, "carriage": 0}
    for e in res["events"]:
        if e["type"] == "TECH_UNLOCK" and e.get("cause") in causes:
            causes[e["cause"]] += 1
        elif e["type"] == "TECH_RECEIVE":
            c = e.get("carrier", "transmission")
            if c in recvs:
                recvs[c] += 1
    return {"cell": cid, "spread_mode": sc["spread_mode"],
            "carrier_mode": sc.get("carrier_mode", "both"),
            "dependency_carriage": sc.get("dependency_carriage", False),
            "settled": res["settled"], "matured": res["matured"],
            "unlock_causes": causes, "tech_receives": recvs,
            "ledger_sha256": digest(res)}


def run(go_binary, out_path):
    geom = json.loads((R16 / "geometry.json").read_text())
    prof_path = R23 / "profiles.json"
    profs = json.loads(prof_path.read_text())
    base = {
        "geometry": geom,
        "branching": True,
        "max_leg_ly": 15.0,
        "speed_c": 1.0,
        "maturation_years": 25.0,
        "launch_interval_years": 10.0,
        "start_year": 2400.0,
        "end_year": 3400.0,
        "propulsion_profile": "fusion-torch",
        "payload_profile": "generation",
        "breakthroughs": [],
        "settlement_lifetime_years": None,
        "failure_rate_per_year": 0.0,
        "scenario_seed": 0,
        "tech_mode": "emergent",
        "tech_tiers_enabled": ["T1", "T2"],
        "research_rate": 1.0,
        "scheduled_unlocks": [],
        "research_priority": [],
        "tech_jitter": False,
    }
    cells = [("legacy-control", {**base, "spread_mode": "legacy"})]
    for cm in ("transmission-only", "carriage-only", "both"):
        for dc in (False, True):
            cid = f"{cm}-dep{'1' if dc else '0'}"
            cells.append((cid, {**base, "spread_mode": "two-carrier",
                                "carrier_mode": cm, "dependency_carriage": dc}))

    rows = []
    executions = 0
    with tempfile.TemporaryDirectory() as tmp:
        for cid, sc in cells:
            res = paired(go_binary, sc, profs, prof_path, tmp, cid)
            executions += 2
            rows.append(row(cid, sc, res))

    by_cell = {r["cell"]: r for r in rows}
    leg = by_cell["legacy-control"]
    fod = by_cell["both-dep0"]
    if (leg["settled"], leg["matured"], leg["unlock_causes"]) != (
            fod["settled"], fod["matured"], fod["unlock_causes"]):
        raise AssertionError("field-only delta gate failed")
    if by_cell["carriage-only-dep0"]["tech_receives"]["transmission"] != 0:
        raise AssertionError("carriage-only emitted transmission TECH_RECEIVE")
    if by_cell["transmission-only-dep0"]["unlock_causes"]["inheritance"] != 0:
        raise AssertionError("transmission-only emitted inheritance TECH_UNLOCK")

    result = {"schema": "public.world-systems.r26-doe-slice1.v1",
              "status": "R26_SLICE1_DOE_PASS",
              "cells": len(rows), "parity_executions": executions,
              "rows": rows}
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print(json.dumps({"status": "R26_SLICE1_DOE_PASS",
                      "cells": len(rows)}, sort_keys=True))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--go", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    run(a.go, a.out)
