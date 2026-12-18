#!/usr/bin/env python3
"""Independent fail-closed Go/Python complete transition table comparator."""
from __future__ import annotations
import hashlib
import json
import re
import sys
from pathlib import Path
from tools.oracle import ident, states, ACTIONS, STATUS

KEYS = {'id', 'state', 'action', 'next', 'events'}
STATE_KEYS = {'fuel', 'stock', 'low', 'excess', 'status'}
ALLOWED_EVENTS = {'arrive', 'reactivate', 'consume', 'refund', 'shortage'}


def unique_pairs(pairs):
    result = {}
    for k, v in pairs:
        if k in result:
            raise ValueError('duplicate JSON key')
        result[k] = v
    return result


def validate_state(s):
    if type(s) is not dict or set(s) != STATE_KEYS:
        raise ValueError('bad state fields')
    if type(s['fuel']) is not int or s['fuel'] not in range(4):
        raise ValueError('fuel out of range')
    if type(s['stock']) is not int or s['stock'] not in range(3):
        raise ValueError('stock out of range')
    if type(s['excess']) is not int or s['excess'] not in range(2):
        raise ValueError('excess out of range')
    if type(s['low']) is not bool or s['status'] not in STATUS:
        raise ValueError('bad latch or status')


def load(path):
    found = {}
    with open(path, encoding='utf-8') as f:
        for line in f:
            if len(line) > 10240:
                raise ValueError('oversized row')
            row = json.loads(line, object_pairs_hook=unique_pairs,
                             parse_constant=lambda v: (_ for _ in ()).throw(ValueError('nonfinite')))
            if not isinstance(row, dict) or set(row) != KEYS:
                raise ValueError('unknown row fields')
            s, n = row['state'], row['next']
            validate_state(s); validate_state(n)
            if type(row['id']) is not str or row['id'] != ident(s) or row['action'] not in ACTIONS:
                raise ValueError('forged id/action')
            if type(row['events']) is not list or any(type(e) is not str or e not in ALLOWED_EVENTS for e in row['events']):
                raise ValueError('malformed events')
            k = (row['id'], row['action'])
            if k in found:
                raise ValueError('duplicate experiment cell')
            if (n['fuel'] + 2*n['stock'] + n['excess'] - (s['fuel']+2*s['stock']+s['excess'])) != (2 if 'arrive' in row['events'] else 0):
                raise ValueError('conservation violated')
            found[k] = row
    expected = {(ident(s), a) for s in states() for a in ACTIONS}
    if set(found) != expected or len(found) != 192:
        raise ValueError('missing or surplus experimental cells')
    return found


def compare(a, b):
    left, right = load(a), load(b)
    if left != right:
        for k in sorted(left):
            if left[k] != right[k]:
                raise ValueError(f'first state/event mismatch at {k}')
        raise ValueError('unexpected mismatch')
    canonical = '\n'.join(json.dumps(left[k], sort_keys=True, separators=(',', ':')) for k in sorted(left))+'\n'
    return {
        'schema': 'oxce.synthetic.r14.transition-parity.v1',
        'status': 'PASS', 'cells': len(left), 'states': 96, 'actions': 2,
        'canonical_sha256': hashlib.sha256(canonical.encode()).hexdigest(),
        'native_oxce': False, 'scientific_result': False,
    }

if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit('usage: compare.py left.jsonl right.jsonl')
    try:
        print(json.dumps(compare(sys.argv[1], sys.argv[2]), sort_keys=True))
    except (OSError,ValueError) as ex:
        print('R14_FAIL_CLOSED', ex, file=sys.stderr)
        sys.exit(1)
