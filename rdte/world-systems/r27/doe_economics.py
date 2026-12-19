#!/usr/bin/env python3
"""R27 slice 4 DOE: economic_posture + R25 resource/dependency laws in the
R24 Sol engine (design: r27 README section 5, section 12 Arm E).

Cells (4, each Go/Python paired = 8 parity executions):
  posture-{market, planned, autarkic, commons}
    meridian-compact + saffron-concord with deficit frontier bodies
    (body_local_fractions {mars: 0.3, moon: 0.3, venus: 0.3}) and
    economic_mode="on".

Hard gates:
  P    Go == Python (parsed-JSON equality) on every cell.
  AUT  autarkic cell has zero cross-polity DEPEND edges at horizon.
  PLN  planned cell prefers same-primary-polity suppliers over foreign ones.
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
    deps = res.get("dependencies", [])
    cross = sum(1 for d in deps if d["colony_polity"] != d["supplier_polity"])
    counts = {t: 0 for t in ("DEPEND", "DEPEND_LOST", "DECLINE", "RECOVER")}
    for e in res["events"]:
        if e["type"] in counts:
            counts[e["type"]] += 1
    return {"cell": cid, "scenario": sc, "settled": res["settled"],
            "matured": res["matured"], "dependencies": deps,
            "cross_polity_dependencies": cross, "economic_events": counts,
            "ledger_sha256": digest(res)}


def run(go_binary, out_path):
    fx = load_fixture(R24 / "sol.json", R24 / "model.json")
    polities_data = json.loads((HERE / "polities.json").read_text())
    fixture = {p["id"]: p for p in
               polities_data["founding_fixture"]["polities"]}
    cells = []
    for posture in ("market", "planned", "autarkic", "commons"):
        pm = json.loads(json.dumps(fixture["meridian-compact"]))
        ps = json.loads(json.dumps(fixture["saffron-concord"]))
        pm["traits"]["economic_posture"] = posture
        ps["traits"]["economic_posture"] = ("commons" if posture == "commons"
                                            else "neutral")
        sc = {"end_year": 2120, "payload_profile": "generation",
              "tech_mode": "emergent", "polity_mode": "on",
              "economic_mode": "on", "polities": [pm, ps],
              "foundings": [{"to": "mars", "founded_by": [
                  {"polity": "meridian-compact", "weight": 0.9},
                  {"polity": "saffron-concord", "weight": 0.1}]}],
              "body_local_fractions": {"mars": 0.3, "moon": 0.3, "venus": 0.3}}
        cells.append((f"posture-{posture}", sc))

    rows = []
    executions = 0
    with tempfile.TemporaryDirectory() as tmp:
        for cid, sc in cells:
            res = paired(go_binary, sc, fx, R24 / "sol.json",
                         R24 / "model.json", tmp, cid)
            executions += 2
            rows.append(row(cid, sc, res))

    by_cell = {r["cell"]: r for r in rows}
    if by_cell["posture-autarkic"]["cross_polity_dependencies"] != 0:
        raise AssertionError("autarkic cell has cross-polity DEPEND edges")
    if by_cell["posture-planned"]["cross_polity_dependencies"] != 0:
        raise AssertionError("planned cell failed same-polity-first selection")

    result = {"schema": "public.world-systems.r27-doe-slice4.v1",
              "status": "R27_SLICE4_DOE_PASS",
              "cells": len(rows), "parity_executions": executions,
              "rows": rows}
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print(json.dumps({"status": "R27_SLICE4_DOE_PASS",
                      "cells": len(rows)}, sort_keys=True))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--go", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    run(a.go, a.out)
