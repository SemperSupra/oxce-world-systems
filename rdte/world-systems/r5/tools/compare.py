#!/usr/bin/env python3
"""Fail-closed semantic comparator for original Go oracle and Mesa reference.

Full event/case records are compared by exact keys and values; no threshold,
score matching or ignored outcome fields.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path

FIELDS={'id','phase','stock_a','stock_b','demand_a','demand_b','shared','schedule','order','served_a','served_b','remaining_total','unmet_total','trace'}


def load(path):
    results={}
    for number,line in enumerate(Path(path).read_text(encoding='utf-8').splitlines(),1):
        row=json.loads(line)
        if set(row)!=FIELDS:
            raise ValueError(f'{path}:{number} unexpected fields: {set(row)^FIELDS}')
        rid=row['id']
        if rid in results:raise ValueError(f'{path}:{number} duplicate scenario id {rid}')
        if row['remaining_total']+row['served_a']+row['served_b']!=row['stock_a']+row['stock_b']:
            raise ValueError(f'{path}:{number} broken conservation')
        if min(row['served_a'],row['served_b'],row['unmet_total'])<0:
            raise ValueError(f'{path}:{number} negative service')
        if row['served_a']>row['demand_a'] or row['served_b']>row['demand_b']:
            raise ValueError(f'{path}:{number} impossible allocation')
        results[rid]=row
    return results


def compare(a,b):
    if set(a)!=set(b):
        raise ValueError(f'scenario coverage gap: only left={len(set(a)-set(b))}, only right={len(set(b)-set(a))}')
    bad=[i for i in sorted(a) if a[i]!=b[i]]
    if bad:raise ValueError(f'{len(bad)} semantic/trace mismatches; first={bad[0]} left={a[bad[0]]} right={b[bad[0]]}')
    return True


def summarize(data):
    orders={}
    modes={}
    transfer={}
    for r in data.values():
        key=(r['phase'],r['stock_a'],r['stock_b'],r['demand_a'],r['demand_b'],r['shared'],r['schedule'])
        orders.setdefault(key,{})[r['order']] = (r['served_a'],r['served_b'])
        key2=(r['phase'],r['stock_a'],r['stock_b'],r['demand_a'],r['demand_b'],r['shared'],r['order'])
        modes.setdefault(key2,{})[r['schedule']]=(r['served_a'],r['served_b'])
        key3=(r['phase'],r['stock_a'],r['stock_b'],r['demand_a'],r['demand_b'],r['schedule'],r['order'])
        transfer.setdefault(key3,{})[r['shared']]=r['served_a']+r['served_b']
    assert len(data)==7048 and len(orders)==3524 and len(modes)==3524
    order_sensitive=sum(x['AB']!=x['BA'] for x in orders.values())
    staged_failures=sum(x['AB']!=x['BA'] for k,x in orders.items() if k[-1]=='staged')
    isolated_order_failures=sum(x['AB']!=x['BA'] for k,x in orders.items() if not k[-2])
    schedule_difference=sum(x['staged']!=x['sequential'] for x in modes.values())
    transfer_gain=sum(x[True]>x[False] for x in transfer.values())
    regressions=sum(x[True]<x[False] for x in transfer.values())
    if staged_failures or isolated_order_failures or regressions:raise ValueError('null/invariant control failure')
    payload=''.join(json.dumps(data[id],sort_keys=True,separators=(',',':'))+'\n' for id in sorted(data))
    return {'schema':'oxce.synthetic.cross-engine.r5','result':'PASS','cases':len(data),
        'explore_cases':sum(v['phase']=='explore' for v in data.values()),
        'stress_cases':sum(v['phase']=='stress' for v in data.values()),
        'order_sensitive_groups':order_sensitive,'staged_order_failures':staged_failures,
        'isolated_order_failures':isolated_order_failures,'schedule_difference_groups':schedule_difference,
        'transfer_gain_groups':transfer_gain,'transfer_regression_groups':regressions,
        'canonical_rows_sha256':hashlib.sha256(payload.encode()).hexdigest(),
        'scientific_result':False,'native_oxce':False}


def main():
    p=argparse.ArgumentParser()
    p.add_argument('left');p.add_argument('right');a=p.parse_args()
    left,right=load(a.left),load(a.right)
    compare(left,right)
    print(json.dumps(summarize(left),sort_keys=True))

if __name__=='__main__':main()
