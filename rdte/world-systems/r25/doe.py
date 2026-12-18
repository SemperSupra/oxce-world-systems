#!/usr/bin/env python3
"""R25 DOE: civilization layer, resources + drift (design section 8 minus
the belief arm D, which is NOT_RUN by name in this slice — it waits on the
R23 meme-payload implementation).

18 cells (2 mandatory controls + Arm A 6 + Arm B 6 + Arm C 4), each
executed by the Go engine and the independent Python oracle (36 parity
executions). Belief cells: 4, NOT_RUN (not counted, not executed).

Hard gates, any failure aborts nonzero and nothing is written as PASS:
  - Go == Python (parsed-JSON equality) on every cell.
  - Backward compatibility (design section 7): re-running the R23 slice-2
    DOE (29 cells) through THIS workcell's implementations with civ off
    reproduces ../r23/results-v2.json BYTE-FOR-BYTE.
  - Acceptance (R23 section 6.5): control-reference == R18 ledger
    (canonical digest), settled 6, target G arrival 2445.5.
  - Zero-range control settles 0.
  - Arm A civ-off 1000 yr ledger digest == the slice-2 committed digest
    for the identical scenario (pair-gen-fusion-emergent).
  - Arm C: every EXPIRE with cause supplier-loss belongs to a colony that
    previously held a DEPEND edge to the hub (SOL) for life-support.
"""
import argparse, hashlib, importlib.util, itertools, json, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from oracle import compute as r25_compute

def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

r18 = load_module("r18_oracle", HERE.parent / "r18" / "oracle.py")

def canon(obj):
    """Canonical JSON with integral floats normalised to ints (as r23/doe.py)."""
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

# ---------------------------------------------------------------- cells
def cells(geom):
    out = []
    def add(cid, sc):
        out.append((cid, sc))
    # Controls (design section 8: the two mandatory R23 controls, civ off)
    ref = {"geometry": geom, "branching": True, "max_leg_ly": 11, "speed_c": 2,
           "maturation_years": 15, "launch_interval_years": 5, "start_year": 2400,
           "end_year": 2470, "propulsion_profile": "legacy-ftl",
           "payload_profile": "legacy-unspecified", "breakthroughs": [],
           "failure_rate_per_year": 0}
    add("control-reference", dict(ref))
    add("control-zero-range", dict(ref, max_leg_ly=0))
    # Arm A — resources on/off vs the slice-2 reference pairing
    base_a = {"geometry": geom, "branching": True, "maturation_years": 15,
              "launch_interval_years": 5, "max_leg_ly": 25, "start_year": 2400,
              "propulsion_profile": "fusion-torch", "payload_profile": "generation",
              "tech_mode": "emergent", "tech_tiers_enabled": ["T1", "T2"]}
    add("A-off-e2900", dict(base_a, end_year=2900))
    add("A-res-e2900", dict(base_a, end_year=2900, civ_mode="resources"))
    add("A-off-e3400", dict(base_a, end_year=3400))
    add("A-res-e3400", dict(base_a, end_year=3400, civ_mode="resources"))
    add("A-res-seed-e3400", dict(base_a, end_year=3400, civ_mode="resources",
                                 payload_profile="seed", breakthroughs=["ai-childrearing"]))
    add("A-res-robotic-e3400", dict(base_a, end_year=3400, civ_mode="resources",
                                    payload_profile="robotic"))
    # Arm B — drift ensemble (resources + drift; belief off: no belief inputs exist)
    for tag, rate, end in itertools.product(("r0.5", "r1", "r2"), (0.001, 0.002, 0.004), (2900, 3400)):
        if (tag, rate) not in (("r0.5", 0.001), ("r1", 0.002), ("r2", 0.004)):
            continue
        add(f"B-{tag}-e{end}", dict(base_a, end_year=end, civ_mode="full",
                                    civ={"drift_rate": rate}))
    # Arm C — supplier cascade, constructed hub-and-spoke (central topology)
    site_ids = [o["id"] for o in geom["objects"] if o["id"] != geom["origin"]]
    for ts, cap in itertools.product((300, None), (2, 5)):
        sites = {sid: {"capacity_class": "substantial",
                       "local_fractions": {"life-support": 0.6}} for sid in site_ids}
        if ts is not None:
            sites[geom["origin"]] = {"lifetime_years": ts}
        add(f"C-ts{ts}-cap{cap}",
            {"geometry": geom, "branching": False, "maturation_years": 15,
             "launch_interval_years": 5, "max_leg_ly": 25, "start_year": 2400,
             "end_year": 3400, "propulsion_profile": "legacy-ftl", "speed_c": 2,
             "payload_profile": "generation", "civ_mode": "resources",
             "civ": {"stock_cap_years": cap, "sites": sites}})
    return out

