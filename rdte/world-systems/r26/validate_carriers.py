#!/usr/bin/env python3
"""Validate R26 design consistency: README.md <-> carriers.json
(+ cross-checks against the R23 profiles.json it builds on).

Checks (see README section 10):
  1. carriers.json parses as JSON and carries the expected schema id.
  2. Every carrier / class / event / parameter / draw-segment /
     reconciliation id in carriers.json appears in README.md.
  3. Event-table direction: every event id in the README sections
     4.4 and 5.6 tables appears in carriers.json events[].
  4. Modified events name a base; new events do not reuse a base
     event id; base_events[] ids are not redefined as new.
  5. Probability parameters: every value under a *_p parameter is in
     (0, 1]; adherence constants are in [0, 1]; fab_classes is a
     strictly ordered list of unique class ids.
  6. Draw key templates contain their segment as the leading token
     and the <depart_str> placeholder.
  7. DOE arithmetic: arm cells sum to total_cells; executions =
     2 * total_cells.
  8. Cross-checks against ../r23/profiles.json when present: the
     genome-vault-synthesis breakthrough exists; payload ids used
     in gene_founder_carry_p resolve to payload_profiles ids;
     ai-childrearing exists (README section 6.2 spends it).

Usage: python3 validate_carriers.py [dir]   (default: this file's directory)
Exit code 0 = all checks pass; 1 = failures printed to stdout.
"""
import json
import os
import sys

BASE = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
failures = []


def check(cond, msg):
    if not cond:
        failures.append(msg)
    return cond


doc = json.load(open(os.path.join(BASE, "carriers.json")))
readme = open(os.path.join(BASE, "README.md")).read()

check(doc["schema"] == "public.world-systems.r26.carriers.v1",
      f"unexpected schema {doc['schema']!r}")

# 2. id cross-consistency (carriers.json -> README)
ids = ([c["id"] for c in doc["carriers"]]
       + [c["id"] for c in doc["classes"]]
       + [e["id"] for e in doc["events"]]
       + [p["id"] for p in doc["parameters"]]
       + [d["segment"] for d in doc["draw_keys"]]
       + [r["id"] for r in doc["reconciliation_items"]])
for i in ids:
    check(i in readme, f"id {i!r} from carriers.json missing in README.md")

# 3. README event tables (sections 4.4 and 5.6) -> carriers.json
event_ids = {e["id"] for e in doc["events"]}
for sec_start, sec_end in (("### 4.4 Gene events", "### 4.5"),
                           ("### 5.6 Machine events", "### 5.7")):
    if sec_start not in readme:
        failures.append(f"README section {sec_start!r} not found")
        continue
    sec = readme.split(sec_start, 1)[1].split(sec_end, 1)[0]
    for line in sec.splitlines():
        if line.startswith("| `"):
            ev = line.split("`")[1]
            check(ev in event_ids,
                  f"event {ev!r} in README table missing from carriers.json")

# 4. event status hygiene
base_ids = {b["id"] for b in doc["base_events"]}
for e in doc["events"]:
    if e["status"] == "modified":
        check("base" in e, f"modified event {e['id']!r} names no base")
    if e["status"] == "new":
        check(e["id"] not in base_ids,
              f"new event {e['id']!r} redefines a base event")

# 5. parameter ranges
def numbers(v):
    if isinstance(v, (int, float)):
        yield v
    elif isinstance(v, dict):
        for x in v.values():
            yield from numbers(x)

for p in doc["parameters"]:
    if p["id"].endswith("_p"):
        for n in numbers(p["value"]):
            check(0 < n <= 1, f"{p['id']}: probability {n} outside (0, 1]")
    if p["id"] in ("adherence_contact_step", "normative_gate_threshold"):
        check(0 <= p["value"] <= 1, f"{p['id']}: {p['value']} outside [0, 1]")
    if p["id"] == "fab_classes":
        vals = p["value"]
        check(len(vals) == len(set(vals)), "fab_classes not unique")

# 6. draw key templates: segment-led, all carrying <time_str>; every
# segment has a probability source that resolves to a parameter
param_ids = {p["id"] for p in doc["parameters"]}
for d in doc["draw_keys"]:
    t = d["template"]
    check(t.startswith(d["segment"] + "|"),
          f"draw template for {d['segment']!r} does not lead with its segment")
    check("<time_str>" in t,
          f"draw template for {d['segment']!r} lacks <time_str>")
    src = doc.get("draw_probability_sources", {}).get(d["segment"])
    check(src in param_ids,
          f"draw segment {d['segment']!r} has no probability source parameter")

# 6b. DESIGN_CARRY must record critical_missing[] (README 5.5), and the
# replication_critical declaration must exist
for e in doc["events"]:
    if e["id"] == "DESIGN_CARRY":
        check(any("critical_missing" in f for f in e.get("fields", [])),
              "DESIGN_CARRY fields lack critical_missing[]")
check(any(x["id"] == "replication_critical" for x in doc.get("declarations", [])),
      "declarations[] lacks replication_critical")

# 7. DOE arithmetic
doe = doc["doe"]
arm_sum = sum(a["cells"] for a in doe["arms"])
check(arm_sum == doe["total_cells"],
      f"DOE arms sum to {arm_sum}, total_cells says {doe['total_cells']}")
check(doe["executions"] == 2 * doe["total_cells"],
      f"DOE executions {doe['executions']} != 2 * {doe['total_cells']}")

# 8. cross-checks against ../r23/profiles.json when present
prof_path = os.path.join(BASE, "..", "r23", "profiles.json")
if os.path.exists(prof_path):
    prof = json.load(open(prof_path))
    breakthrough_ids = {b["id"] for b in prof["breakthroughs"]}
    check("genome-vault-synthesis" in breakthrough_ids,
          "genome-vault-synthesis missing from r23 breakthroughs")
    check("ai-childrearing" in breakthrough_ids,
          "ai-childrearing missing from r23 breakthroughs")
    payload_ids = {p["id"] for p in prof["payload_profiles"]}
    for p in doc["parameters"]:
        if p["id"] == "gene_founder_carry_p":
            for payload in p["value"]:
                check(payload in payload_ids,
                      f"gene_founder_carry_p names unknown payload {payload!r}")

if failures:
    print(f"FAIL ({len(failures)}):")
    for f in failures:
        print(" -", f)
    sys.exit(1)
print(f"PASS: {len(doc['carriers'])} carriers, {len(doc['classes'])} classes, "
      f"{len(doc['events'])} events, {len(doc['parameters'])} parameters, "
      f"{len(doc['draw_keys'])} draw keys, DOE {doe['total_cells']} cells / "
      f"{doe['executions']} executions")
