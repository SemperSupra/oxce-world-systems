#!/usr/bin/env python3
"""R27 slice 2 DOE: overlapping memberships + weight dynamics in the
R24 Sol engine (design: r27 README section 12, Arm B - overlap
composition).

Arm B as designed runs on the R18 interstellar fixture at horizons
500/1000; this slice's engine is the Sol engine (the slice-1
placement), so the arm is realised in-system with the same comparison
structure and the Sol horizon grid (2100/2200). The interstellar
realisation remains NOT_RUN (see RESULTS.md).

Cells (7, each Go/Python paired = 14 parity executions):
  solo siblings   meridian-compact solo, saffron-concord solo,
                  x horizons {2100, 2200}                    (4 cells)
  joint founding  both polities + a Mars founding declaration
                  {meridian 0.5, saffron 0.5} x {2100, 2200}  (2 cells)
  contact         all four fixture polities + the same Mars
                  declaration, horizon 2200                   (1 cell)

Hard gates inside the harness (any failure aborts nonzero):
  P   Go == Python (parsed-JSON equality) on every cell.
  ISO the joint-2200 Mars memberships equal the founding mix
      EXACTLY ({0.5, 0.5}) and no turnover-cause membership event
      touches Mars: its Earth contact is the two contributor seats,
      whose pure vectors average back to the founding shares - the
      symmetric-neighbourhood case of the section 3.4 isolation
      invariant, exercised end-to-end. (The empty-neighbourhood case
      is unit-tested directly in both engines.)
  CON the contact cell's Mars memberships differ from the founding
      mix: four seats make the contact mix four-way, so the shares
      cannot survive contact.

The slice-1 regeneration gate (results-polities.json) and the R24
36-cell regeneration gate (r24/results.json) are separate harnesses;
both are wired into the r27/r24 workflows and were re-run for this
slice - see RESULTS.md.
"""
import argparse, hashlib, json, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
R24 = HERE.parent / "r24"
sys.path.insert(0, str(R24))
from oracle import compute as oracle_compute, load_fixture  # noqa: E402

FOUNDING_MIX = {"meridian-compact": 0.5, "saffron-concord": 0.5}
DECL = [{"to": "mars", "founded_by": [
    {"polity": "meridian-compact", "weight": 0.5},
    {"polity": "saffron-concord", "weight": 0.5}]}]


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


def mars_row(res):
    mars = next((c for c in res["colonies"] if c["id"] == "mars"), None)
    if mars is None:
        return None
    arr_tech = sorted({e["node"] for e in res["events"]
                       if e["type"] == "TECH_UNLOCK"
                       and e["cause"] == "inheritance"
                       and e["colony"] == "mars"
                       and e["at"] == mars["arrived"]})
    mix = None
    if "memberships" in mars:
        mix = {m["polity"]: m["weight"] for m in mars["memberships"]}
    return {"arrived": mars["arrived"], "mature": mars["mature"],
            "arrival_tech": arr_tech,
            "horizon_tech_count": len(mars["tech_unlocked"]),
            "memberships": mix,
            "drift": mars.get("drift"),
            "primary": mars.get("polity")}


def row(cid, sc, res):
    counts = {"gained_founding": 0, "gained_turnover": 0, "lost_turnover": 0}
    mars_turnover = 0
    for e in res["events"]:
        if e["type"] == "MEMBERSHIP_GAINED" and e["cause"] == "founding":
            counts["gained_founding"] += 1
        elif e["type"] == "MEMBERSHIP_GAINED" and e["cause"] == "turnover":
            counts["gained_turnover"] += 1
            if e["colony"] == "mars":
                mars_turnover += 1
        elif e["type"] == "MEMBERSHIP_LOST" and e["cause"] == "turnover":
            counts["lost_turnover"] += 1
            if e["colony"] == "mars":
                mars_turnover += 1
    return {"cell": cid, "scenario": sc, "settled": res["settled"],
            "matured": res["matured"], "mars": mars_row(res),
            "membership_events": counts,
            "mars_turnover_events": mars_turnover,
            "ledger_sha256": digest(res)}


def run(go_binary, out_path):
    fx = load_fixture(R24 / "sol.json", R24 / "model.json")
    polities_data = json.loads((HERE / "polities.json").read_text())
    fixture = {p["id"]: p for p in
               polities_data["founding_fixture"]["polities"]}
    base = {"payload_profile": "generation", "tech_mode": "emergent",
            "polity_mode": "on"}
    cells = []
    for pid in ("meridian-compact", "saffron-concord"):
        for h in (2100, 2200):
            cells.append((f"solo-{pid}-{h}",
                          {**base, "end_year": h,
                           "polities": [fixture[pid]]}))
    for h in (2100, 2200):
        cells.append((f"joint-{h}",
                      {**base, "end_year": h,
                       "polities": [fixture["meridian-compact"],
                                    fixture["saffron-concord"]],
                       "foundings": DECL}))
    cells.append(("contact-2200",
                  {**base, "end_year": 2200,
                   "polities": [fixture[p] for p in
                                ("meridian-compact", "helios-directorate",
                                 "saffron-concord", "kestrel-autarky")],
                   "foundings": DECL}))
    rows = []
    executions = 0
    with tempfile.TemporaryDirectory() as tmp:
        for cid, sc in cells:
            res = paired(go_binary, sc, fx, R24 / "sol.json",
                         R24 / "model.json", tmp, cid)
            executions += 2
            rows.append(row(cid, sc, res))
    by_cell = {r["cell"]: r for r in rows}
    # --- ISO gate ---
    j = by_cell["joint-2200"]["mars"]
    if j["memberships"] != FOUNDING_MIX:
        raise AssertionError(
            f"isolation invariant failed: joint-2200 Mars memberships "
            f"{j['memberships']} != founding mix {FOUNDING_MIX}")
    if by_cell["joint-2200"]["mars_turnover_events"] != 0:
        raise AssertionError("turnover events touched the joint Mars colony")
    # --- CON gate ---
    c = by_cell["contact-2200"]["mars"]
    if c["memberships"] == FOUNDING_MIX:
        raise AssertionError("contact cell left the founding mix untouched")
    # --- carried-set advantage (joint vs each solo sibling, by horizon) ---
    advantage = {}
    for h in (2100, 2200):
        jt = set(by_cell[f"joint-{h}"]["mars"]["arrival_tech"])
        advantage[str(h)] = {
            pid: sorted(jt - set(by_cell[f"solo-{pid}-{h}"]
                                 ["mars"]["arrival_tech"]))
            for pid in ("meridian-compact", "saffron-concord")}
    result = {"schema": "public.world-systems.r27-doe-slice2.v1",
              "status": "R27_SLICE2_DOE_PASS",
              "gates": {"isolation_invariant": "joint-2200 Mars "
                        "memberships == founding mix exactly; zero "
                        "turnover events on Mars",
                        "contact_moves": "contact-2200 Mars memberships "
                        "!= founding mix"},
              "cells": len(rows), "parity_executions": executions,
              "rows": rows,
              "carried_advantage_joint_vs_solo": advantage,
              "not_run": ["Arm B on the R18 interstellar fixture "
                          "(R23/R25 lineage engine)",
                          "Arm C embargo (interstellar fixture)",
                          "Arm D emergent polity (SECEDE-founded "
                          "polities)",
                          "Arm E economic traits (R25 resource laws)"]}
    Path(out_path).write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print(json.dumps({"status": "R27_SLICE2_DOE_PASS",
                      "cells": len(rows)}, sort_keys=True))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--go", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    run(a.go, a.out)
