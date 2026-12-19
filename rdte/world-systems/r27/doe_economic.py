#!/usr/bin/env python3
"""R27 slice 4 DOE: economic postures in the R24 Sol engine (design:
r27 README section 5, DOE sketch section 12 Arm E).

Arm E as designed runs on R25 Arm C's constructed hub-and-spoke
cascade in the R25 engine - cascade size, RECOVER counts, DEPEND
polity composition. That arm is NOT_RUN here: the Sol engine carries
no R25 section 2 laws (no resources, stocks, or DEPEND edges), and
polities are NOT_RUN in the R25 engine, so no landed engine carries
both the polity layer and the section 2 laws. This harness is the
in-system realisation of the one section 5 parameter whose target
law the Sol engine DOES carry: the disclosed exception - the
commons posture zeroing the R25 section 3.2 competition driver for
commons-commons primary pairs (here, the launch clause in
relations_target).

Scenario: the founding fixture (4 archetype polities), horizon
2200, with the helios-directorate posture varied. The competition
geometry is forced by ship failure (failure_rate_per_year 0.25):
losses free callisto for a re-launch, and the helios seat /
ganymede pair meets the launch clause (both launched to callisto
within one launch interval). The control rate (0.0) never fires
the clause.

Cells (8, each Go/Python paired = 16 parity executions):
  {planned, market, autarkic, commons} x failure {0.25, 0.0},
  cell ids econ-<posture>-f<rate>.

Hard gates inside the harness (any failure aborts nonzero):
  P   Go == Python (parsed-JSON equality) on every cell.
  E   exception: at 0.25 the commons cell's firing-pair relations
      exceed the planned cell's, while events and colonies are
      identical between the two cells.
  N   section-2 neutrality: at 0.25 the planned, market and
      autarkic cells are canon-identical outright (their section 5
      parameters target laws this engine does not carry).
  C   control: at 0.0 all four cells are canon-identical (the
      clause never fires; the exception is inert).
"""
import argparse, copy, hashlib, json, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
R24 = HERE.parent / "r24"
sys.path.insert(0, str(R24))
from oracle import compute as oracle_compute, load_fixture  # noqa: E402

POSTURES = ["planned", "market", "autarkic", "commons"]
RATES = [0.25, 0.0]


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
        text=True, timeout=300)
    return json.loads(out)


def paired(go_binary, sc, fx, sol_path, model_path, tmp, label):
    got = go_compute(go_binary, sc, sol_path, model_path, tmp)
    expected = oracle_compute(sc, fx)
    if got != expected:
        raise AssertionError(f"Go/Python parity failure in {label}")
    return got


def firing_pair_r(res):
    """Relations of the helios seat / ganymede pair - the pair that
    meets the section 3.2 launch competition clause in this
    scenario (both launched to callisto within one interval).
    Returns None where the pair never registers contact (the
    failure-0.0 control geometry, where ganymede is founded by a
    different line and the pair does not exist)."""
    for x in res.get("relations", []):
        if {x["a"], x["b"]} == {"earth", "ganymede"} \
                and x["a_polity"] == "helios-directorate" \
                and x["b_polity"] == "helios-directorate":
            return x["r"]
    return None


def scenario(fixture, posture, rate):
    ps = copy.deepcopy(fixture)
    for p in ps:
        if p["id"] == "helios-directorate":
            p["traits"]["economic_posture"] = posture
    return {"end_year": 2200, "polity_mode": "on", "polities": ps,
            "failure_rate_per_year": rate}


def run(go_binary, out_path):
    fx = load_fixture(R24 / "sol.json", R24 / "model.json")
    polities_data = json.loads((HERE / "polities.json").read_text())
    fixture = polities_data["founding_fixture"]["polities"]
    rows = []
    results = {}
    executions = 0
    with tempfile.TemporaryDirectory() as tmp:
        for posture in POSTURES:
            for rate in RATES:
                cid = f"econ-{posture}-f{rate}"
                sc = scenario(fixture, posture, rate)
                res = paired(go_binary, sc, fx, R24 / "sol.json",
                             R24 / "model.json", tmp, cid)
                executions += 2
                results[cid] = res
                rows.append({
                    "cell": cid, "posture": posture,
                    "failure_rate_per_year": rate,
                    "settled": res["settled"],
                    "firing_pair_relations": firing_pair_r(res),
                    "relations_sha256": digest(res.get("relations", [])),
                    "polity_relations_sha256":
                        digest(res.get("polity_relations", [])),
                    "events_sha256": digest(res["events"]),
                    "ledger_sha256": digest(res)})
    by = {r["cell"]: r for r in rows}
    # --- E gate: the exception bites on the firing pair, and only
    # on relations.
    pc = results["econ-planned-f0.25"]
    cc = results["econ-commons-f0.25"]
    if not (firing_pair_r(cc) > firing_pair_r(pc)):
        raise AssertionError("commons exception did not lift the "
                             "firing pair's relations")
    if cc["events"] != pc["events"] or cc["colonies"] != pc["colonies"]:
        raise AssertionError("commons exception changed events or "
                             "colonies, not just relations")
    # --- N gate: the section 2 postures are indistinguishable here.
    for other in ("market", "autarkic"):
        if canon(results[f"econ-{other}-f0.25"]) != canon(pc):
            raise AssertionError(f"{other} cell differs from planned "
                                 "in the Sol engine")
    # --- C gate: control rate - the clause never fires.
    ref = canon(results["econ-planned-f0.0"])
    for posture in POSTURES:
        if canon(results[f"econ-{posture}-f0.0"]) != ref:
            raise AssertionError(f"control cell econ-{posture}-f0.0 "
                                 "differs from planned control")
    result = {"schema": "public.world-systems.r27-doe-slice4.v1",
              "status": "R27_SLICE4_DOE_PASS",
              "gates": {
                  "exception_bites": "econ-commons-f0.25 firing-pair "
                                     "relations above econ-planned-"
                                     "f0.25, events and colonies "
                                     "identical",
                  "section2_neutrality": "planned == market == "
                                         "autarkic canon-identical "
                                         "at failure 0.25",
                  "control_inert": "all four postures canon-"
                                   "identical at failure 0.0"},
              "cells": len(rows), "parity_executions": executions,
              "rows": rows,
              "not_run": [
                  "Arm E as designed (R25 Arm C cascade: cascade "
                  "size, RECOVER counts, DEPEND composition) - the "
                  "R25 section 2 laws live in the R25 engine, where "
                  "polities are NOT_RUN; no landed engine carries "
                  "both",
                  "section 5 parameters on R25 section 2 laws "
                  "(production multipliers, stock cap, life-support "
                  "export margin, local-fraction bonus, supplier "
                  "selection incl. planned's same-polity-first "
                  "order and autarkic's cross-polity ban) in any "
                  "engine",
                  "primary-flip posture change as a DOE cell (the "
                  "posture is read from the colony's current "
                  "primary at every relations evaluation, so a "
                  "turnover flip changes it by construction; no "
                  "committed fixture both flips a primary and "
                  "meets the competition clause)",
                  "interstellar (R25-engine) posture application",
                  "reverse export control; belief/official-package "
                  "parameters; warfare"]}
    Path(out_path).write_text(json.dumps(result, sort_keys=True,
                                         indent=2) + "\n")
    print(json.dumps({"status": "R27_SLICE4_DOE_PASS",
                      "cells": len(rows)}, sort_keys=True))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--go", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    run(a.go, a.out)
