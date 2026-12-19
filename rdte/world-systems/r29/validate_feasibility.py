#!/usr/bin/env python3
"""Validate R29 design consistency: README.md <-> feasibility.json, plus
cross-checks against the landed catalogs it cites (R23 profiles.json,
R25 civ.json, R26 carriers.json, R27 polities.json, R28 regression.json).

Checks (see README section 15):
  1. feasibility.json parses as JSON; schema id as expected.
  2. Every vocabulary event / verdict / gap-class id in feasibility.json
     appears in README.md.
  3. Vocabulary resolution: every vocabulary event exists in a landed
     source (civ.json events, carriers.json events, polities.json
     events, regression.json events/base_events, or the R23 README for
     SETTLE / SHIP_LOST / FLYBY); events marked design-only are exactly
     the R28 design's new events.
  4. Filter enums: refuse_reasons.baseline equals the civ.json REFUSE
     reason enum; refuse_reasons.design_additions equals the R27
     polities.json reason_enum_additions.
  5. Breakthrough tier labels equal the R23 profiles.json breakthrough
     class set exactly.
  6. Worked examples validate against spec_schema: required fields,
     engine in engines, pattern/forbidden events in vocabulary,
     aggregate metrics/ops in the registry, positive budgets,
     expected verdicts in the verdict table.
  7. Acceptance DOE arithmetic: known_answer_studies count equals
     total_studies; study ids unique.
  8. Grounding tiers: every grounding row carries a tier in
     {PUBLISHED, HISTORICAL, NOVEL, DERIVED}.

Usage: python3 validate_feasibility.py [dir]   (default: this file's directory)
Exit code 0 = all checks pass; 1 = failures printed to stdout.
"""
import json
import os
import re
import sys

BASE = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
failures = []


def check(cond, msg):
    if not cond:
        failures.append(msg)
    return cond


def load(rel):
    p = os.path.join(BASE, rel)
    return json.load(open(p)) if os.path.exists(p) else None


doc = json.load(open(os.path.join(BASE, "feasibility.json")))
readme = open(os.path.join(BASE, "README.md")).read()

# 1. schema
check(doc["schema"] == "public.world-systems.r29.feasibility.v1",
      f"unexpected schema {doc['schema']!r}")

# 2. ids appear in README
vocab = doc["vocabulary"]
vocab_ids = [e["id"] for e in vocab]
verdict_ids = [v["id"] for v in doc["verdicts"]]
class_ids = [c["id"] for c in doc["gap_classes"]]
for ident in vocab_ids + verdict_ids + class_ids:
    check(ident in readme, f"id {ident!r} from feasibility.json not found in README.md")
check(len(vocab_ids) == len(set(vocab_ids)), "duplicate vocabulary event ids")

# 3. vocabulary resolution against landed sources
civ = load(os.path.join("..", "r25", "civ.json"))
carriers = load(os.path.join("..", "r26", "carriers.json"))
polities = load(os.path.join("..", "r27", "polities.json"))
regression = load(os.path.join("..", "r28", "regression.json"))
profiles = load(os.path.join("..", "r23", "profiles.json"))
for name, cat in (("civ", civ), ("carriers", carriers), ("polities", polities),
                  ("regression", regression), ("profiles", profiles)):
    check(cat is not None, f"could not load ../{name} catalog")


def event_ids(cat):
    out = set()
    for e in cat.get("events", []) if cat else []:
        out.add(e["id"] if isinstance(e, dict) else e)
    return out


landed = set()
if civ:
    landed |= event_ids(civ)
if carriers:
    landed |= event_ids(carriers)
if polities:
    landed |= event_ids(polities)
if regression:
    landed |= event_ids(regression)
    landed |= {e["id"] for e in regression.get("base_events", [])}
r23_readme_path = os.path.join(BASE, "..", "r23", "README.md")
r23_readme = open(r23_readme_path).read() if os.path.exists(r23_readme_path) else ""
for ev in ("SETTLE", "SHIP_LOST", "FLYBY"):
    if ev in r23_readme:
        landed.add(ev)
for e in vocab:
    check(e["id"] in landed,
          f"vocabulary event {e['id']!r} not found in any landed source catalog/README")
