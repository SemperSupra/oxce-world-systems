#!/usr/bin/env python3
"""Validate R30 design consistency: README.md <-> composition.json and landed catalogs."""
import json
import sys
from pathlib import Path

BASE = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent
failures: list[str] = []


def check(cond: bool, msg: str) -> bool:
    if not cond:
        failures.append(msg)
    return cond


def load(rel: str):
    p = BASE / rel
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


doc = load("composition.json")
readme = (BASE / "README.md").read_text(encoding="utf-8")

check(doc is not None, "could not load composition.json")
if doc:
    check(doc.get("schema") == "public.world-systems.r30.composition.v1", f"unexpected schema {doc.get('schema')!r}")
    check(doc["handoff_schema"]["schema"] == "public.world-systems.r30.handoff.v1", "unexpected handoff schema")
    check(doc["handoff_schema"]["schema"] in readme, "handoff schema missing from README.md")

    civ = load("../r25/civ.json")
    sol = load("../r24/sol.json")
    pol = load("../r27/polities.json")
    reg = load("../r28/regression.json")
    for name, cat in (("civ", civ), ("sol", sol), ("polities", pol), ("regression", reg)):
        check(cat is not None, f"could not load ../{name} catalog")

    if civ:
        civ_classes = sorted(civ["capacity_model"]["envelope_classes"]["classes"].keys())
        check(sorted(doc["body_capacity_mapping"]["classes"]) == civ_classes,
              f"capacity classes mismatch: {doc['body_capacity_mapping']['classes']} != {civ_classes}")
        civ_res = sorted(r["id"] for r in civ["resources"])
        check(sorted(doc["handoff_schema"]["resources"]) == civ_res,
              f"handoff resources mismatch: {doc['handoff_schema']['resources']} != {civ_res}")

    if pol:
        pol_add = set(pol.get("refuse_extensions", {}).get("reason_enum_additions", []))
        for r in doc["posture_bridge"]["refuse_reasons"]:
            check(r in pol_add, f"posture refuse reason {r!r} not in polities.json additions")
        for p in doc["posture_bridge"]["postures"]:
            check(p in readme, f"posture {p!r} missing from README.md")

    doe = doc["doe"]
    studies = doe["known_answer_studies"]
    check(len(studies) == doe["total_studies"], "DOE total_studies count mismatch")
    ids = [s["id"] for s in studies]
    check(len(ids) == len(set(ids)), "duplicate DOE study ids")
    for sid in ids:
        check(sid in readme, f"DOE study {sid!r} missing from README.md")

    valid_tiers = {"PUBLISHED", "HISTORICAL", "NOVEL", "DERIVED"}
    for row in doc["grounding"]:
        check(row["tier"] in valid_tiers, f"invalid grounding tier {row['tier']!r}")

if failures:
    for msg in failures:
        print(f"FAIL: {msg}")
    raise SystemExit(1)

print(
    f"PASS: composition.json consistent with README.md "
    f"({len(doc['body_capacity_mapping']['classes'])} capacity classes, "
    f"{len(doc['handoff_schema']['resources'])} resources, "
    f"{doc['doe']['total_studies']} acceptance studies)"
)
