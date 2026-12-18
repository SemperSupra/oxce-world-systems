#!/usr/bin/env python3
"""Synthetic actor information-boundary qualification over an externally checked transition table.

Policies and observation functions are explicitly toy contracts; not claims of OXCE UI access.
"""
from __future__ import annotations
import collections
import json
import sys
from tools.compare import load
from tools.oracle import states, ident
from tools.abstraction import visible


def policy(name, s):
    if name == 'public_supply':
        return 'deliver' if s['status']=='REFUELLING' and s['stock']==0 and s['fuel']<3 else 'tick'
    if name == 'constant_tick':
        return 'tick'
    if name == 'privileged_low':
        return 'deliver' if s['low'] and s['stock']<2 else 'tick'
    if name == 'privileged_excess':
        return 'deliver' if s['excess'] and s['stock']<2 else 'tick'
    raise ValueError('unknown policy')


def leakage(name):
    groups = collections.defaultdict(list)
    for s in states():
        groups[visible(s)].append((ident(s), policy(name,s)))
    assert len(groups) == 24
    leaking = 0
    pairs = 0
    first = None
    for obs, actions in groups.items():
        pairset = [(x,y) for i,x in enumerate(actions) for y in actions[i+1:]]
        bad = [(a,b) for a,b in pairset if a[1] != b[1]]
        if bad:
            leaking += 1
            pairs += len(bad)
            if first is None:
                first = dict(observation=list(obs),a=list(bad[0][0]),b=list(bad[0][1]))
    return {'leaking_observation_classes':leaking,'leaking_state_pairs':pairs,'first_counterexample':first}


def enforce_actor_view(name):
    result=leakage(name)
    if result['leaking_state_pairs']:
        raise ValueError('policy uses privileged hidden state: '+name)
    return result


def execute(table, name):
    summary=collections.Counter()
    digest_rows=[]
    for initial in states():
        current=initial
        journal=[]
        for step in range(3):
            action=policy(name,current)
            row=table[(ident(current),action)]
            current=row['next']
            journal.append([step,action,row['events'],ident(current)])
            summary['arrivals']+=int('arrive' in row['events'])
            summary['shortage_events']+=int('shortage' in row['events'])
            summary['refund_events']+=int('refund' in row['events'])
        summary['final_ready']+=int(current['status']=='READY')
        summary['final_fuel_total']+=current['fuel']
        summary['final_stock_total']+=current['stock']
        digest_rows.append([ident(initial),journal])
    # The receipt is bound to the complete 96*3 journal, not just aggregate outcomes.
    import hashlib
    receipt_sha=hashlib.sha256(json.dumps(digest_rows,separators=(',',':'),sort_keys=True).encode()).hexdigest()
    return {**dict(sorted(summary.items())), 'complete_event_trace_sha256':receipt_sha}


def run(table):
    out={}
    for name in ('constant_tick','public_supply','privileged_low','privileged_excess'):
        out[name]={'information_audit':leakage(name),'three_step_result':execute(table,name)}
    enforce_actor_view('constant_tick')
    enforce_actor_view('public_supply')
    for priv in ('privileged_low','privileged_excess'):
        if out[priv]['information_audit']['leaking_state_pairs']==0:
            raise AssertionError('privileged negative control failed')
    return {'schema':'oxce.synthetic.r14.actor-information.v1','status':'PASS',
            'initial_states':96,'actions_per_rollout':3,'observation_classes':24,
            'actor_view':'(status,fuel,stock)','latent':'(low,excess)',
            'public_policies_compliant':2,'privileged_policies_correctly_rejected':2,
            'native_oxce':False,'scientific_result':False,'policies':out}

if __name__ == '__main__':
    if len(sys.argv)!=2:
        sys.exit('usage: policy.py GoRows.jsonl')
    print(json.dumps(run(load(sys.argv[1])),sort_keys=True,separators=(',',':')))
