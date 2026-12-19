#!/usr/bin/env python3
"""R27 slice 3 DOE: emergent polities (POLITY_FOUNDED) + secession_posture +
secession membership transfer in the R24 Sol engine (design: r27 README
section 7, 9, 12 Arm D).

Arm D as designed runs on the R18 interstellar fixture at horizon 1000;
this slice's engine is the Sol engine (matching slices 1-2), so the arm is
realised in-system across the four secession_posture values plus a joint
multi-membership secession cell.

Cells (5, each Go/Python paired = 10 parity executions):
  posture-<p>           meridian-compact at drift_offset=0.60, end_year=2350
                        x {confederal, tolerant, neutral, suppressive} (4 cells)
  joint-secession-2200  joint Mars {meridian 0.5, saffron 0.5} with meridian
                        at drift_offset=0.95, confederal, closed      (1 cell)
"""
import argparse, hashlib, json, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
R24 = HERE.parent / "r24"
sys.path.insert(0, str(R24))
from oracle import compute as oracle_compute, load_fixture  # noqa: E402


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


def row(cid, sc, res):
    secedes = [{"colony": e["colony"], "at": e["at"], "cause": e["cause"]}
               for e in res["events"] if e["type"] == "SECEDE"]
    founded = [{"polity": e["polity"], "parent_polity": e["parent_polity"],
                "colony": e["colony"], "at": e["at"]}
               for e in res["events"] if e["type"] == "POLITY_FOUNDED"]
    emergent_pols = [p for p in res.get("polities", [])
                     if p["polity"].startswith("pol:")]
    return {"cell": cid, "scenario": sc, "settled": res["settled"],
            "matured": res["matured"], "secede_count": len(secedes),
            "secedes": secedes, "polities_founded": founded,
            "emergent_polities": emergent_pols,
            "ledger_sha256": digest(res)}


def run(go_binary, out_path):
    fx = load_fixture(R24 / "sol.json", R24 / "model.json")
    polities_data = json.loads((HERE / "polities.json").read_text())
    fixture = {p["id"]: p for p in
               polities_data["founding_fixture"]["polities"]}
    base = {"payload_profile": "generation", "tech_mode": "emergent",
            "polity_mode": "on"}
    cells = []
    for posture in ("confederal", "tolerant", "neutral", "suppressive"):
        p = json.loads(json.dumps(fixture["meridian-compact"]))
        p["drift_offset"] = 0.60
        p["traits"]["secession_posture"] = posture
        cells.append((f"posture-{posture}",
                      {**base, "end_year": 2350, "polities": [p]}))

    pa = json.loads(json.dumps(fixture["meridian-compact"]))
    pa["drift_offset"] = 0.95
    pa["traits"]["secession_posture"] = "confederal"
    pa["traits"]["diffusion_policy"] = "closed"
    pb = json.loads(json.dumps(fixture["saffron-concord"]))
    decl = [{"to": "mars", "founded_by": [
        {"polity": "meridian-compact", "weight": 0.5},
        {"polity": "saffron-concord", "weight": 0.5}]}]
    cells.append(("joint-secession-2200",
                  {**base, "end_year": 2200, "polities": [pa, pb],
                   "foundings": decl}))

    rows = []
    executions = 0
    with tempfile.TemporaryDirectory() as tmp:
        for cid, sc in cells:
            res = paired(go_binary, sc, fx, R24 / "sol.json",
                         R24 / "model.json", tmp, cid)
            executions += 2
            rows.append(row(cid, sc, res))

    by_cell = {r["cell"]: r for r in rows}
    if not (by_cell["posture-confederal"]["secede_count"]
            > by_cell["posture-tolerant"]["secede_count"]
            > by_cell["posture-neutral"]["secede_count"] == 0):
        raise AssertionError("secession_posture ordering gate failed")

    j = by_cell["joint-secession-2200"]
    pol_mars = next((p for p in j["emergent_polities"]
                     if p["polity"] == "pol:mars"), None)
    if pol_mars is None or pol_mars["traits"]["diffusion_policy"] != "guarded":
        raise AssertionError("joint secession emergent polity check failed")

    result = {"schema": "public.world-systems.r27-doe-slice3.v1",
              "status": "R27_SLICE3_DOE_PASS",
              "cells": len(rows), "parity_executions": executions,
              "rows": rows}
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print(json.dumps({"status": "R27_SLICE3_DOE_PASS",
                      "cells": len(rows)}, sort_keys=True))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--go", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    run(a.go, a.out)