r28_new = {e["id"] for e in regression.get("events", []) if e.get("status") == "new"} if regression else set()
design_only = {e["id"] for e in vocab if e["status"] == "design-only"}
check(design_only == r28_new,
      f"design-only vocabulary {sorted(design_only)} != R28 new events {sorted(r28_new)}")

# 4. filter enums
if civ:
    reason_enum = None
    for e in civ.get("events", []):
        if isinstance(e, dict) and "reason_enum" in e:
            reason_enum = e["reason_enum"]
    check(reason_enum is not None, "civ.json REFUSE reason_enum not found")
    if reason_enum is not None:
        check(doc["refuse_reasons"]["baseline"] == reason_enum,
              f"refuse_reasons.baseline {doc['refuse_reasons']['baseline']} != civ.json enum {reason_enum}")
if polities:
    additions = polities.get("refuse_extensions", {}).get("reason_enum_additions", [])
    check(sorted(doc["refuse_reasons"]["design_additions"]) == sorted(additions),
          f"refuse_reasons.design_additions {doc['refuse_reasons']['design_additions']} != R27 additions {additions}")

# 5. breakthrough tier labels vs R23 breakthrough classes
if profiles:
    classes = sorted({b["class"] for b in profiles["breakthroughs"]})
    check(sorted(doc["breakthrough_loop"]["tier_labels"]) == classes,
          f"tier_labels {doc['breakthrough_loop']['tier_labels']} != R23 breakthrough classes {classes}")

# 6. worked examples validate against spec_schema
spec = doc["spec_schema"]
required = spec["required_fields"]
metrics = set(spec["metrics"])
ops = set(spec["aggregate_ops"])
engines = set(spec["engines"])
for ex in doc["examples"]:
    for f in required:
        check(f in ex, f"example {ex.get('id')!r}: missing required field {f!r}")
    check(ex["engine"] in engines, f"example {ex['id']!r}: unknown engine {ex['engine']!r}")
    for clause in ex["pattern"] + ex["forbidden"]:
        check(clause["event"] in vocab_ids,
              f"example {ex['id']!r}: event {clause['event']!r} not in vocabulary")
    clause_ids = {c["id"] for c in ex["pattern"] if "id" in c}
    for clause in ex["pattern"]:
        if "after" in clause:
            check(clause["after"] in clause_ids,
                  f"example {ex['id']!r}: after target {clause['after']!r} is not a clause id")
    for agg in ex["aggregates"]:
        check(agg["metric"] in metrics,
              f"example {ex['id']!r}: metric {agg['metric']!r} not in registry")
        check(agg["op"] in ops, f"example {ex['id']!r}: op {agg['op']!r} not in aggregate_ops")
    check(ex["budget"]["max_cells"] > 0 and ex["budget"]["max_executions"] > 0,
          f"example {ex['id']!r}: budget must be positive")
    check(len(ex["search_space"]["axes"]) >= 1,
          f"example {ex['id']!r}: search_space needs at least one axis")
    check(ex["expected_verdict"] in verdict_ids,
          f"example {ex['id']!r}: expected_verdict {ex['expected_verdict']!r} not a verdict")

# 7. acceptance DOE arithmetic
doe = doc["doe"]
check(len(doe["known_answer_studies"]) == doe["total_studies"],
      f"known_answer_studies {len(doe['known_answer_studies'])} != total_studies {doe['total_studies']}")
kas_ids = [s["id"] for s in doe["known_answer_studies"]]
check(len(kas_ids) == len(set(kas_ids)), "duplicate known-answer study ids")

# 8. grounding tiers
for g in doc["grounding"]:
    check(g["tier"] in {"PUBLISHED", "HISTORICAL", "NOVEL", "DERIVED"},
          f"grounding row {g['mechanism'][:40]!r} has unknown tier {g['tier']!r}")

if failures:
    print(f"FAIL ({len(failures)}):")
    for f in failures:
        print(" -", f)
    sys.exit(1)
print(f"PASS: feasibility.json consistent with README.md "
      f"({len(vocab_ids)} vocabulary events, {len(verdict_ids)} verdicts, {len(class_ids)} gap classes, "
      f"{len(doc['examples'])} worked examples, acceptance DOE {doe['total_studies']} known-answer studies)")
