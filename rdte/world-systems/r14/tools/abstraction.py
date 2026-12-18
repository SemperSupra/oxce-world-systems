#!/usr/bin/env python3
"""State abstraction counterexamples: independent product-graph BFS, not a simulator claim."""
import collections
import json
import sys
from tools.compare import load
from tools.oracle import ACTIONS, states, ident


def visible(s):
    # Synthetic observer contract: status/fuel/stock observable; low and excess latent.
    return (s['status'], s['fuel'], s['stock'])


def shortest_distinguishing(table, left, right, actions):
    if visible(left) != visible(right):
        return []
    pending = collections.deque([(left, right, ())])
    visited = set()
    while pending:
        l, r, path = pending.popleft()
        pair = tuple(sorted([ident(l), ident(r)]))
        if pair in visited:
            continue
        visited.add(pair)
        for action in actions:
            a, b = table[(ident(l), action)], table[(ident(r), action)]
            seq = path + (action,)
            if visible(a['next']) != visible(b['next']) or a['events'] != b['events']:
                return list(seq)
            pending.append((a['next'], b['next'], seq))
    return None


def run(table):
    grouped = collections.defaultdict(list)
    for state in states():
        grouped[visible(state)].append(state)
    assert len(grouped) == 24 and all(len(g) == 4 for g in grouped.values())
    summary = {}
    for name, actions in (('passive_tick', ('tick',)), ('active_tick_delivery', ACTIONS)):
        length_counts = collections.Counter()
        equal_pairs = 0
        examples = {}
        for group in grouped.values():
            for i, a in enumerate(group):
                for b in group[i+1:]:
                    path = shortest_distinguishing(table, a, b, actions)
                    if path is None:
                        equal_pairs += 1
                    else:
                        length_counts[len(path)] += 1
                        if len(path) not in examples:
                            examples[len(path)] = {'a': ident(a), 'b': ident(b), 'sequence': path}
        partition_count = 0
        for group in grouped.values():
            representatives = []
            for state in group:
                if not any(shortest_distinguishing(table, state, x, actions) is None for x in representatives):
                    representatives.append(state)
            partition_count += len(representatives)
        summary[name] = {
            'equivalent_pairs': equal_pairs,
            'distinguishable_by_steps': dict(sorted(length_counts.items())),
            'initially_same_observation_pairs': 144,
            'minimum_observational_state_classes': partition_count,
            'first_counterexamples': [examples[k] for k in sorted(examples)],
        }
        if sum(length_counts.values()) + equal_pairs != 144:
            raise AssertionError('pair accounting')
    a,b=summary['passive_tick'],summary['active_tick_delivery']
    if b['minimum_observational_state_classes'] < a['minimum_observational_state_classes']:
        raise AssertionError('active intervention cannot reduce distinguishability')
    return {'schema':'oxce.synthetic.r14.multistep-abstraction.v1','status':'PASS',
            'states':96,'source_informed_only':True,'native_oxce':False,
            'synthetic_observation_contract':'(fuel,stock,status); record events after intervention',
            **summary}

if __name__ == '__main__':
    if len(sys.argv) != 2: sys.exit('usage: abstraction.py GoRows.jsonl')
    print(json.dumps(run(load(sys.argv[1])),sort_keys=True,separators=(',',':')))
