#!/usr/bin/env python3
"""R15 strict independent row parity and causal-policy evaluation, Python stdlib only."""
from __future__ import annotations
import hashlib,itertools,json,re,sys
from collections import Counter,defaultdict
from pathlib import Path

EXPECTED={'allocation':1728,'information':8748}
ALLOCATION_POLICIES=('fixed','rotate','ratio','slack')
INFO_POLICIES=('fixed','rotate','absolute','ratio','slack')

def unique_pairs(items):
    out={}
    for key,value in items:
        if key in out: raise ValueError(f'duplicate JSON key {key}')
        out[key]=value
    return out

def strict_json(text):
    return json.loads(text,object_pairs_hook=unique_pairs,
                      parse_constant=lambda v:(_ for _ in ()).throw(ValueError('nonfinite JSON')))

def vector(x,n=3,lo=0,hi=100):
    return type(x) is list and len(x)==n and all(type(v) is int and lo<=v<=hi for v in x)

def allocation_id(c):
    return 'd'+''.join(map(str,c['demand']))+'/a'+''.join(map(str,c['arrival']))

def information_id(c):
    return ('d'+''.join(map(str,c['demand']))+'/s'+''.join(map(str,c['served']))
            +'/t'+str(c['time'])+'/k'+str(c['stock']))

