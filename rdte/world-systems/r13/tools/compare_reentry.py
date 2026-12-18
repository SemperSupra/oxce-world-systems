#!/usr/bin/env python3
"""Strict complete-case Go/Python comparator for the original re-entry toy."""
import hashlib,json,re,sys
from collections import defaultdict
FIELDS={'id','input','status','weapon_rearming','transitions'}
FACTORS={'status','fuel','ammo','disabled','sequence'}
STATES={'READY','REFUELLING','REARMING','REPAIRS','OUT'}
SEQ={'','F','A','X','FA','AF'}

def pairs(items):
    d={}
    for k,v in items:
        if k in d:raise ValueError('duplicate JSON key')
        d[k]=v
    return d

def load(path):
    out={}
    with open(path,encoding='utf8') as fp:
        for line in fp:
            r=json.loads(line,object_pairs_hook=pairs,parse_constant=lambda k: (_ for _ in ()).throw(ValueError('nonfinite JSON')))
            if set(r)!=FIELDS or set(r['input'])!=FACTORS:raise ValueError('wrong shape')
            c=r['input']
            if c['status'] not in STATES or type(c['fuel']) is not int or c['fuel'] not in (0,1,2) or type(c['ammo']) is not int or c['ammo'] not in (0,1,2) or type(c['disabled']) is not bool or c['sequence'] not in SEQ:raise ValueError('bad factors')
            ident=f"{c['status']}/f{c['fuel']}/a{c['ammo']}/d{str(c['disabled']).lower()}/q{c['sequence']}"
            if r['id']!=ident or ident in out:raise ValueError('bad/duplicate ID')
            if r['status'] not in STATES or type(r['weapon_rearming']) is not bool or not isinstance(r['transitions'],list):raise ValueError('bad state')
            if any(not isinstance(s,str) or not re.fullmatch(r'[AF]:[A-Z]+>[A-Z]+',s) for s in r['transitions']):raise ValueError('bad event')
            if c['status'] in ('REPAIRS','OUT') and (r['status']!=c['status'] or r['transitions']):raise ValueError('held status control')
            out[ident]=r
    if len(out)!=540:raise ValueError('incomplete factorial')
    return out

def compare(a,b):
    x,y=load(a),load(b)
    if set(x)!=set(y):raise ValueError('case set mismatch')
    for k in sorted(x):
        if x[k]!=y[k]:raise ValueError('divergent full state or event '+k)
    values=list(x.values());groups=defaultdict(dict)
    for r in values:
        c=r['input'];groups[(c['status'],c['fuel'],c['ammo'],c['disabled'])][c['sequence']]=r
    counts={'ready_to_refuel':0,'ready_to_rearm':0,'rearm_from_refuel':0,'arrival_sequence_trace_differences':0,'arrival_sequence_final_differences':0,'held_status_changes':0}
    for r in values:
        c=r['input']
        if c['status']=='READY' and r['status']=='REFUELLING':counts['ready_to_refuel']+=1
        if c['status']=='READY' and r['status']=='REARMING':counts['ready_to_rearm']+=1
        if c['status']=='REFUELLING' and r['status']=='REARMING':counts['rearm_from_refuel']+=1
        if c['status'] in ('REPAIRS','OUT') and r['status']!=c['status']:counts['held_status_changes']+=1
    for pair in groups.values():
        if pair['FA']['transitions']!=pair['AF']['transitions']:counts['arrival_sequence_trace_differences']+=1
        if pair['FA']['status']!=pair['AF']['status']:counts['arrival_sequence_final_differences']+=1
    canonical='\n'.join(json.dumps(x[k],sort_keys=True,separators=(',',':')) for k in sorted(x))+'\n'
    result={'schema':'oxce.synthetic.r13.reentry.v1','status':'PASS','rows':540,'groups':len(groups),'counts':counts,
            'canonical_sha256':hashlib.sha256(canonical.encode()).hexdigest(),'native_oxce':False,'synthetic_only':True}
    if counts['ready_to_refuel']==0 or counts['ready_to_rearm']==0 or counts['rearm_from_refuel']==0 or counts['held_status_changes']!=0:raise ValueError('missing positive/null controls')
    return result
if __name__=='__main__':
    try:
        if len(sys.argv)!=3:raise ValueError('usage: compare_reentry.py GO.jsonl PY.jsonl')
        print(json.dumps(compare(sys.argv[1],sys.argv[2]),sort_keys=True,separators=(',',':')))
    except (ValueError,TypeError,OSError) as exc:print('R13_FAIL_CLOSED',exc,file=sys.stderr);sys.exit(1)
