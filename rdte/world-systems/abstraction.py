#!/usr/bin/env python3
"""Original finite-state service-system witness; not an OXCE runtime model."""
from collections import defaultdict, deque
from itertools import combinations
import json

ACTIONS = ("supply", "tick", "use")
INITIAL = (0, 0, True)  # charge, reserve, refilling
CAPACITY = 3
RESERVE_LIMIT = 2


def require(condition, label):
    if not condition:
        raise ValueError(label)


def step(state, action):
    charge, reserve, filling = state
    if action == "supply":
        reserve = min(RESERVE_LIMIT, reserve + 1)
        filling = charge < CAPACITY
    elif action == "tick":
        if filling and reserve and charge < CAPACITY:
            charge += 1
            reserve -= 1
        elif filling and not reserve and charge:
            filling = False
        if charge == CAPACITY:
            filling = False
    elif action == "use":
        if charge and not filling:
            charge -= 1
            filling = True
    else:
        raise ValueError("unknown action")
    return charge, reserve, filling


def visible(s):
    return bool(s[0] and not s[2])


def reachable(actions):
    found = {INITIAL}
    q = deque([INITIAL])
    while q:
        s = q.popleft()
        for a in actions:
            t = step(s, a)
            if t not in found:
                found.add(t)
                q.append(t)
    return sorted(found)


def partition(states, key):
    groups = defaultdict(list)
    for s in states:
        groups[key(s)].append(s)
    return sorted(tuple(sorted(g)) for g in groups.values())


def refine(states, actions):
    groups = partition(states, visible)
    rounds = 0
    while True:
        ids = {s: i for i, g in enumerate(groups) for s in g}
        nxt = partition(states, lambda s: (visible(s), tuple(ids[step(s, a)] for a in actions)))
        rounds += 1
        if nxt == groups:
            return groups, rounds
        groups = nxt


def distinguish(a, b, actions):
    """Independent product-graph search for shortest observable distinguishing trace."""
    q = deque([(a, b, ())])
    seen = {(a, b)}
    while q:
        x, y, trace = q.popleft()
        if visible(x) != visible(y):
            return trace
        for action in actions:
            pair = step(x, action), step(y, action)
            if pair not in seen:
                seen.add(pair)
                q.append((*pair, trace + (action,)))
    return None


def audit(states, actions, key):
    groups = partition(states, key)
    pairs = [(a, b) for group in groups for a, b in combinations(group, 2)]
    bad = [(a, b, t) for a, b in pairs if (t := distinguish(a, b, actions)) is not None]
    return {"groups": len(groups), "within_group_pairs": len(pairs),
            "distinguishable_pairs": len(bad),
            "longest_shortest_counterexample": max((len(t) for _, _, t in bad), default=0),
            "first_counterexample": bad[0] if bad else None}


def main():
    states = reachable(ACTIONS)
    # Hold the same reachable state population fixed while changing allowed interventions.
    candidates = {"availability": visible,
                  "charge_and_mode": lambda s: (s[0], s[2]),
                  "full_state": lambda s: s}
    output = {"evidence_tier": "SYNTHETIC_METHOD", "reachable_states": len(states), "profiles": {}}
    for label, actions in (("passive", ("tick",)), ("active", ACTIONS)):
        groups, rounds = refine(states, actions)
        ids = {s: i for i, g in enumerate(groups) for s in g}
        pairs = list(combinations(states, 2))
        mismatches = sum((ids[a] == ids[b]) != (distinguish(a, b, actions) is None) for a, b in pairs)
        require(mismatches == 0, "refinement vs independent product graph")
        output["profiles"][label] = {"actions": actions, "minimal_groups": len(groups),
            "refinement_rounds": rounds, "independent_pairs_checked": len(pairs),
            "oracle_mismatches": mismatches,
            "abstractions": {name: audit(states, actions, key) for name, key in candidates.items()}}
    p, a = output["profiles"]["passive"], output["profiles"]["active"]
    require(a["minimal_groups"] > p["minimal_groups"], "additional interventions require finer model")
    require(a["abstractions"]["availability"]["distinguishable_pairs"] > 0, "coarse availability falsified")
    require(a["abstractions"]["charge_and_mode"]["distinguishable_pairs"] > 0, "reserve omission falsified")
    require(a["abstractions"]["full_state"]["distinguishable_pairs"] == 0, "full state positive control")
    require(distinguish(INITIAL, INITIAL, ACTIONS) is None, "identical states null control")
    output["controls"] = 7
    print(json.dumps(output, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
