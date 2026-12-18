#!/usr/bin/env python3
"""Fail-closed independent whole-trace comparator and effect summary; stdlib only."""
from __future__ import annotations
import collections
import hashlib
import json
import re
import sys

REQUIRED = {"id", "scenario", "stock", "fuel", "pending", "consumed", "ready", "full", "events"}
FACTORS = {"stock", "fuel", "cargo", "eta", "destination", "phase", "order"}
EXPECTED_ROWS = 3**5 * 3 * 3 * 2 * 2 * 2

def read_rows(path):
    rows = {}
    def strict_pairs(pairs):
        obj = {}
        for key, value in pairs:
            if key in obj:
                raise ValueError(f"duplicate JSON object key {key}")
            obj[key] = value
        return obj
    with open(path, "r", encoding="utf-8") as source:
        for index, line in enumerate(source, 1):
            row = json.loads(line, object_pairs_hook=strict_pairs,
                             parse_constant=lambda value: (_ for _ in ()).throw(ValueError("nonfinite")))
            if set(row) != REQUIRED or set(row["scenario"]) != FACTORS:
                raise ValueError(f"unexpected schema fields at {index}")
            original = row["scenario"]
            if not isinstance(row["id"], str) or row["id"] in rows:
                raise ValueError(f"duplicate/invalid scenario identifier at {index}")
            for k, size in (("stock", 2), ("fuel", 3)):
                if len(original[k]) != size or len(row[k]) != size:
                    raise ValueError(f"wrong vector length {k}")
                if any(type(n) is not int or n < 0 for n in original[k] + row[k]):
                    raise ValueError(f"invalid integer {k}")
            for key, cap in (("cargo", 2), ("eta", 2), ("destination", 1)):
                if type(original[key]) is not int or original[key] < 0 or original[key] > cap:
                    raise ValueError(f"invalid factor {key}")
            if any(n > 2 for n in original["stock"] + original["fuel"] + row["fuel"]):
                raise ValueError("original capacity range violation")
            if original["order"] not in ("F", "R") or original["phase"] not in ("before", "after"):
                raise ValueError("invalid scheduling factor")
            for f in ("pending", "consumed", "ready", "full"):
                if type(row[f]) is not int or row[f] < 0:
                    raise ValueError(f"invalid output field {f}")
            if row["ready"] != sum(v >= 1 for v in row["fuel"]) or row["full"] != sum(v == 2 for v in row["fuel"]):
                raise ValueError("readiness computation mismatch")
            if row["consumed"] != sum(row["fuel"]) - sum(original["fuel"]):
                raise ValueError("fuel consumption discrepancy")
            if sum(row["stock"]) + sum(row["fuel"]) + row["pending"] != sum(original["stock"]) + sum(original["fuel"]) + original["cargo"]:
                raise ValueError("material conservation")
            if original["eta"] == 2 and row["pending"] != original["cargo"]:
                raise ValueError("premature transfer")
            if not isinstance(row["events"], list) or not all(isinstance(v, str) for v in row["events"]):
                raise ValueError("invalid event log")
            for event in row["events"]:
                if not re.fullmatch(r"t[01]:(?:arrive:b[01]:[12]|refuel:c[012]:b[01]:1)", event):
                    raise ValueError("invalid event syntax")
            rows[row["id"]] = row
    if len(rows) != EXPECTED_ROWS:
        raise ValueError(f"incomplete factorial case set: {len(rows)}, expected {EXPECTED_ROWS}")
    return rows

def compare(source, expected):
    a, b = read_rows(source), read_rows(expected)
    if set(a) != set(b):
        raise ValueError("missing/surplus experimental IDs")
    for identifier in sorted(a):
        if a[identifier] != b[identifier]:
            raise ValueError(f"semantic/event mismatch: {identifier}")
    canonical = "\n".join(json.dumps(a[k], sort_keys=True, separators=(",", ":")) for k in sorted(a)) + "\n"
    # Compare paired scheduling interventions on the SAME initial artificial state.
    order_group = collections.defaultdict(dict)
    phase_group = collections.defaultdict(dict)
    for value in a.values():
        s = value["scenario"]
        baseline = (tuple(s["stock"]), tuple(s["fuel"]), s["cargo"], s["eta"], s["destination"])
        order_group[baseline + (s["phase"],)][s["order"]] = value
        phase_group[baseline + (s["order"],)][s["phase"]] = value
    order_changed = sum(g["F"]["fuel"] != g["R"]["fuel"] for g in order_group.values())
    phase_changed = sum(g["before"]["fuel"] != g["after"]["fuel"] for g in phase_group.values())
    arrival_hold_failures = sum(g["before"]["fuel"] != g["after"]["fuel"] for k,g in phase_group.items() if k[3] == 2)
    if any(len(g)!=2 for g in order_group.values()) or any(len(g)!=2 for g in phase_group.values()):
        raise ValueError("missing paired interventions")
    if arrival_hold_failures:
        raise ValueError("undelivered transfer control changed fuel")
    return {"schema":"oxce.synthetic.logistics-r11.v1","status":"PASS","rows":len(a),
            "order_pairs":len(order_group),"phase_pairs":len(phase_group),
            "order_changed_fuel_pairs":order_changed,"phase_changed_fuel_pairs":phase_changed,
            "undelivered_phase_control_failures":arrival_hold_failures,
            "canonical_rows_sha256":hashlib.sha256(canonical.encode()).hexdigest(),
            "native_oxce":False,"scientific_result":False}

if __name__ == "__main__":
    try:
        print(json.dumps(compare(sys.argv[1], sys.argv[2]), sort_keys=True, separators=(",", ":")))
    except (ValueError, KeyError, AssertionError, OSError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        sys.exit(1)