def check_allocation(row):
    if type(row) is not dict or set(row)!={'id','input','policies','offline_future_oracle'}:
        raise ValueError('allocation schema')
    c=row['input']
    if type(c) is not dict or set(c)!={'demand','arrival'} or not vector(c['demand'],lo=1,hi=3) or not vector(c['arrival'],hi=3):
        raise ValueError('allocation input')
    if row['id']!=allocation_id(c): raise ValueError('allocation forged identity')
    if type(row['policies']) is not dict or set(row['policies'])!=set(ALLOCATION_POLICIES):raise ValueError('allocation policy schema')
    oracle=row['offline_future_oracle']
    if type(oracle) is not dict or set(oracle)!={'served','remaining_stock','total','min_satisfaction_12','reachable_final_vectors'}:
        raise ValueError('oracle schema')
    for name,p in list(row['policies'].items())+[('oracle',oracle)]:
        if type(p) is not dict or not vector(p['served'],lo=0,hi=3) or any(x>y for x,y in zip(p['served'],c['demand'])):
            raise ValueError('served illegality')
        if any(type(p[x]) is not int for x in ('remaining_stock','total','min_satisfaction_12')):
            raise ValueError('noninteger quantity')
        total=sum(p['served'])
        fair=min(12*s//d for s,d in zip(p['served'],c['demand']))
        if total!=p['total'] or fair!=p['min_satisfaction_12'] or p['remaining_stock']+total!=sum(c['arrival']):
            raise ValueError('resource/fairness conservation')
        if p['remaining_stock']<0:raise ValueError('negative stock')
        if name=='oracle':
            if type(p['reachable_final_vectors']) is not int or p['reachable_final_vectors']<=0:raise ValueError('invalid oracle domain')
        else:
            if set(p)!={'served','remaining_stock','total','min_satisfaction_12','events'} or type(p['events']) is not list:
                raise ValueError('policy outcome fields')
            served=[0,0,0];stock=0;eventidx=0
            for tick in range(3):
                stock+=c['arrival'][tick]
                touched=set()
                while eventidx<len(p['events']) and isinstance(p['events'][eventidx],str) and p['events'][eventidx].startswith(f't{tick}:'):
                    event=p['events'][eventidx]
                    m=re.fullmatch(r't([012]):a([012])',event)
                    if not m:raise ValueError('invalid service event')
                    actor=int(m[2]);ticklabel=int(m[1])
                    if ticklabel!=tick or actor in touched or served[actor]>=c['demand'][actor] or stock<1:
                        raise ValueError('illegal service event')
                    touched.add(actor);served[actor]+=1;stock-=1;eventidx+=1
            if eventidx!=len(p['events']) or served!=p['served'] or stock!=p['remaining_stock']:
                raise ValueError('journal/state mismatch')
            if p['total']>oracle['total'] or (p['total']==oracle['total'] and p['min_satisfaction_12']>oracle['min_satisfaction_12']):
                raise ValueError('policy exceeds known offline oracle')

def check_information(row):
    if type(row) is not dict or set(row)!={'id','input','public_observation','orders'}:raise ValueError('information schema')
    c=row['input'];p=row['public_observation']
    if type(c) is not dict or set(c)!={'demand','served','time','stock'} or not vector(c['demand'],lo=1,hi=3) or not vector(c['served'],hi=3):
        raise ValueError('information input')
    if any(s>d for s,d in zip(c['served'],c['demand'])) or type(c['time']) is not int or c['time'] not in (0,1,2) or type(c['stock']) is not int or c['stock'] not in (0,1,2,3):
        raise ValueError('information ranges')
    if row['id']!=information_id(c):raise ValueError('information forged identity')
    if type(p) is not dict or set(p)!={'served','active','time','stock'} or p['served']!=c['served'] or p['time']!=c['time'] or p['stock']!=c['stock']:
        raise ValueError('privileged field in public observation')
    if type(p['active']) is not list or any(type(x) is not bool for x in p['active']) or p['active']!=[s<d for s,d in zip(c['served'],c['demand'])]:
        raise ValueError('forged activity mask')
    if type(row['orders']) is not dict or set(row['orders'])!=set(INFO_POLICIES):raise ValueError('policy set')
    for policy,order in row['orders'].items():
        if not vector(order,lo=0,hi=2) or set(order)!={0,1,2}:raise ValueError('invalid action permutation')
        if any(not p['active'][order[i]] and p['active'][order[j]] for i in range(3) for j in range(i+1,3)):
            raise ValueError('inactive actor granted precedence')

def load(path,mode):
    out={}
    with open(path,encoding='utf-8') as file:
        for lineno,line in enumerate(file,1):
            row=strict_json(line)
            if mode=='allocation':check_allocation(row)
            else:check_information(row)
            key=row['id']
            if key in out:raise ValueError(f'duplicate id at line {lineno}')
            out[key]=row
    if len(out)!=EXPECTED[mode]:raise ValueError('missing/extra factorial cases')
    if mode=='allocation':
        expected={'d'+''.join(map(str,d))+'/a'+''.join(map(str,a)) for d in itertools.product((1,2,3),repeat=3) for a in itertools.product((0,1,2,3),repeat=3)}
    else:
        expected={information_id(dict(demand=list(d),served=list(s),time=t,stock=k)) for d in itertools.product((1,2,3),repeat=3) for s in itertools.product(*(range(v+1) for v in d)) for t in range(3) for k in range(4)}
    if set(out)!=expected:raise ValueError('factorial domain differs')
    return out

def metrics_allocation(rows):
    stats={}
    for policy in ALLOCATION_POLICIES:
        counts=Counter()
        for row in rows.values():
            p=row['policies'][policy]
            base=row['policies']['fixed']
            oracle=row['offline_future_oracle']
            counts['total_below_oracle']+=p['total']<oracle['total']
            counts['fairness_below_oracle_at_optimal_total']+=(p['total']==oracle['total'] and p['min_satisfaction_12']<oracle['min_satisfaction_12'])
            counts['total_below_fixed']+=p['total']<base['total']
            counts['total_above_fixed']+=p['total']>base['total']
            diff=p['min_satisfaction_12']-base['min_satisfaction_12']
            counts['fairness_gt_fixed']+=diff>0
            counts['fairness_lt_fixed']+=diff<0
            counts['fairness_eq_fixed']+=diff==0
        stats[policy]=dict(counts)
    ratio_worse=next((x for x in (rows[k] for k in sorted(rows)) if x['policies']['ratio']['min_satisfaction_12']<x['policies']['fixed']['min_satisfaction_12']),None)
    if ratio_worse is None:raise ValueError('null red-team falsifier')
    return {'policies':stats,'ratio_fairness_counterexample':ratio_worse['id'],'offline_oracle_privileged':True}

def metrics_information(rows):
    groups=defaultdict(list)
    for row in rows.values():
        o=row['public_observation']
        key=(o['time'],o['stock'],tuple(o['served']),tuple(o['active']))
        groups[key].append(row)
    counts={}
    witness={}
    for policy in INFO_POLICIES:
        ambiguous=0;ambiguous_first=0;disagreeing_pairs=0
        for k in sorted(groups):
            g=sorted(groups[k],key=lambda x:x['id'])
            signatures={tuple(x['orders'][policy]) for x in g}
            firsts={next((id for id in x['orders'][policy] if x['public_observation']['active'][id]),-1) for x in g}
            if len(signatures)>1:
                ambiguous+=1
                if policy not in witness:
                    first=g[0]
                    other=next(x for x in g if x['orders'][policy]!=first['orders'][policy])
                    witness[policy]={'state_a':first['id'],'state_b':other['id'],'public_state':list(k[:2])+[list(k[2]),list(k[3])]}
            if len(firsts)>1:ambiguous_first+=1
            disagreeing_pairs+=sum(a['orders'][policy]!=b['orders'][policy] for i,a in enumerate(g) for b in g[i+1:])
        counts[policy]={'ambiguous_public_observation_classes':ambiguous,'ambiguous_first_choice_classes':ambiguous_first,'distinct_hidden_state_pairs_with_different_orders':disagreeing_pairs}
    if any(counts[x]['ambiguous_public_observation_classes'] for x in ('fixed','rotate','absolute')):raise ValueError('legal public policy leaked hidden state')
    if any(counts[x]['ambiguous_first_choice_classes']==0 for x in ('ratio','slack')):raise ValueError('hidden policy leakage control not detected')
    return {'observed_public_classes':len(groups),'policy_leakage':counts,'first_witnesses':witness}

def compare(a,b,mode):
    if mode not in EXPECTED:raise ValueError('unsupported research mode')
    one,two=load(a,mode),load(b,mode)
    if set(one)!=set(two):raise ValueError('missing independent source row')
    for k in sorted(one):
        if one[k]!=two[k]:
            key=next((name for name in sorted(one[k]) if one[k][name]!=two[k].get(name)),None)
            raise ValueError(f'first oracle divergence {k} field {key}')
    canonical='\n'.join(json.dumps(one[k],sort_keys=True,separators=(',',':'),ensure_ascii=True) for k in sorted(one))+'\n'
    data=metrics_allocation(one) if mode=='allocation' else metrics_information(one)
    return {'schema':f'oxce.synthetic.r15.{mode}.v1','status':'PASS','rows':len(one),'canonical_sha256':hashlib.sha256(canonical.encode()).hexdigest(),
            'source_informed_only':False,'native_oxce':False,'scientific_result':False,**data}

if __name__=='__main__':
    try:
        if len(sys.argv)!=4:raise ValueError('usage: compare.py MODE GO.jsonl PYTHON.jsonl')
        print(json.dumps(compare(sys.argv[2],sys.argv[3],sys.argv[1]),sort_keys=True,separators=(',',':')))
    except (ValueError,OSError) as exc:
        print('R15_FAIL_CLOSED:',exc,file=sys.stderr);sys.exit(1)