def metrics(got):
    counts = {}
    causes = {}
    for e in got["events"]:
        t = e.get("type", "SETTLE")
        counts[t] = counts.get(t, 0) + 1
        if t == "EXPIRE":
            c = e.get("cause", "ABSENT")
            causes[c] = causes.get(c, 0) + 1
    launches = [e["depart"] for e in got["events"] if e.get("type") == "SETTLE"]
    unlock_years = {}
    for e in got["events"]:
        if e.get("type") == "TECH_UNLOCK":
            unlock_years.setdefault(e["colony"], []).append(e["at"])
    firsts = [min(v) for v in unlock_years.values()]
    return {"events": counts, "expire_causes": causes,
            "first_launch_year": min(launches) if launches else None,
            "schisms": counts.get("SCHISM", 0), "secessions": counts.get("SECEDE", 0),
            "refusals": counts.get("REFUSE", 0),
            "cascade_size": causes.get("supplier-loss", 0),
            "recovers": counts.get("RECOVER", 0),
            "depend_lost": counts.get("DEPEND_LOST", 0),
            "unlock_spread_years": (max(firsts) - min(firsts)) if len(firsts) > 1 else None,
            "colonies_with_unlocks": len(firsts)}

def run(go_binary, fixture, profiles_path, civ_path, out_path):
    geom = json.loads(Path(fixture).read_text())
    profs = json.loads(Path(profiles_path).read_text())
    civ = json.loads(Path(civ_path).read_text())
    # ---- hard gate: slice-2 regeneration, byte-for-byte, civ off ----
    r23dir = HERE.parent / "r23"
    doe2 = load_module("r23_doe2", r23dir / "doe2.py")
    doe2.r23_compute = lambda sc, pr: r25_compute(sc, pr, civ)
    with tempfile.TemporaryDirectory() as temp:
        wrapper = Path(temp) / "go-wrapper.sh"
        wrapper.write_text("#!/bin/sh\nexec %s \"$@\" %s\n" % (go_binary, civ_path))
        wrapper.chmod(0o755)
        regen = Path(temp) / "results-v2-regen.json"
        doe2.run(str(wrapper), fixture, str(HERE / "profiles.json"), str(regen))
        committed = (r23dir / "results-v2.json").read_bytes()
        if regen.read_bytes() != committed:
            raise AssertionError("BACKWARD-COMPAT GATE FAILURE: slice-2 results-v2.json "
                                 "not reproduced byte-for-byte with civ off")
    # ---- DOE cells ----
    rows = []
    ledgers = {}
    with tempfile.TemporaryDirectory() as temp:
        p = Path(temp) / "case.json"
        for cid, sc in cells(geom):
            p.write_text(json.dumps(sc, sort_keys=True))
            got = json.loads(subprocess.check_output(
                [go_binary, str(p), str(profiles_path), str(civ_path)], text=True, timeout=900))
            expected = r25_compute(sc, profs, civ)
            if got != expected:
                raise AssertionError(f"Go/Python parity failure in cell {cid}")
            ledgers[cid] = got
            row = {"cell": cid, "civ_mode": sc.get("civ_mode", "off"),
                   "propulsion": sc.get("propulsion_profile"),
                   "payload": sc.get("payload_profile"),
                   "tech_mode": sc.get("tech_mode", "off"),
                   "end_year": sc["end_year"],
                   "settled": got["settled"], "matured": got["matured"],
                   "warnings": got.get("warnings", []),
                   "ledger_sha256": digest(got)}
            row.update(metrics(got))
            rows.append(row)
    by_id = {r["cell"]: r for r in rows}
    # ---- acceptance gates ----
    r18_ref = r18.compute({"geometry": geom, "branching": True, "max_leg_ly": 11,
                           "speed_c": 2, "maturation_years": 15,
                           "launch_interval_years": 5, "start_year": 2400,
                           "end_year": 2470})
    if by_id["control-reference"]["ledger_sha256"] != digest(r18_ref):
        raise AssertionError("ACCEPTANCE FAILURE: reference cell != R18 ledger")
    if r18_ref["settled"] != 6:
        raise AssertionError("R18 reference itself does not settle 6")
    g_arr = next(c["arrived"] for c in r18_ref["colonies"] if c["id"] == "G")
    if g_arr != 2445.5:
        raise AssertionError("R18 reference target G arrival != 2445.5")
    if by_id["control-zero-range"]["settled"] != 0:
        raise AssertionError("zero-range control settled > 0")
    v2_rows = {r["cell"]: r for r in json.loads((r23dir / "results-v2.json").read_text())["rows"]}
    if by_id["A-off-e3400"]["ledger_sha256"] != v2_rows["pair-gen-fusion-emergent"]["ledger_sha256"]:
        raise AssertionError("Arm A civ-off 1000 yr ledger != slice-2 pair-gen-fusion-emergent")
    # Arm C structural assertion: supplier-loss deaths held a hub DEPEND edge
    for cid in (c for c in by_id if c.startswith("C-")):
        evs = ledgers[cid]["events"]
        depended = {}
        for i, e in enumerate(evs):
            if e.get("type") == "DEPEND" and e.get("resource") == "life-support":
                depended.setdefault(e["colony"], set()).add(e["supplier"])
        for e in evs:
            if e.get("type") == "EXPIRE" and e.get("cause") == "supplier-loss":
                if geom["origin"] not in depended.get(e["colony"], set()):
                    raise AssertionError(f"{cid}: supplier-loss EXPIRE at {e['colony']} "
                                         "without a prior DEPEND edge to the hub")
    # ---- deltas ----
    deltas = {"arm_a": [], "arm_b": [], "arm_c": []}
    for end in (2900, 3400):
        a, b = by_id[f"A-off-e{end}"], by_id[f"A-res-e{end}"]
        deltas["arm_a"].append({
            "pair": f"generation x fusion-torch e{end}: resources vs off",
            "settled_delta": b["settled"] - a["settled"],
            "matured_delta": b["matured"] - a["matured"],
            "first_launch_delay_years": (None if a["first_launch_year"] is None or
                                         b["first_launch_year"] is None else
                                         b["first_launch_year"] - a["first_launch_year"]),
            "expire_causes_resources": b["expire_causes"]})
    for end in (2900, 3400):
        rs = [by_id[f"B-{t}-e{end}"] for t in ("r0.5", "r1", "r2")]
        deltas["arm_b"].append({
            "horizon_end": end,
            "schisms_by_rate": {t: r["schisms"] for t, r in zip(("0.5x", "1x", "2x"), rs)},
            "secessions_by_rate": {t: r["secessions"] for t, r in zip(("0.5x", "1x", "2x"), rs)},
            "refusals_by_rate": {t: r["refusals"] for t, r in zip(("0.5x", "1x", "2x"), rs)},
            "unlock_spread_years_by_rate": {t: r["unlock_spread_years"] for t, r in zip(("0.5x", "1x", "2x"), rs)}})
    for ts in ("300", "None"):
        for cap in (2, 5):
            r = by_id[f"C-ts{ts}-cap{cap}"]
            deltas["arm_c"].append({"cell": r["cell"], "cascade_size": r["cascade_size"],
                                     "recovers": r["recovers"], "depend_lost": r["depend_lost"],
                                     "expire_causes": r["expire_causes"]})
    result = {"schema": "public.world-systems.r25-doe.v1",
              "status": "R25_DOE_PASS",
              "cells": len(rows), "parity_executions": 2 * len(rows),
              "belief_cells_not_run": 4,
              "gates": {"slice2_regen": "results-v2.json reproduced byte-for-byte with civ off",
                        "acceptance": {"reference_cell": "control-reference == R18 ledger (canonical digest)",
                                       "settled": 6, "target_G_arrival": 2445.5},
                        "arm_a_off_crosscheck": "A-off-e3400 digest == slice-2 pair-gen-fusion-emergent digest"},
              "rows": rows, "deltas": deltas}
    Path(out_path).write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print(json.dumps({"status": "R25_DOE_PASS", "cells": len(rows)}, sort_keys=True))

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--go", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--fixture", default=str(HERE.parent / "r16" / "fixtures" / "geometry.json"))
    ap.add_argument("--profiles", default=str(HERE / "profiles.json"))
    ap.add_argument("--civ", default=str(HERE / "civ.json"))
    a = ap.parse_args()
    run(a.go, a.fixture, a.profiles, a.civ, a.out)
