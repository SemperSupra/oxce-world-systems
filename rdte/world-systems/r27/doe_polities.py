#!/usr/bin/env python3
"""R27 slice 1 DOE: founding polities + per-polity tech in the R24 Sol
engine (design: r27 README section 12, Arm A; the reduction gates of
section 11 run as cells, per the sketch's controls note).

Gates (hard; any failure aborts nonzero, nothing is written as PASS):
  G1  reduction identity - two committed R24 DOE cells (the main-grid
      reference cell and the T1 control cell) re-run with the neutral
      single-polity template: output identical to the plain run in both
      engines, and the ledger digest equals the committed
      rdte/world-systems/r24/results.json row digest.
  G2  Go == Python (parsed-JSON equality) on every cell, gates included.

Arm A - asymmetric starts (6 cells): the earth-start fixture polities
{meridian-compact, helios-directorate, saffron-concord} x destinations
{mars, titan}, each polity founding solo, horizon 2200, payload
generation, tech_mode emergent, seed 0, start 2025, scenario tiers full
(so each polity's own tier_access is the binding constraint). The
destination axis is a metric focus, not a scenario restriction: the Sol
engine has no target-restriction input and slice 1 invents none, so the
two cells of a polity share one ledger digest by construction.

Arms B-E of the section 12 sketch are NOT_RUN in this slice (overlap,
embargo on the interstellar fixture, emergent polities, economic
traits) - see RESULTS.md.
"""
import argparse, hashlib, json, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
R24 = HERE.parent / "r24"
sys.path.insert(0, str(R24))
from oracle import compute as oracle_compute, load_fixture  # noqa: E402
import doe as r24doe  # noqa: E402

NEUTRAL_POLITY = {"id": "neutral-single", "seat": "earth",
                  "drift_offset": 0.0,
                  "tech": {"unlocked": ["reusable-heavy-lift"],
                           "tier_access": ["T1", "T2", "T3"],
                           "accrual_rate_multiplier": 1.0,
                           "research_priority": []},
                  "traits": {"diffusion_policy": "open",
                             "launch_authority": "federal",
                             "secession_posture": "neutral",
                             "establishment": "none",
                             "membership_regime": "open",
                             "economic_posture": "neutral"},
                  "belief": {"official_package": None}}

ARM_A_POLITIES = ["meridian-compact", "helios-directorate", "saffron-concord"]
ARM_A_DESTINATIONS = ["mars", "titan"]
TRACKED_NODES = ["closed-loop-eclss", "isru-propellant"]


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


def go_compute(go_binary, sc, sol_path, model_path, tmp):
    p = Path(tmp) / "case.json"
    p.write_text(json.dumps(sc, sort_keys=True))
    out = subprocess.check_output(
        [go_binary, str(p), str(sol_path), str(model_path)],
        text=True, timeout=120)
    return json.loads(out)


def paired(go_binary, sc, fx, sol_path, model_path, tmp, label):
    got = go_compute(go_binary, sc, sol_path, model_path, tmp)
    expected = oracle_compute(sc, fx)
    if got != expected:
        raise AssertionError(f"Go/Python parity failure in {label}")
    return got


def seat_unlock_years(res):
    """Earliest post-founding TECH_UNLOCK at the seat per tracked node.
    Founding holdings emit no unlock event; they are reported separately
    in seat_founding_holdings, and seat_holds_years folds the two."""
    years = {}
    for e in res["events"]:
        if e["type"] == "TECH_UNLOCK" and e["colony"] == "earth" \
                and e["node"] in TRACKED_NODES:
            years.setdefault(e["node"], e["at"])
    return {n: years.get(n) for n in TRACKED_NODES}


def line_research_years(res):
    """Earliest non-inheritance TECH_UNLOCK per tracked node anywhere in
    the polity's line: when the node was first researched or received,
    as opposed to carried at a founding."""
    years = {}
    for e in res["events"]:
        if e["type"] == "TECH_UNLOCK" and e["cause"] != "inheritance" \
                and e["node"] in TRACKED_NODES:
            years.setdefault(e["node"], e["at"])
    return {n: years.get(n) for n in TRACKED_NODES}


