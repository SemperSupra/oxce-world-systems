#!/usr/bin/env python3
"""Fail-closed R12 complete-row source-informed comparator, stdlib only."""
from __future__ import annotations
from collections import defaultdict
import hashlib
import json
import re
import sys

MODE_COUNTS = {'priority': 2240, 'refuel': 7200}
FIELDS = {
    'priority': {'id','input','stock','fuel','excess','low','status','warning','events'},
    'refuel': {'id','input','stock','fuel','excess','low','status','warnings','partial_ready','full','events'},
}

def unique_pairs(items):
    out = {}
    for key, value in items:
        if key in out:
            raise ValueError(f'duplicate JSON key {key}')
        out[key] = value
    return out

def rows(path, mode):
    out = {}
    with open(path, encoding='utf-8') as f:
        for line_num, line in enumerate(f, 1):
            try:
                row = json.loads(line, object_pairs_hook=unique_pairs,
                                 parse_constant=lambda value: (_ for _ in ()).throw(ValueError('nonfinite JSON value')))
            except (TypeError, ValueError) as e:
                raise ValueError(f'line {line_num}: {e}') from e
            if not isinstance(row, dict) or set(row) != FIELDS[mode]:
                raise ValueError(f'line {line_num}: unknown fields')
            ident = row['id']
            if not isinstance(ident, str) or not re.fullmatch(r'[A-Za-z0-9/]+',ident) or ident in out:
                raise ValueError('bad or duplicate case ID')
            case = row['input']
            if not isinstance(case, dict) or any(type(v) not in (int,bool,str,list) for v in case.values()):
                raise ValueError('invalid case')
            rate, mx = case.get('rate'), case.get('max')
            if type(rate) is not int or rate < 1 or rate > 4 or type(mx) is not int or mx < 1 or mx > 4:
                raise ValueError('invalid numeric case')
            if mode == 'priority':
                if set(case) != {'max','rate','fuel','stock','excess','low','rearming'}:
                    raise ValueError('unexpected priority input')
                if any(type(case[name]) is not int for name in ('fuel','stock','excess')) or any(type(case[name]) is not bool for name in ('low','rearming')):
                    raise ValueError('invalid priority input types')
                if not (0 <= case['fuel'] <= mx and 0 <= case['stock'] <= 3 and 0 <= case['excess'] < rate):
                    raise ValueError('invalid priority ranges')
                expected_id=(f'm{mx}/r{rate}/f{case["fuel"]}/s{case["stock"]}/e{case["excess"]}'
                             f'/l{str(case["low"]).lower()}/w{str(case["rearming"]).lower()}')
            else:
                if set(case) != {'max','rate','fuel','stock','cargo','low','phase','order'}:
                    raise ValueError('unexpected refuel input')
                if mx not in (2,3) or rate not in (1,2) or type(case['stock']) is not int or type(case['cargo']) is not int or not (0 <= case['stock'] <= 2 and 0 <= case['cargo'] <= 2):
                    raise ValueError('invalid refuel bounds')
                if (not isinstance(case['fuel'],list) or len(case['fuel']) != 2 or any(type(v) is not int or v<0 or v>mx for v in case['fuel'])
                    or not isinstance(case['low'],list) or len(case['low']) != 2 or any(type(v) is not bool for v in case['low'])
                    or case['phase'] not in ('before','after') or case['order'] not in ('F','R')):
                    raise ValueError('invalid refuel scenario')
                expected_id=(f'm{mx}/r{rate}/s{case["stock"]}/c{case["cargo"]}'
                             f'/f{case["fuel"][0]}{case["fuel"][1]}'
                             f'/l{str(case["low"][0]).lower()}{str(case["low"][1]).lower()}'
                             f'/{case["phase"]}/{case["order"]}')
            if ident != expected_id:
                raise ValueError('mismatched case ID and inputs')
            stock, fuel, excess = row['stock'], row['fuel'], row['excess']
            initial_stock,initial_fuel,initial_excess=case['stock'],case['fuel'],case.get('excess',0)
            if mode == 'refuel':
                if type(stock) is not int or stock < 0 or len(fuel)!=2 or len(excess)!=2:
                    raise ValueError('invalid shared state')
                if any(type(x) is not int or x<0 or x>mx for x in fuel):
                    raise ValueError('fuel bound')
                if any(type(x) is not int or x<0 or x>=rate for x in excess):
                    raise ValueError('excess bound')
                if fuel[0]+fuel[1]+sum(excess)+stock*rate != sum(initial_fuel)+(initial_stock+case['cargo'])*rate:
                    raise ValueError('conservation')
                if not isinstance(row['status'], list) or set(row['status'])-{'REFUELLING','READY'}:
                    raise ValueError('illegal status')
            else:
                if any(type(x) is not int for x in (stock,fuel,excess)) or stock<0 or fuel<0 or fuel>mx or excess<0 or excess>=rate:
                    raise ValueError('fuel accounting')
                if fuel+stock*rate+excess != initial_fuel+initial_stock*rate+initial_excess:
                    raise ValueError('conservation')
                if row['status'] not in {'REFUELLING','READY','REARMING'}:
                    raise ValueError('illegal status')
            event_regex = (r'(?:consume:1|refund:[1-9][0-9]*|shortage)' if mode=='priority'
                           else r't[012]:(?:arrive:[1-9][0-9]*|c[01]:(?:consume|shortage|refund:[1-9][0-9]*))')
            if not isinstance(row['events'], list) or not all(isinstance(e,str) and re.fullmatch(event_regex,e) for e in row['events']):
                raise ValueError('event syntax')
            out[ident] = row
    return out

