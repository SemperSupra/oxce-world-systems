#!/usr/bin/env python3
"""Independent hidden-demand information audit; observation classes from actors' visible state only."""
from __future__ import annotations
import itertools
import json
from fractions import Fraction

NAMES=('fixed','rotate','absolute','ratio','slack')

def decision(demand, served, tick, policy):
    active = tuple(s<d for s,d in zip(served,demand))
    def key(i):
        enabled=0 if active[i] else 1
        cyclic=(i-tick)%3
        if policy == 'fixed':return (enabled,i)
        if policy == 'rotate':return (enabled,cyclic)
        if policy == 'absolute':return (enabled,served[i] if active[i] else 0,cyclic)
        if policy == 'ratio':return (enabled,Fraction(served[i],demand[i]) if active[i] else Fraction(0),cyclic)
        if policy == 'slack':return (enabled,-(demand[i]-served[i]) if active[i] else 0,Fraction(served[i],demand[i]) if active[i] else Fraction(0),cyclic)
        raise ValueError(policy)
    return sorted(range(3),key=key)

def main():
    for demand in itertools.product((1,2,3), repeat=3):
        for served in itertools.product(*(range(v+1) for v in demand)):
            for t in range(3):
                for stock in range(4):
                    public = {'served': list(served),
                              'active':[s<d for s,d in zip(served,demand)],
                              'time':t,'stock':stock}
                    row={'id':f'd{"".join(map(str,demand))}/s{"".join(map(str,served))}/t{t}/k{stock}',
                         'input':{'demand':list(demand),'served':list(served),'time':t,'stock':stock},
                         'public_observation':public,
                         'orders':{name:decision(demand,served,t,name) for name in NAMES}}
                    print(json.dumps(row,sort_keys=True,separators=(',',':')))
if __name__=='__main__':main()
