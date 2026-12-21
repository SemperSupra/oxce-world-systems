#!/usr/bin/env python3
"""Validate R32 design consistency: README.md <-> adaptation.json."""
import json
import sys
from pathlib import Path

BASE = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent
failures: list[str] = []


def check(cond: bool, msg: str) -> bool:
    if not cond:
        failures.append(msg)
    return cond


doc = json.loads((BASE / "adaptation.json").read_text(encoding="utf-8"))
readme = (BASE / "README.md").read_text(encoding="utf-8")

check(doc.get("schema") == "public.world-systems.r32.adaptation.v1", f"unexpected schema {doc.get('schema')!r}")
for item in doc["events"] + doc["adaptation_causes"] + doc["discovery_domains"] + doc["pipeline_stages"]:
    check(item in readme, f"{item!r} missing from README.md")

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
    f"PASS: adaptation.json consistent with README.md "
    f"({len(doc['events'])} events, {len(doc['pipeline_stages'])} pipeline stages, "
    f"{doe['total_studies']} acceptance studies)"
)
