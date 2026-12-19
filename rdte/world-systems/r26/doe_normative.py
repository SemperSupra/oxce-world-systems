#!/usr/bin/env python3
"""R26 slice 4 DOE: Arm E — normative packages, carriage-dominance at low
codification, and planetary-protection REFUSE (design: r26 README §6, §8).

Cells (2, each Go/Python paired = 4 parity executions):
  armE-transmission  codification=0.2, carrier_mode=transmission-only (a0=0.2 < 0.5 -> launches)
  armE-carriage      codification=0.2, carrier_mode=carriage-only     (a0=0.9 >= 0.5 -> REFUSE normative)
"""
import argparse
import hashlib
import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
R23 = HERE.parent / "r23"
R16 = HERE.parent / "r16" / "fixtures"
sys.path.insert(0, str(R23))
from oracle import compute as oracle_compute  # noqa: E402

PKGS = [
    {
        "id": "norm:biosphere-protection@v1",
        "codification": 0.2,
        "enforcement": "social",
        "protects_biospheres": True,
        "initial_adherence": 0.9,
    },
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


def xyz(s):
    ra = math.radians(s["ra_deg"])
    dec = math.radians(s["dec_deg"])
    d = s["distance_ly"]
    return (d * math.cos(dec) * math.cos(ra), d * math.cos(dec) * math.sin(ra), d * math.sin(dec))


def row(cid, res, protected):
    refused = [e for e in res["events"] if e["type"] == "REFUSE" and e.get("reason") == "normative"]
    adopts = [e for e in res["events"] if e["type"] == "ADOPT"]
    prot_settled = sum(1 for c in res["colonies"] if c["id"] in protected)
    adherences = [
        c["normative"]["norm:biosphere-protection@v1"]
        for c in res["colonies"]
        if c["id"] != "SOL" and "normative" in c and "norm:biosphere-protection@v1" in c["normative"]
    ]
    mean_adh = round(sum(adherences) / len(adherences), 6) if adherences else 0.0
    return {
        "cell": cid,
        "settled": res["settled"],
        "matured": res["matured"],
        "adopts": len(adopts),
        "normative_refusals": len(refused),
        "protected_settled": prot_settled,
        "mean_daughter_adherence": mean_adh,
        "ledger_sha256": digest(res),
    }


def run(go_binary, out_path):
    geom = json.loads((R16 / "geometry.json").read_text())
    prof_path = R23 / "profiles.json"
    profs = json.loads(prof_path.read_text())
    protected = ["B", "E"]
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
        "payload_profile": "seed",
        "breakthroughs": ["ai-childrearing"],
        "settlement_lifetime_years": None,
        "failure_rate_per_year": 0.0,
        "scenario_seed": 0,
        "tech_mode": "off",
        "spread_mode": "two-carrier",
        "normative_packages": PKGS,
        "protected_systems": protected,
        "normative_transmit_interval": 25.0,
    }

    cells = [
        ("armE-transmission", {**base, "carrier_mode": "transmission-only"}),
        ("armE-carriage",     {**base, "carrier_mode": "carriage-only"}),
    ]

    rows = []
    executions = 0
    with tempfile.TemporaryDirectory() as tmp:
        for cid, sc in cells:
            res = paired(go_binary, sc, profs, prof_path, tmp, cid)
            executions += 2
            rows.append(row(cid, res, set(protected)))

    by_cell = {r["cell"]: r for r in rows}
    if by_cell["armE-transmission"]["normative_refusals"] != 0 or by_cell["armE-transmission"]["protected_settled"] == 0:
        raise AssertionError(f"Arm E transmission gate failed: {by_cell['armE-transmission']}")
    if by_cell["armE-carriage"]["normative_refusals"] == 0 or by_cell["armE-carriage"]["protected_settled"] != 0:
        raise AssertionError(f"Arm E carriage gate failed: {by_cell['armE-carriage']}")

    result = {
        "schema": "public.world-systems.r26-doe-slice4.v1",
        "status": "R26_SLICE4_DOE_PASS",
        "cells": len(rows),
        "parity_executions": executions,
        "rows": rows,
    }
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print(json.dumps({"status": "R26_SLICE4_DOE_PASS", "cells": len(rows)}, sort_keys=True))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--go", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    run(a.go, a.out)
