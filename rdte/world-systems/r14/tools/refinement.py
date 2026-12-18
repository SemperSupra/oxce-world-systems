#!/usr/bin/env python3
"""Independent partition-refinement witness for the counterexample BFS results."""
from tools.oracle import states, ident
from tools.abstraction import visible


def count_classes(table, actions):
    ordered=list(states())
    def label(signatures):
        classes={}
        return {ident(s):classes.setdefault(signature,len(classes)) for s,signature in zip(ordered,signatures)}
    classes=label([visible(s) for s in ordered])
    history=[len(set(classes.values()))]
    for _ in range(96):
        signatures=[]
        for s in ordered:
            successors=[]
            for action in actions:
                row=table[(ident(s),action)]
                successors.append((tuple(row['events']), classes[ident(row['next'])]))
            signatures.append((visible(s),tuple(successors)))
        updated=label(signatures)
        n=len(set(updated.values()))
        if updated == classes:
            return {'classes':n,'rounds':len(history)-1,'history':history}
        if n < len(set(classes.values())):
            raise AssertionError('refinement merged distinguishable classes')
        classes=updated
        history.append(n)
    raise AssertionError('refinement failed to converge')