def arm_a_row(cid, sc, polity, dest, res):
    per_body = {}
    for c in res["colonies"]:
        if c["id"] == "earth":
            continue
        per_body[c["id"]] = {"arrived": c["arrived"], "mature": c["mature"],
                             "is_origin": c["is_origin"]}
    counts = {}
    for e in res["events"]:
        counts[e["type"]] = counts.get(e["type"], 0) + 1
    d = per_body.get(dest, {})
    founding = {n: n in sc["polities"][0]["tech"]["unlocked"]
                for n in TRACKED_NODES}
    unlocks = seat_unlock_years(res)
    holds = {n: (res["start_year"] if founding[n] else unlocks[n])
             for n in TRACKED_NODES}
    return {"cell": cid, "scenario": sc, "polity": polity,
            "destination": dest, "settled": res["settled"],
            "matured": res["matured"], "per_body": per_body,
            "destination_first_settlement": d.get("arrived"),
            "destination_first_maturation": d.get("mature"),
            "seat_founding_holdings": founding,
            "seat_unlock_years": unlocks,
            "seat_holds_years": holds,
            "line_research_years": line_research_years(res),
            "events": counts, "ledger_sha256": digest(res)}


def run(go_binary, out_path):
    fx = load_fixture(R24 / "sol.json", R24 / "model.json")
    polities_data = json.loads((HERE / "polities.json").read_text())
    fixture = {p["id"]: p for p in
               polities_data["founding_fixture"]["polities"]}
    committed = {r["cell"]: r for r in
                 json.loads((R24 / "results.json").read_text())["rows"]}
    r24_cells = dict(r24doe.cells())
    gates = []
    rows = []
    executions = 0
    with tempfile.TemporaryDirectory() as tmp:
        # --- G1: the section 11 reduction, as cells ---
        for cid in ("main-t123-best-2200", "main-t1-chem-2200"):
            sc = dict(r24_cells[cid])
            red = {**sc, "polity_mode": "on", "polities": [NEUTRAL_POLITY]}
            plain = paired(go_binary, sc, fx, R24 / "sol.json",
                           R24 / "model.json", tmp, cid + " plain")
            red_res = paired(go_binary, red, fx, R24 / "sol.json",
                             R24 / "model.json", tmp, cid + " reduction")
            executions += 4
            if red_res != plain:
                raise AssertionError(
                    f"reduction identity failure in cell {cid}: the "
                    "neutral single-polity run differs from the plain run")
            if digest(plain) != committed[cid]["ledger_sha256"]:
                raise AssertionError(
                    f"committed digest mismatch in cell {cid}")
            gates.append({"cell": cid, "plain_sha256": digest(plain),
                          "reduction_sha256": digest(red_res),
                          "committed_sha256": committed[cid]["ledger_sha256"],
                          "identical": True})
        # --- Arm A: asymmetric starts ---
        for pid in ARM_A_POLITIES:
            sc = {"payload_profile": "generation", "tech_mode": "emergent",
                  "end_year": 2200, "polity_mode": "on",
                  "polities": [fixture[pid]]}
            res = paired(go_binary, sc, fx, R24 / "sol.json",
                         R24 / "model.json", tmp, "armA-" + pid)
            executions += 2
            for dest in ARM_A_DESTINATIONS:
                rows.append(arm_a_row(f"armA-{pid}-{dest}", sc, pid, dest, res))
    result = {"schema": "public.world-systems.r27-doe.v1",
              "status": "R27_SLICE1_DOE_PASS",
              "gate": {"name": "single-polity reduction (design section 11)",
                       "cells": gates},
              "cells": len(rows), "parity_executions": executions,
              "rows": rows,
              "not_run": ["Arm B overlap composition (multi-membership)",
                          "Arm C embargo (interstellar fixture)",
                          "Arm D emergent polity (SECEDE-founded polities)",
                          "Arm E economic traits (R25 resource laws)"]}
    Path(out_path).write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print(json.dumps({"status": "R27_SLICE1_DOE_PASS",
                      "cells": len(rows), "gate_cells": len(gates)},
                     sort_keys=True))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--go", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    run(a.go, a.out)
