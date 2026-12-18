#!/usr/bin/env python3
"""Independent mathematical transition oracle for an ORIGINAL source-informed toy machine.

This is not a port or execution of the OXCE engine and contains no copyrighted source.
"""
import itertools
import json

ACTIONS = ("tick", "deliver")
STATUS = ("REFUELLING", "READY")


def states():
    for fuel, stock, low, excess, status in itertools.product(range(4), range(3), (False, True), range(2), STATUS):
        yield dict(fuel=fuel, stock=stock, low=low, excess=excess, status=status)


def ident(s):
    return f'f{s["fuel"]}/s{s["stock"]}/l{str(s["low"]).lower()}/e{s["excess"]}/{s["status"]}'


def transition(source, action):
    s = source.copy()
    events = []
    if action == "deliver":
        if s["stock"] != 2:
            s["stock"] += 1
            events.append("arrive")
            if s["fuel"] != 3 and s["status"] == "READY":
                s["status"] = "REFUELLING"
                events.append("reactivate")
    elif action == "tick":
        if s["status"] == "REFUELLING" and s["fuel"] != 3:
            if s["stock"]:
                events.append("consume")
                s["stock"] -= 1
                attempted = s["fuel"] + 2
                if attempted >= 4:
                    spill = attempted - 3 + s["excess"]
                    s["stock"] += spill // 2
                    if spill // 2:
                        events.append("refund")
                    s["excess"] = spill % 2
                    s["fuel"] = 3
                else:
                    s["fuel"] = attempted
                s["low"] = False
            elif not s["low"]:
                events.append("shortage")
                if s["fuel"]:
                    s["status"] = "READY"
                else:
                    s["low"] = True
        if s["fuel"] == 3 and s["status"] == "REFUELLING":
            s["status"] = "READY"
    else:
        raise ValueError(f'not an admitted action: {action}')
    return s, events


def rows():
    for s in states():
        for action in ACTIONS:
            next_state, events = transition(s, action)
            yield dict(id=ident(s), state=s, action=action, next=next_state, events=events)


if __name__ == "__main__":
    for row in rows():
        print(json.dumps(row, sort_keys=True, separators=(',', ':')))
