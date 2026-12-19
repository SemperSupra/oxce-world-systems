#!/usr/bin/env python3
"""R28 DOE: regression and recovery (arms A-D + 2 controls = 20 cells / 40 parity executions).

Design authority: rdte/world-systems/r28/README.md §10 + regression.json.
"""
import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
R25 = HERE.parent / "r25"
R23 = HERE.parent / "r23"
R16 = HERE.parent / "r16" / "fixtures"
sys.path.insert(0, str(R25))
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


def go_compute(go_binary, sc, prof_path, civ_path, tmp):
    p = Path(tmp) / "case.json"
    p.write_text(json.dumps(sc, sort_keys=True))
    out = subprocess.check_output([go_binary, str(p), str(prof_path), str(civ_path)], text=True, timeout=120)
    return json.loads(out)


def paired(go_binary, sc, profs, civ, prof_path, civ_path, tmp, label):
    got = go_compute(go_binary, sc, prof_path, civ_path, tmp)
    expected = oracle_compute(sc, profs, civ)
    if canon(got) != canon(expected):
        raise AssertionError(f"Go/Python parity failure in {label}")
    return got


def row(cid, arm, res):
    lost = [e for e in res["events"] if e["type"] == "TECH_LOST"]
    rem_lost = [e for e in res["events"] if e["type"] == "REMNANT_LOST"]
    recov = [e for e in res["events"] if e["type"] == "TECH_UNLOCK" and e.get("cause") == "recovery"]
    exp_causes = {}
    for e in res["events"]:
        if e["type"] == "EXPIRE":
            c = e.get("cause", "unknown")
            exp_causes[c] = exp_causes.get(c, 0) + 1
    max_depth = 0
    rec_times = []
    for col in res["colonies"]:
        reg = col.get("regression")
        if reg:
            max_depth = max(max_depth, reg.get("max_depth", 0))
            if reg.get("first_lapse_year") is not None and reg.get("recovered_year") is not None:
                rec_times.append(round(reg["recovered_year"] - reg["first_lapse_year"], 6))
    return {
        "arm": arm,
        "cell": cid,
        "settled": res["settled"],
        "matured": res["matured"],
        "tech_lost": len(lost),
        "remnant_lost": len(rem_lost),
        "recoveries": len(recov),
        "max_depth": max_depth,
        "recovery_times": rec_times,
        "expire_causes": exp_causes,
        "ledger_sha256": digest(res),
    }


def run(go_binary, out_path):
    geom = json.loads((R16 / "geometry.json").read_text())
    prof_path = R23 / "profiles.json"
    civ_path = R25 / "civ.json"
    profs = json.loads(prof_path.read_text())
    civ = json.loads(civ_path.read_text())

    base = {
        "geometry": geom,
        "branching": True,
        "max_leg_ly": 11.0,
        "speed_c": 2.0,
        "maturation_years": 15.0,
        "launch_interval_years": 5.0,
        "start_year": 2400.0,
        "end_year": 2800.0,
        "propulsion_profile": "legacy-ftl",
        "payload_profile": "generation",
        "breakthroughs": [],
        "settlement_lifetime_years": None,
        "failure_rate_per_year": 0.0,
        "scenario_seed": 0,
        "tech_mode": "emergent",
        "tech_tiers_enabled": ["T1", "T2"],
        "research_rate": 5.0,
        "civ_mode": "full",
        "civ": {"drift_rate": 0.0005, "stock_cap_years": 5.0, "sites": {}},
        "regression_mode": "on",
    }

    cells = []
    # Arm A: severed spoke (4 cells)
    for cap in (2.0, 5.0):
        for ind in (0.05, 0.8):
            cid = f"armA-cap{int(cap)}-ind{ind}"
            sc = {
                **base,
                "civ": {
                    "drift_rate": 0.0005,
                    "stock_cap_years": cap,
                    "sites": {
                        "SOL": {"lifetime_years": 300.0},
                        "A": {"local_fractions": {"industry": ind}},
                    },
                },
            }
            cells.append(("A", cid, sc))

    # Arm B: isolated frontier (6 cells)
    for up in (0.5, 1.0, 2.0):
        for end in (1000.0, 3400.0):
            cid = f"armB-up{up}-end{int(end)}"
            sc = {
                **base,
                "end_year": 2400.0 + end,
                "upkeep_scale": up,
                "civ": {
                    "drift_rate": 0.0005,
                    "stock_cap_years": 2.0,
                    "sites": {"A": {"local_fractions": {"industry": 0.05}}},
                },
            }
            cells.append(("B", cid, sc))

    # Arm C: overshoot (4 cells)
    for rem in (True, False):
        for cap_cls in ("modest", "marginal"):
            cid = f"armC-rem{str(rem).lower()}-{cap_cls}"
            sc = {
                **base,
                "remnants_enabled": rem,
                "civ": {
                    "drift_rate": 0.0005,
                    "stock_cap_years": 2.0,
                    "sites": {"A": {"capacity_class": cap_cls, "local_fractions": {"industry": 0.05}}},
                },
            }
            cells.append(("C", cid, sc))

    # Arm D: reconnection (4 cells)
    for rem in (True, False):
        for diff in (True, False):
            cid = f"armD-rem{str(rem).lower()}-diff{str(diff).lower()}"
            sc = {
                **base,
                "remnants_enabled": rem,
                "research_rate": 5.0 if diff else 2.5,
                "upkeep_scale": 50.0,
                "civ": {
                    "drift_rate": 0.0005,
                    "stock_cap_years": 1.0,
                    "sites": {"A": {"local_fractions": {"industry": 0.05}}},
                },
            }
            cells.append(("D", cid, sc))

    # Controls (2 cells, regression off)
    cells.append(("control", "ctrl-regression-off-r25", {**base, "regression_mode": "off"}))
    cells.append(("control", "ctrl-regression-off-r23", {
        **base, "civ_mode": "off", "civ": None, "regression_mode": "off", "end_year": 2500.0
    }))

    rows = []
    executions = 0
    with tempfile.TemporaryDirectory() as tmp:
        for arm, cid, sc in cells:
            res = paired(go_binary, sc, profs, civ, prof_path, civ_path, tmp, cid)
            executions += 2
            rows.append(row(cid, arm, res))

    result = {
        "schema": "public.world-systems.r28-doe.v1",
        "status": "R28_DOE_PASS",
        "cells": len(rows),
        "parity_executions": executions,
        "rows": rows,
    }
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print(json.dumps({"status": "R28_DOE_PASS", "cells": len(rows), "executions": executions}, sort_keys=True))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--go", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    run(a.go, a.out)
