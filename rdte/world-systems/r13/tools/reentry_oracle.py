#!/usr/bin/env python3
"""Independent decision-table oracle for artificial arrival-triggered status re-entry."""
import itertools,json
STATUSES=('READY','REFUELLING','REARMING','REPAIRS','OUT')
SEQUENCES=('','F','A','X','FA','AF')

def evaluate(c):
    s=c['status'];changes=[];armed=False
    for event in c['sequence']:
        previous=s
        eligible=s in ('READY','REFUELLING')
        if eligible and event=='A' and c['ammo']<2 and not c['disabled']:
            s='REARMING';armed=True
        elif eligible and event=='F' and s=='READY' and c['fuel']<2:
            s='REFUELLING'
        if previous!=s:changes.append(f'{event}:{previous}>{s}')
    return {'id':f"{c['status']}/f{c['fuel']}/a{c['ammo']}/d{str(c['disabled']).lower()}/q{c['sequence']}",
            'input':c,'status':s,'weapon_rearming':armed,'transitions':changes}
def run():
    for status,fuel,ammo,disabled,sequence in itertools.product(STATUSES,range(3),range(3),(False,True),SEQUENCES):
        yield evaluate({'status':status,'fuel':fuel,'ammo':ammo,'disabled':disabled,'sequence':sequence})
if __name__=='__main__':
    for r in run():print(json.dumps(r,sort_keys=True,separators=(',',':')))
