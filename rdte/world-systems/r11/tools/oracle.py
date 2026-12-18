#!/usr/bin/env python3
"""Independent Python mathematical oracle for original two-base, three-craft toy system.
This code is not an OXCE engine emulator or licensed game resource.
"""
from __future__ import annotations
import itertools
import json

def oracle(stock, fuel, cargo, eta, destination, phase, order):
    s = list(stock)
    f = list(fuel)
    ev = []
    pending = cargo
    consumed = 0
    # Scheduler implemented as a single enumerated event stream; not Go's closures.
    for t in (0, 1):
        indices = list(range(3)) if order == "F" else [2, 1, 0]
        sequence = ["arrive"] + indices if phase == "before" else indices + ["arrive"]
        for action in sequence:
            if action == "arrive":
                if eta == t and pending > 0:
                    s[destination] = s[destination] + pending
                    ev.append(f"t{t}:arrive:b{destination}:{pending}")
                    pending = 0
                continue
            base = 0 if action in (0, 1) else 1
            if s[base] >= 1 and f[action] <= 1:
                s[base] -= 1
                f[action] += 1
                consumed += 1
                ev.append(f"t{t}:refuel:c{action}:b{base}:1")
    if sum(s) + sum(f) + pending != sum(stock) + sum(fuel) + cargo:
        raise AssertionError("oracle conservation")
    return s, f, pending, consumed, sum(v >= 1 for v in f), sum(v == 2 for v in f), ev

def records():
    for numbers in itertools.product(range(3), repeat=5):
        stock = list(numbers[:2])
        fuel = list(numbers[2:])
        for cargo, eta, dest, phase, order in itertools.product(range(3), range(3), range(2), ("before", "after"), ("F", "R")):
            ident = f"{stock[0]}{stock[1]}/{''.join(map(str,fuel))}/q{cargo}/e{eta}/b{dest}/{phase}/{order}"
            result = oracle(stock, fuel, cargo, eta, dest, phase, order)
            yield {
                "id": ident,
                "scenario": {"stock": stock, "fuel": fuel, "cargo": cargo, "eta": eta,
                             "destination": dest, "phase": phase, "order": order},
                "stock": result[0], "fuel": result[1], "pending": result[2],
                "consumed": result[3], "ready": result[4], "full": result[5], "events": result[6],
            }

if __name__ == "__main__":
    for record in records():
        print(json.dumps(record, sort_keys=True, separators=(",", ":")))
