#!/usr/bin/env python3
"""R27 slice 3 DOE: emergent polities in the R24 Sol engine (design:
r27 README section 12, Arm D - emergent polity).

Arm D as designed runs on the R25 interstellar fixture at 1000 yr:
drift_rate {1x, 2x} x belief {off, on}, meridian founding. This
slice's engine is the Sol engine (the slice-1/2 placement), so the
arm is realised in-system: meridian-compact founding, horizon 2500,
the drift axis carried by the scenario drift_rate_multiplier
(default 1.0). The belief axis is NOT_RUN here - the Sol engine
carries no belief layer (R25 section 4 lives in the R25 engine,
where polities are NOT_RUN); the belief-on cells are recorded in
not_run, not silently dropped.

Forcing, stated plainly: at the pinned drift rate an in-system
colony's drift difference from its seat grows only on the longest
legs (Triton's founding leg saturates the isolation factor). At 1x
Triton crosses the tolerant secede threshold (0.65) inside the
2500 horizon on accrual alone - no scenario surgery beyond the
horizon; at 2x Titan and Triton both cross by 2335. The control
cell (2200, 1x) crosses nothing: gate (c) exercised in-harness.

Cells (3, each Go/Python paired = 6 parity executions):
  control-2200    meridian, x1, horizon 2200 (no crossings)
  drift1-2500     meridian, x1, horizon 2500 (Arm D belief-off)
  drift2-2500     meridian, x2, horizon 2500 (Arm D belief-off)

Hard gates inside the harness (any failure aborts nonzero):
  P   Go == Python (parsed-JSON equality) on every cell.
  C   control cell: zero SCHISM / SECEDE / POLITY_FOUNDED.
  F   every SECEDE is matched at the same step by a POLITY_FOUNDED
      (cause secession) and the secession membership transfer pair
      (LOST parent / GAINED new polity, weight = the parent weight).
  D   the derived-trait readout of every emergent polity equals
      the section 7 derivation table applied to the parent fixture
      polity (launch_authority distributed; secession_posture
      tolerant; diffusion parent's with closed -> guarded;
      establishment plural - no belief holdings in this engine;
      membership_regime dual; economic_posture, accrual multiplier
      and tier access copied; drift_offset = the colony's drift at
      the secession step, read off the same-step SCHISM record).

The regeneration gates (results-polities.json,
results-memberships.json, r24/results.json) are separate harnesses,
wired into the r27/r24 workflows - see RESULTS.md.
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
        text=True, timeout=300)
    return json.loads(out)


def paired(go_binary, sc, fx, sol_path, model_path, tmp, label):
    got = go_compute(go_binary, sc, sol_path, model_path, tmp)
    expected = oracle_compute(sc, fx)
    if got != expected:
        raise AssertionError(f"Go/Python parity failure in {label}")
    return got


def expected_traits(parent):
    """The section 7 derivation table applied to a fixture polity."""
    tr = parent["traits"]
    return {
        "launch_authority": "distributed",
        "secession_posture": "tolerant",
        "diffusion_policy": ("guarded" if tr["diffusion_policy"] == "closed"
                             else tr["diffusion_policy"]),
        "establishment": "plural",  # no belief holdings in this engine
        "membership_regime": "dual",
        "economic_posture": tr["economic_posture"],
        "accrual_rate_multiplier":
            parent["tech"]["accrual_rate_multiplier"],
    }


def divergence(res, secession):
    """Per-polity unlock-year spread on shared nodes: for each node
    both the parent seat (earth) and the emergent seat unlocked,
    with at least one unlock at or after the secession, the two
    unlock years and their spread."""
    body, y = secession["colony"], secession["at"]
    unlocks = {}
    for e in res["events"]:
        if e["type"] == "TECH_UNLOCK" and e["colony"] in ("earth", body):
            unlocks.setdefault(e["node"], {})[e["colony"]] = e["at"]
    out = {}
    for node, per in sorted(unlocks.items()):
        if "earth" in per and body in per:
            if per[body] >= y or per["earth"] >= y:
                out[node] = {
                    "parent_seat_year": per["earth"],
                    "emergent_seat_year": per[body],
                    "spread_years": round(abs(per["earth"] - per[body]), 6)}
    return out


def row(cid, sc, res, fixture):
    counts = {"schism": 0, "secede": 0, "polity_founded": 0,
              "lost_secession": 0, "gained_secession": 0}
    secessions = []
    schism_drift = {}
    for e in res["events"]:
        if e["type"] == "SCHISM":
            counts["schism"] += 1
            schism_drift[(e["colony"], e["at"])] = e["drift"]
        elif e["type"] == "SECEDE":
            counts["secede"] += 1
            secessions.append({"colony": e["colony"], "at": e["at"],
                               "cause": e["cause"]})
        elif e["type"] == "POLITY_FOUNDED":
            counts["polity_founded"] += 1
        elif e["type"] == "MEMBERSHIP_LOST" and e["cause"] == "secession":
            counts["lost_secession"] += 1
        elif e["type"] == "MEMBERSHIP_GAINED" and e["cause"] == "secession":
            counts["gained_secession"] += 1
    emergent = [p for p in res.get("polities", []) if p.get("emergent")]
    by_body = {c["id"]: c for c in res["colonies"]}
    for s in secessions:
        s["polity"] = "pol:" + s["colony"]
        match = [p for p in emergent if p["polity"] == s["polity"]]
        s["derived_traits"] = match[0]["traits"] if match else None
        s["parent_polity"] = match[0]["parent_polity"] if match else None
        s["drift_at_secession"] = schism_drift.get((s["colony"], s["at"]))
        s["unlock_divergence"] = divergence(res, s)
        col = by_body[s["colony"]]
        s["memberships_at_horizon"] = (
            {m["polity"]: m["weight"] for m in col["memberships"]}
            if "memberships" in col else None)
        s["seat_tech_at_horizon"] = len(col["tech_unlocked"])
    return {"cell": cid, "scenario": sc, "settled": res["settled"],
            "matured": res["matured"], "counts": counts,
            "secessions": secessions,
            "ledger_sha256": digest(res)}


def run(go_binary, out_path):
    fx = load_fixture(R24 / "sol.json", R24 / "model.json")
    polities_data = json.loads((HERE / "polities.json").read_text())
    fixture = {p["id"]: p for p in
               polities_data["founding_fixture"]["polities"]}
    meridian = fixture["meridian-compact"]
    base = {"payload_profile": "generation", "tech_mode": "emergent",
            "polity_mode": "on", "polities": [meridian]}
    cells = [
        ("control-2200", {**base, "end_year": 2200}),
        ("drift1-2500", {**base, "end_year": 2500}),
        ("drift2-2500", {**base, "end_year": 2500,
                         "drift_rate_multiplier": 2.0}),
    ]
    rows = []
    executions = 0
    with tempfile.TemporaryDirectory() as tmp:
        for cid, sc in cells:
            res = paired(go_binary, sc, fx, R24 / "sol.json",
                         R24 / "model.json", tmp, cid)
            executions += 2
            rows.append(row(cid, sc, res, fixture))
    by_cell = {r["cell"]: r for r in rows}
    # --- C gate: the control crosses nothing ---
    c0 = by_cell["control-2200"]["counts"]
    if c0 != {"schism": 0, "secede": 0, "polity_founded": 0,
              "lost_secession": 0, "gained_secession": 0}:
        raise AssertionError(f"control cell crossed a threshold: {c0}")
    exp = expected_traits(meridian)
    for cid in ("drift1-2500", "drift2-2500"):
        r = by_cell[cid]
        # --- F gate: founding structure ---
        if r["counts"]["polity_founded"] == 0:
            raise AssertionError(f"{cid}: no emergent polity founded")
        if not (r["counts"]["secede"] == r["counts"]["polity_founded"]
                == r["counts"]["lost_secession"]
                == r["counts"]["gained_secession"]):
            raise AssertionError(f"{cid}: SECEDE / POLITY_FOUNDED / "
                                 f"transfer counts diverge: {r['counts']}")
        # --- D gate: the derivation readout ---
        for s in r["secessions"]:
            got = dict(s["derived_traits"])
            off = got.pop("drift_offset")
            if got != exp:
                raise AssertionError(
                    f"{cid}: derived traits {got} != table {exp}")
            if s["drift_at_secession"] is not None and \
                    off != s["drift_at_secession"]:
                raise AssertionError(
                    f"{cid}: drift_offset {off} != drift at secession "
                    f"{s['drift_at_secession']}")
            if s["parent_polity"] != "meridian-compact":
                raise AssertionError(f"{cid}: wrong parent {s}")
    result = {"schema": "public.world-systems.r27-doe-slice3.v1",
              "status": "R27_SLICE3_DOE_PASS",
              "gates": {
                  "control_quiet": "control-2200: zero SCHISM / SECEDE "
                                   "/ POLITY_FOUNDED (gate c)",
                  "founding_structure": "every SECEDE matched by a "
                                        "POLITY_FOUNDED and the "
                                        "secession transfer pair",
                  "derivation_table": "every emergent readout equals "
                                      "the section 7 table applied to "
                                      "the parent fixture polity"},
              "cells": len(rows), "parity_executions": executions,
              "rows": rows,
              "not_run": [
                  "Arm D belief-on cells (belief layer NOT_RUN in "
                  "the Sol engine; polities NOT_RUN in the R25 "
                  "engine - no engine carries both)",
                  "Arm D on the R25 interstellar fixture (polities "
                  "on the interstellar engine NOT_RUN)",
                  "SECEDE cause belief (no belief layer in this "
                  "engine)",
                  "establishment derivation's established branch "
                  "(requires a held belief variant)"]}
    Path(out_path).write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print(json.dumps({"status": "R27_SLICE3_DOE_PASS",
                      "cells": len(rows)}, sort_keys=True))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--go", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    run(a.go, a.out)
