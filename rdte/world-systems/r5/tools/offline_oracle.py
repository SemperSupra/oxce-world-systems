#!/usr/bin/env python3
"""Independent mathematical reference for the original two-agent finite model.

This is not Mesa and does not qualify an external runtime. It is an offline oracle
for source-only development when network access is unavailable.
"""
from __future__ import annotations
import json
import sys


def evaluate(phase: str, a: int, b: int, x: int, y: int, shared: bool, mode: str, order: str) -> dict:
    # Sequential is a priority choice; staged is a simultaneous proposal and
    # deterministic integer max-min allocation (actor ID breaks a residual tie).
    total = a + b
    if not shared:
        result = [min(a, x), min(b, y)]
    elif mode == "sequential":
        if order == "AB":
            v0 = min(total, x)
            result = [v0, min(total-v0, y)]
        else:
            v1 = min(total, y)
            result = [min(total-v1, x), v1]
    else:
        # independently solve lexicographic round-robin capacity constraints
        result = [0, 0]
        for t in range(total):
            target = 0 if t % 2 == 0 else 1
            if result[target] == (x, y)[target]:
                target = 1-target
            if result[target] == (x, y)[target]:
                break
            result[target] += 1
    if mode == "sequential":
        event = [f"{n}:{result[ord(n)-65]}" for n in order]
    else:
        event = ["propose:A", "propose:B", f"grant:A:{result[0]}", f"grant:B:{result[1]}"]
    return {
        "id": f"{phase}/{a}{b}{x}{y}/{str(shared).lower()}/{mode}/{order}",
        "phase": phase,
        "stock_a": a, "stock_b": b, "demand_a": x, "demand_b": y,
        "shared": shared, "schedule": mode, "order": order,
        "served_a": result[0], "served_b": result[1],
        "remaining_total": total - sum(result), "unmet_total": x+y-sum(result),
        "trace": event,
    }


def generate():
    for phase, limit in (("explore", 3), ("stress", 4)):
        for a in range(limit+1):
            for b in range(limit+1):
                for x in range(limit+1):
                    for y in range(limit+1):
                        for shared in (False, True):
                            for mode in ("sequential", "staged"):
                                for order in ("AB", "BA"):
                                    yield evaluate(phase, a, b, x, y, shared, mode, order)


if __name__ == "__main__":
    for row in generate():
        print(json.dumps(row, sort_keys=True, separators=(",", ":")))
