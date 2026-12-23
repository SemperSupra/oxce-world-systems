#!/usr/bin/env python3
"""Validate R33 consistency: patterns.json <-> README.md, and the
committed chronicle.json / chronicle-page.html against a fresh
deterministic regeneration from the committed corpus."""
import json
import sys
from pathlib import Path

BASE = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))

import sifter as s  # noqa: E402

failures: list[str] = []


def check(cond: bool, msg: str) -> bool:
    if not cond:
        failures.append(msg)
    return cond


patterns_doc = json.loads(
    (BASE / "patterns.json").read_text(encoding="utf-8"))
readme = (BASE / "README.md").read_text(encoding="utf-8")

check(patterns_doc.get("schema") == s.SCHEMA_PATTERNS,
      f"unexpected patterns schema {patterns_doc.get('schema')!r}")
patterns = patterns_doc["patterns"]
ids = [p["id"] for p in patterns]
check(ids == list(range(1, 12)), f"pattern ids must be 1..11, got {ids}")
implemented = sorted(p["id"] for p in patterns if p["status"] == "implemented")
gaps = sorted(p["id"] for p in patterns if p["status"] == "gap")
check(implemented == [1, 2, 4, 7, 8],
      f"slice 1 implements patterns 1, 2, 4, 7, 8; got {implemented}")
check(gaps == [10, 11], f"gap patterns must be 10 and 11; got {gaps}")
for p in patterns:
    check(p["name"] in readme, f"pattern {p['name']!r} missing from README.md")
    if p["status"] == "implemented":
        check(p["kind"] in s.MATCHERS,
              f"pattern {p['id']} kind {p['kind']!r} has no matcher")
    if p["status"] == "gap":
        check(bool(p.get("missing_events")),
              f"gap pattern {p['id']} names no missing events")

# Replay: the committed outputs must equal a fresh run over the corpus.
chronicle, page = s.run(s.DEFAULT_CORPUS, BASE / "patterns.json")
committed = (BASE / "chronicle.json").read_bytes()
check(committed == s.chronicle_bytes(chronicle),
      "chronicle.json differs from a fresh regeneration (stale or "
      "non-deterministic output)")
committed_page = (BASE / "chronicle-page.html").read_text(encoding="utf-8")
check(committed_page == page,
      "chronicle-page.html differs from a fresh regeneration")

if failures:
    for msg in failures:
        print(f"FAIL: {msg}")
    raise SystemExit(1)

print(f"PASS: patterns.json consistent with README.md "
      f"({len(implemented)} implemented, {len(gaps)} gaps, "
      f"{len(patterns) - len(implemented) - len(gaps)} deferred); "
      f"chronicle.json and chronicle-page.html replay byte-identically "
      f"over {chronicle['corpus']['cells']} corpus cells")
