#!/usr/bin/env python3
"""Fail-closed JSONL comparator and invariant checker, no third-party deps."""
import hashlib,json,sys
from collections import defaultdict
EXPECTED={'id','stock','demand','radius','order','served','remaining','events'}
def get(path):
    seen={}
    with open(path,encoding='utf-8') as f:
        for line_num,line in enumerate(f,1):
            def pairs(items):
                d={}
                for k,v in items:
                    if k in d:raise ValueError(f'duplicate JSON key {k}')
                    d[k]=v
                return d
            o=json.loads(line,object_pairs_hook=pairs,parse_constant=lambda k: (_ for _ in ()).throw(ValueError('nonfinite')))
            if set(o)!=EXPECTED:raise ValueError(f'unsupported fields row {line_num}')
            k=o['id']
            if not isinstance(k,str) or k in seen:raise ValueError(f'duplicate/invalid id {k}')
            if o['radius'] not in (0,1,2) or o['order'] not in ('F','R'):raise ValueError('invalid intervention')
            for a in ('stock','demand','served','remaining'):
                if not isinstance(o[a],list) or len(o[a])!=3 or any(type(v)!=int or v<0 or v>2 for v in o[a]):raise ValueError('illegal resource vector')
            if any(o['served'][i]>o['demand'][i] for i in range(3)):raise ValueError('exceeded demand')
            if sum(o['served'])+sum(o['remaining'])!=sum(o['stock']):raise ValueError('conservation')
            for e in o['events']:
                import re
                m=re.fullmatch(r'([012])<-([012]):([1-9][0-9]*)',e)
                if not m or abs(int(m.group(1))-int(m.group(2)))>o['radius']:raise ValueError('illegal remote transfer')
            seen[k]=o
    return seen

def compare(a,b):
    x,y=get(a),get(b)
    if set(x)!=set(y):raise ValueError('missing or surplus experimental cells')
    if len(x)!=3**6*3*2:raise ValueError('incomplete factorial design')
    for k in sorted(x):
        if x[k]!=y[k]:
            fields={f:(x[k].get(f),y[k].get(f)) for f in EXPECTED if x[k].get(f)!=y[k].get(f)}
            raise ValueError(f'{k}: mismatch {fields}')
    total=defaultdict(list)
    order_changed=0
    for k,row in x.items():
        group=(tuple(row['stock']),tuple(row['demand']),row['radius'])
        total[group].append(row)
    radius_gains={1:0,2:0};radius_regressions={1:0,2:0};order_changes_by_radius={0:0,1:0,2:0};score_by_group={}
    for (stock,demand,radius),rows in total.items():
        if len(rows)!=2:raise ValueError('pair missing')
        f,r=sorted(rows,key=lambda a:a['order'])
        if f['order']!='F' or r['order']!='R':raise ValueError('order missing')
        if f['served']!=r['served']:
            order_changes_by_radius[radius]+=1
        if radius==0 and f['served']!=r['served']:raise ValueError('local scheduling control failed')
        if radius==2 and sum(f['served'])!=sum(r['served']):raise ValueError('global capacity control failed')
        score_by_group[(stock,demand,radius)]=sum(f['served'])
    for stock in __import__('itertools').product(range(3),repeat=3):
        for demand in __import__('itertools').product(range(3),repeat=3):
            prior=score_by_group[(stock,demand,0)]
            for radius in (1,2):
                current=score_by_group[(stock,demand,radius)]
                if current>prior:radius_gains[radius]+=1
                if current<prior:radius_regressions[radius]+=1
                prior=current
    canonical='\n'.join(json.dumps(x[k],sort_keys=True,separators=(',',':')) for k in sorted(x))+'\n'
    return {'schema':'oxce.synthetic.r6.spatial.v1','status':'PASS','rows':len(x),'paired_scenario_groups':len(total),
        'order_changed_by_radius':order_changes_by_radius,'radius_gain_steps':radius_gains,'radius_regression_steps':radius_regressions,
        'canonical_rows_sha256':hashlib.sha256(canonical.encode()).hexdigest(),'scientific_result':False,'native_oxce':False}
if __name__=='__main__':
    try:print(json.dumps(compare(sys.argv[1],sys.argv[2]),sort_keys=True))
    except (ValueError,OSError) as exc:print('FAIL:',exc,file=sys.stderr);sys.exit(1)
