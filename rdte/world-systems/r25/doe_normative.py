#!/usr/bin/env python3
"""R26 section 8 Arm E: the normative-spread cells, run in the R25 civ
engine (the section 6 placement: normative packages ride the civ
engine's belief machinery — see r26 RESULTS, slice 4). 2 cells (4
parity executions): one package, two carrier mixes — carriage-only
vs transmission-only — on a seed-payload scenario where the package
protects the one system (G) that only intermediate colonies can
reach.

The designed contrast (design section 8, Arm E): carriage delivers
the practice at the launcher's adherence (1.0, at the gate
threshold), so the intermediate colonies refuse their own launches
to the protected system and it is never settled; transmission
delivers the text at a0 = codification (0.3), and the section 6.2
contact step lifts adopters only part-way (each in-flight duplicate
adds one 0.05 step), so no adopter reaches the gate threshold and
the protected system is settled. The fork record (text_version) and
the adherence state at the horizon are read off the same ledgers.

Hard gates, any failure aborts nonzero and nothing is written as PASS:
  - doe.py reproduces the committed results.json BYTE-FOR-BYTE (gate
    (a): civ off == R23 slice-2; gate (b): resources + drift with no
    normative packages declared).
  - doe_belief.py reproduces the committed results-belief.json
    BYTE-FOR-BYTE (gate (b), belief part: the normative machinery is
    inert when no normative package is declared).
  - Go == Python (parsed-JSON equality) on every Arm E cell.
"""
import argparse, hashlib, importlib.util, json, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from oracle import compute as r25_compute

def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

doe = load_module("r25_doe", HERE / "doe.py")
doe_belief = load_module("r25_doe_belief", HERE / "doe_belief.py")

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

PKG = "norm:protection"
PROTECTED = "G"

def cells(geom):
    sites = {o["id"]: {"capacity_class": "modest"}
             for o in geom["objects"] if o["id"] != geom["origin"]}
    base = {"geometry": geom, "branching": True, "maturation_years": 15,
            "launch_interval_years": 5, "max_leg_ly": 25, "start_year": 2400,
            "end_year": 3400, "propulsion_profile": "legacy-ftl",
            "speed_c": 2, "payload_profile": "seed",
            "breakthroughs": ["ai-childrearing"],
            "tech_mode": "emergent", "tech_tiers_enabled": ["T1", "T2"],
            "civ_mode": "full"}
    decl = {"id": PKG, "codification": 0.3, "enforcement": "institutional",
            "initial_adherence": 1.0, "protects": [PROTECTED]}
    return [
        ("E-carriage", dict(base, civ={"drift_rate": 0.002, "sites": sites,
                                       "normative_packages": [decl],
                                       "normative_carriers": ["carriage"]})),
        ("E-transmission", dict(base, civ={"drift_rate": 0.002, "sites": sites,
                                           "normative_packages": [decl],
                                           "normative_carriers": ["transmission"]})),
    ]

def metrics(got):
    counts = {}
    for e in got["events"]:
        t = e.get("type", "SETTLE")
        counts[t] = counts.get(t, 0) + 1
    refuse = {}
    for e in got["events"]:
        if e.get("type") == "REFUSE":
            k = e.get("refused", "ABSENT") + ":" + e.get("reason", "ABSENT")
            refuse[k] = refuse.get(k, 0) + 1
    adopt_adherence = sorted(e["adherence"] for e in got["events"]
                             if e.get("type") == "ADOPT" and e.get("kind") == "normative")
    forks = [e for e in got["events"] if e.get("type") == "BELIEF_FORK"]
    adherence = {}
    for c in got["colonies"]:
        for pkg, h in (c.get("normative") or {}).items():
            adherence[c["id"]] = h["adherence"]
    settled_ids = sorted(c["id"] for c in got["colonies"])
    return {"events": counts,
            "refuse_by_kind_reason": refuse,
            "normative_adoptions": len(adopt_adherence),
            "adoption_adherence_values": adopt_adherence,
            "transmit_normative": sum(1 for e in got["events"]
                                      if e.get("type") == "TRANSMIT"
                                      and e.get("kind") == "normative"),
            "receive_normative": sum(1 for e in got["events"]
                                     if e.get("type") == "RECEIVE"
                                     and e.get("kind") == "normative"),
            "belief_forks": len(forks),
            "forks_with_text_version": sum(1 for e in forks if "text_version" in e),
            "adherence_at_horizon": adherence,
            "protected_settled": PROTECTED in settled_ids}

