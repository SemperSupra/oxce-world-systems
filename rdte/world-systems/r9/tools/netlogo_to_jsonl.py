#!/usr/bin/env python3
"""Convert explicit R9 NetLogo integer cell/action journal rows to R6 JSONL; fail closed.
No NetLogo-dependent imports, credentials, or hidden state.
"""
import json,sys,re
from pathlib import Path
PATTERN = re.compile(r'^([0-2]{3})/([0-2]{3})/r([012])/([FR])$')
EVENT=re.compile(r'^([012])<-([012]):([1-9][0-9]*)$')

def convert(text):
    ids=set()
    output=[]
    for num,line in enumerate(text.splitlines(),1):
        parts=line.split('|')
        if len(parts)!=4:raise ValueError(f'line {num}: exactly four pipe-separated columns required')
        key,sv,rv,evs=parts
        m=PATTERN.fullmatch(key)
        if not m or key in ids:raise ValueError(f'line {num}: bad/duplicate scenario ID')
        ids.add(key)
        stock=list(map(int,m.group(1)));demand=list(map(int,m.group(2)))
        radius=int(m.group(3));order=m.group(4)
        def numbers(v):
            fields=v.split(',')
            if len(fields)!=3 or any(not re.fullmatch(r'[0-2]',z) for z in fields):
                raise ValueError(f'line {num}: bad vector')
            return list(map(int,fields))
        served=numbers(sv);remaining=numbers(rv)
        events=[] if evs=='' else evs.split(';')
        for evt in events:
            em=EVENT.fullmatch(evt)
            if not em or abs(int(em[1])-int(em[2]))>radius:raise ValueError(f'line {num}: illegal event')
        if sum(stock)!=sum(served)+sum(remaining) or any(x>y for x,y in zip(served,demand)):
            raise ValueError(f'line {num}: law invalid')
        output.append(dict(id=key,stock=stock,demand=demand,radius=radius,order=order,
                           served=served,remaining=remaining,events=events))
    if len(output)!=4374:raise ValueError(f'incomplete factorial: {len(output)}')
    return output

if __name__=='__main__':
    try:
        for obj in convert(Path(sys.argv[1]).read_text()):
            print(json.dumps(obj,sort_keys=True,separators=(',',':')))
    except (OSError,ValueError,IndexError) as e:
        print('FAIL:',e,file=sys.stderr);sys.exit(1)
