#!/usr/bin/env python3
"""Independent Python policy and future-aware combinatorial oracle for original R15-A artificial world."""
from __future__ import annotations
import itertools
import json
from fractions import Fraction

NAMES = ('fixed', 'rotate', 'ratio', 'slack')

def satisfaction(served, demand):
    return min(12*s//d for s,d in zip(served,demand))

def permutation(t, demand, served, policy):
    def key(i):
        active = served[i] < demand[i]
        cycle = (i-t) % 3
        if policy == 'fixed':
            return (0 if active else 1, i)
        if policy == 'rotate':
            return (0 if active else 1, cycle)
        if policy == 'ratio':
            return (0 if active else 1, Fraction(served[i], demand[i]) if active else Fraction(0), cycle)
        if policy == 'slack':
            return (0 if active else 1, served[i] - demand[i] if active else 0,
                    Fraction(served[i], demand[i]) if active else Fraction(0), cycle)
        raise ValueError(policy)
    return sorted(range(3), key=key)

def play(demand, arrivals, policy):
    served = [0,0,0]
    stock = 0
    events = []
    for t, incoming in enumerate(arrivals):
        stock += incoming
        for i in permutation(t, demand, served, policy):
            if stock >= 1 and served[i] < demand[i]:
                served[i] += 1
                stock -= 1
                events.append(f't{t}:a{i}')
    assert stock + sum(served) == sum(arrivals)
    return {'served':served, 'remaining_stock':stock, 'total':sum(served),
            'min_satisfaction_12':satisfaction(served,demand), 'events':events}

def future_oracle(demand, arrivals):
    # Reachable resource-allocation vectors, enumerated by actual subsets, not policy permutations.
    possibilities = {(0,0,0)}
    for t in range(3):
        new = set()
        for served in possibilities:
            available = sum(arrivals[:t+1]) - sum(served)
            # Independent subset expression: each actor may receive at most one unit per tick.
            for choice in itertools.product((0,1), repeat=3):
                if sum(choice) <= available and all(s+c <= d for s,c,d in zip(served,choice,demand)):
                    new.add(tuple(s+c for s,c in zip(served,choice)))
        possibilities = new
    winner = min(possibilities, key=lambda x:(-sum(x),-satisfaction(x,demand),x))
    return {'served':list(winner), 'remaining_stock':sum(arrivals)-sum(winner),
            'total':sum(winner), 'min_satisfaction_12':satisfaction(winner,demand),
            'reachable_final_vectors':len(possibilities)}

def main():
    for d in itertools.product((1,2,3), repeat=3):
        for arrivals in itertools.product((0,1,2,3), repeat=3):
            out = {'id': 'd' + ''.join(map(str,d)) + '/a' + ''.join(map(str,arrivals)),
                   'input': {'demand':list(d), 'arrival':list(arrivals)},
                   'policies': {p:play(d,arrivals,p) for p in NAMES},
                   'offline_future_oracle':future_oracle(d,arrivals)}
            print(json.dumps(out,sort_keys=True,separators=(',',':')))
if __name__ == '__main__':
    main()
