"""Read-only qualification input from original, publicly-reviewed R7 Go reference."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'receipts/r7-qualified-payoffs.json'
EXPECTED_SHA='c318997cd69f2d7ce38168082ad64b82fb95772c4f2e9c343c8e30cd8cbb73d8'

def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(',',':')).encode()

def load():
    x=json.loads(BASE.read_text(encoding='utf-8'))
    if hashlib.sha256(canonical(x)).hexdigest()!=EXPECTED_SHA:
        raise ValueError('R7 baseline content changed')
    if x['total']!=12 or len(x['rows'])!=12 or x['nash_rows']!=9 or x['pareto_dominated_rows']!=3:
        raise ValueError('R7 baseline summary damaged')
    if len({(r['bonus_100'],r['player_a'],r['player_b']) for r in x['rows']})!=12:
        raise ValueError('duplicated/missing R7 cases')
    return x

def compare_rows(rows):
    reference=load()
    if rows!=reference['rows']:
        bad=[(i,a,b) for i,(a,b) in enumerate(zip(rows,reference['rows'])) if a!=b]
        raise ValueError(f'game payoff/strategy mismatch: count={len(rows)} first={bad[:1]}')
    return {'status':'PASS','rows':12,'baseline_sha256':EXPECTED_SHA,'weak_nash_profiles':9,'pareto_dominated_profiles':3}