def evaluate(first, second, mode):
    if mode not in MODE_COUNTS:raise ValueError('unsupported mode')
    a,b=rows(first,mode),rows(second,mode)
    if len(a)!=MODE_COUNTS[mode] or set(a)!=set(b):
        raise ValueError('missing/extra factorial cases')
    for key in sorted(a):
        if a[key]!=b[key]:
            diff={name:(a[key][name],b[key][name]) for name in sorted(FIELDS[mode]) if a[key][name]!=b[key][name]}
            raise ValueError(f'{key}: first mismatching field {diff}')
    canonical='\n'.join(json.dumps(a[key],sort_keys=True,separators=(',',':')) for key in sorted(a))+'\n'
    summary={'schema':f'oxce.synthetic.source-refuel-r12.{mode}.v1','status':'PASS','rows':len(a),
             'canonical_sha256':hashlib.sha256(canonical.encode()).hexdigest(),'native_oxce':False,
             'source_informed_only':True,'scientific_result':False}
    if mode=='priority':
        summary.update(partial_ready=sum(x['status']=='READY' and x['fuel']<x['input']['max'] for x in a.values()),
                       rearming_status=sum(x['status']=='REARMING' for x in a.values()),
                       refund_events=sum(any(z.startswith('refund:') for z in x['events']) for x in a.values()),
                       zero_fuel_low_suppressed=sum(x['input']['stock']==0 and x['input']['fuel']==0 and x['input']['low'] and not x['warning'] for x in a.values()))
    else:
        groups=defaultdict(dict)
        phases=defaultdict(dict)
        for x in a.values():
            c=x['input']
            ko=(c['max'],c['rate'],c['stock'],c['cargo'],tuple(c['fuel']),tuple(c['low']),c['phase'])
            kp=(c['max'],c['rate'],c['stock'],c['cargo'],tuple(c['fuel']),tuple(c['low']),c['order'])
            groups[ko][c['order']]=x
            phases[kp][c['phase']]=x
        if len(groups)*2!=len(a) or len(phases)*2!=len(a):raise ValueError('broken pairing')
        def signature(x):
            return (tuple(x['fuel']),tuple(x['low']),tuple(x['status']),tuple(x['excess']))
        changed_order=sum(signature(g['F'])!=signature(g['R']) for g in groups.values())
        changed_phase=sum(signature(p['before'])!=signature(p['after']) for p in phases.values())
        null_failures=sum(signature(p['before'])!=signature(p['after']) for k,p in phases.items() if k[3]==0)
        if null_failures:raise ValueError('no-arrival null treatment affected results')
        summary.update(order_affected_pairs=changed_order,arrival_phase_affected_pairs=changed_phase,
                       no_arrival_phase_control_failures=null_failures,
                       partial_ready_cases=sum(x['partial_ready']>0 for x in a.values()),
                       warning_cases=sum(x['warnings']>0 for x in a.values()),
                       groups_order=len(groups),groups_phase=len(phases))
    return summary

if __name__=='__main__':
    try:
        if len(sys.argv)!=4:raise ValueError('usage: compare.py MODE GO.jsonl PYTHON.jsonl')
        print(json.dumps(evaluate(sys.argv[2],sys.argv[3],sys.argv[1]),sort_keys=True,separators=(',',':')))
    except (ValueError,OSError) as exc:
        print('R12_FAIL_CLOSED',exc,file=sys.stderr);sys.exit(1)
