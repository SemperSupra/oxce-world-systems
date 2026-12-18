#!/usr/bin/env python3
"""One-step state-projection sufficiency checks over independently verified R12 toy refuel rows.
Source-safe finite test; never a stock OXCE runtime assertion.
"""
import argparse
import hashlib
import itertools
import json
from collections import defaultdict

EXPECTED_R12='bcf4ef4502b213764dfef31a63641bfa166f5327b732f6945df87a27960ff2c1'
PROJECTIONS={
    'fuel_and_supply': ('max','rate','fuel','stock'),
    'plus_low_latch': ('max','rate','fuel','stock','low'),
    'plus_excess_carry': ('max','rate','fuel','stock','excess'),
    'plus_weapon_state': ('max','rate','fuel','stock','rearming'),
    'omit_low_latch': ('max','rate','fuel','stock','excess','rearming'),
    'omit_excess_carry': ('max','rate','fuel','stock','low','rearming'),
    'omit_weapon_state': ('max','rate','fuel','stock','low','excess'),
    'complete': ('max','rate','fuel','stock','low','excess','rearming'),
}
IN_FIELDS={'max','rate','fuel','stock','excess','low','rearming'}
ROW_FIELDS={'id','input','stock','fuel','excess','low','status','warning','events'}

def unique(items):
    o={}
    for key,value in items:
        if key in o:raise ValueError('duplicate JSON key')
        o[key]=value
    return o

def load(path):
    records={}
    with open(path,encoding='utf-8') as fp:
        for num,line in enumerate(fp,1):
            record=json.loads(line,object_pairs_hook=unique,parse_constant=lambda k: (_ for _ in ()).throw(ValueError('nonfinite')))
            if set(record)!=ROW_FIELDS or set(record['input'])!=IN_FIELDS or not isinstance(record['events'],list):
                raise ValueError(f'not an R12 source row at {num}')
            if record['id'] in records:raise ValueError('duplicate scenario ID')
            records[record['id']]=record
    if len(records)!=2240:raise ValueError('incomplete original R12 factorial')
    canonical='\n'.join(json.dumps(records[k],sort_keys=True,separators=(',',':')) for k in sorted(records))+'\n'
    if hashlib.sha256(canonical.encode()).hexdigest()!=EXPECTED_R12:raise ValueError('R12 immutable source digest mismatch')
    return records

def signature(r,scope):
    o=(r['status'],r['warning'],r['fuel'],r['stock'],tuple(r['events']))
    if scope=='full':o+=(r['excess'],r['low'])
    return o

def evaluate(rows):
    result={'schema':'oxce.synthetic.r13.abstraction.v1','status':'PASS','baseline_cases':len(rows),
            'baseline_digest':EXPECTED_R12,'evidence_tier':'SYNTHETIC_METHOD','native_oxce':False,'projections':{}}
    for name,attrs in PROJECTIONS.items():
        groups=defaultdict(list)
        for r in rows.values():
            groups[tuple(r['input'][k] for k in attrs)].append(r)
        examined=0;visible=0;full=0;counterexample=None
        for members in groups.values():
            for left,right in itertools.combinations(sorted(members,key=lambda r:r['id']),2):
                examined+=1
                changed_visible=signature(left,'visible')!=signature(right,'visible')
                changed_full=signature(left,'full')!=signature(right,'full')
                visible+=int(changed_visible)
                full+=int(changed_full)
                if changed_visible:
                    pair=[left['id'],right['id']]
                    if counterexample is None or pair<counterexample:counterexample=pair
        result['projections'][name]={'groups':len(groups),'within_group_pairs':examined,
                                    'ambiguous_visible_pairs':visible,'ambiguous_full_state_pairs':full,
                                    'first_visible_counterexample':counterexample}
    if result['projections']['complete']['ambiguous_full_state_pairs']!=0:raise AssertionError('complete projection not unique')
    if result['projections']['fuel_and_supply']['ambiguous_visible_pairs']==0:raise AssertionError('expected lost state')
    if result['projections']['omit_low_latch']['ambiguous_visible_pairs']==0:raise AssertionError('expected latch effect')
    if result['projections']['omit_weapon_state']['ambiguous_visible_pairs']==0:raise AssertionError('expected weapon status effect')
    return result

def main():
    p=argparse.ArgumentParser();p.add_argument('r12_priority_jsonl'); a=p.parse_args()
    print(json.dumps(evaluate(load(a.r12_priority_jsonl)),sort_keys=True,separators=(',',':')))

if __name__=='__main__':main()