def run(go_binary, fixture, profiles_path, civ_path, out_path):
    geom = json.loads(Path(fixture).read_text())
    profs = json.loads(Path(profiles_path).read_text())
    civ = json.loads(Path(civ_path).read_text())
    # ---- hard gates (a) + (b): the committed DOEs, byte-for-byte ----
    with tempfile.TemporaryDirectory() as temp:
        regen = Path(temp) / "results-regen.json"
        doe.run(go_binary, fixture, profiles_path, civ_path, str(regen))
        if regen.read_bytes() != (HERE / "results.json").read_bytes():
            raise AssertionError("GATE FAILURE: doe.py output != committed results.json "
                                 "(no-normative reproduction broken)")
        regen_b = Path(temp) / "results-belief-regen.json"
        doe_belief.run(go_binary, fixture, profiles_path, civ_path, str(regen_b))
        if regen_b.read_bytes() != (HERE / "results-belief.json").read_bytes():
            raise AssertionError("GATE FAILURE: doe_belief.py output != committed "
                                 "results-belief.json (belief-arm reproduction broken)")
    # ---- Arm E cells ----
    rows = []
    with tempfile.TemporaryDirectory() as temp:
        p = Path(temp) / "case.json"
        for cid, sc in cells(geom):
            p.write_text(json.dumps(sc, sort_keys=True))
            got = json.loads(subprocess.check_output(
                [go_binary, str(p), str(profiles_path), str(civ_path)], text=True, timeout=900))
            expected = r25_compute(sc, profs, civ)
            if got != expected:
                raise AssertionError(f"Go/Python parity failure in cell {cid}")
            row = {"cell": cid, "civ_mode": sc.get("civ_mode", "off"),
                   "normative": "on",
                   "carriers": sc["civ"]["normative_carriers"],
                   "drift_rate": sc["civ"]["drift_rate"],
                   "end_year": sc["end_year"],
                   "settled": got["settled"], "matured": got["matured"],
                   "warnings": got.get("warnings", []),
                   "ledger_sha256": digest(got)}
            row.update(metrics(got))
            rows.append(row)
    by_id = {r["cell"]: r for r in rows}
    car, tra = by_id["E-carriage"], by_id["E-transmission"]
    deltas = {
        "protected_system_outcome": {
            "carriage_settled": car["protected_settled"],
            "transmission_settled": tra["protected_settled"],
            "note": "carriage delivers the practice at adherence 1.0 (the "
                    "issuer's declared initial adherence), at the 0.5 gate "
                    "threshold: A and B refuse their own seed launches to "
                    "the protected system and it is never settled. "
                    "Transmission delivers the text at a0 = codification "
                    "0.3; contact steps lift adopters to at most 0.4, "
                    "below the threshold, so the gate never binds and the "
                    "protected system is settled"},
        "normative_launch_refusals": {
            "carriage": car["refuse_by_kind_reason"].get("launch:normative", 0),
            "transmission": tra["refuse_by_kind_reason"].get("launch:normative", 0)},
        "adoption_adherence": {
            "transmission_values": tra["adoption_adherence_values"],
            "carriage_values": car["adoption_adherence_values"],
            "note": "every transmission adoption lands at exactly "
                    "a0 = codification (0.3); carriage has no ADOPT events "
                    "at all — practice arrives by ship or not at all"},
        "contact_step": {
            "transmission_adherence_at_horizon": tra["adherence_at_horizon"],
            "note": "adopters sit above a0 at the horizon by whole "
                    "adherence_contact_step (0.05) increments — the "
                    "in-flight duplicates of section 6.2's contact rule, "
                    "counted off the ledger"},
        "fork_text_version": {
            "carriage_forks": car["belief_forks"],
            "carriage_with_text_version": car["forks_with_text_version"],
            "transmission_forks": tra["belief_forks"],
            "transmission_with_text_version": tra["forks_with_text_version"],
            "note": "codification 0.3 > 0, so every normative fork "
                    "records text_version (the parent variant id)"},
        "carrier_asymmetry": {
            "carriage_transmit_normative": car["transmit_normative"],
            "transmission_transmit_normative": tra["transmit_normative"],
            "note": "measured zero: with carriage the only carrier, no "
                    "normative TRANSMIT is ever sent"}}
    result = {"schema": "public.world-systems.r25-doe-normative.v1",
              "status": "R25_DOE_NORMATIVE_PASS",
              "cells": len(rows), "parity_executions": 2 * len(rows),
              "gates": {"no_normative_reproduction": "doe.py output == committed results.json byte-for-byte (includes the slice-2 civ-off regeneration gate) AND doe_belief.py output == committed results-belief.json byte-for-byte, with the normative machinery in place"},
              "rows": rows, "deltas": deltas}
    Path(out_path).write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print(json.dumps({"status": "R25_DOE_NORMATIVE_PASS", "cells": len(rows)}, sort_keys=True))

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--go", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--fixture", default=str(HERE.parent / "r16" / "fixtures" / "geometry.json"))
    ap.add_argument("--profiles", default=str(HERE / "profiles.json"))
    ap.add_argument("--civ", default=str(HERE / "civ.json"))
    a = ap.parse_args()
    run(a.go, a.fixture, a.profiles, a.civ, a.out)
