"""Strict Go/independent Python payoff comparison, fail closed."""
import hashlib,json,sys
from pathlib import Path

def compare(a,b):
    if set(a)!=set(b) or a['schema']!=b['schema']: raise ValueError('schema divergence')
    if a!=b: raise ValueError('payoff or game theoretic decision divergence')
    if len({(r['bonus_100'],r['player_a'],r['player_b']) for r in a['rows']}) != 12: raise ValueError('missing/duplicate cells')
    if a['nash_rows'] !=9 or a['pareto_dominated_rows']!=3: raise ValueError('unexpected equilibrium count')
    canonical=json.dumps(a,sort_keys=True,separators=(',',':')).encode()
    return dict(status='PASS',rows=len(a['rows']),sha256=hashlib.sha256(canonical).hexdigest(),pure_nash=a['nash_rows'],pareto_dominated=a['pareto_dominated_rows'])
if __name__=='__main__':
    x=json.loads(Path(sys.argv[1]).read_text());y=json.loads(Path(sys.argv[2]).read_text());print(json.dumps(compare(x,y),sort_keys=True))
