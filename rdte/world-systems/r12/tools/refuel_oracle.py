#!/usr/bin/env python3
"""Independent event-sequence oracle for a synthetic two-craft shared-storage refuel world."""
from itertools import product
import json


def apply(mx, rate, stock, cargo, fuel, low, phase, order):
    remaining = stock
    energies = list(fuel)
    excess = [0, 0]
    low_now = list(low)
    status = ['READY' if v == mx else 'REFUELLING' for v in energies]
    warning_count = 0
    history = []
    # Event stream is constructed ahead of time; unlike the Go loop/closures.
    for t in (0, 1, 2):
        maintenance = [0, 1] if order == 'F' else [1, 0]
        steps = (['arrive'] + maintenance) if phase == 'before' else (maintenance + ['arrive'])
        for action in steps:
            if action == 'arrive':
                if t == 1 and cargo:
                    remaining += cargo
                    history.append(f't{t}:arrive:{cargo}')
                continue
            if status[action] != 'REFUELLING':
                continue
            if remaining == 0:
                if not low_now[action]:
                    warning_count += 1
                    history.append(f't{t}:c{action}:shortage')
                    if energies[action] > 0:
                        status[action] = 'READY'
                    else:
                        low_now[action] = True
                continue
            if energies[action] < mx:
                remaining -= 1
                history.append(f't{t}:c{action}:consume')
                energies[action] += rate
                if energies[action] > mx:
                    refunded, excess[action] = divmod(energies[action] - mx + excess[action], rate)
                    remaining += refunded
                    if refunded:
                        history.append(f't{t}:c{action}:refund:{refunded}')
                    energies[action] = mx
                low_now[action] = False
                if energies[action] >= mx:
                    status[action] = 'READY'
    assert (energies[0]+energies[1]+sum(excess)+remaining*rate ==
            fuel[0]+fuel[1]+(stock+cargo)*rate)
    return remaining, energies, excess, low_now, status, warning_count, history


def records():
    for mx in (2, 3):
        for rate, stock, cargo in product((1, 2), range(3), range(3)):
            for f0, f1 in product(range(mx + 1), repeat=2):
                for low0, low1, phase, order in product((False, True), (False, True), ('before', 'after'), ('F', 'R')):
                    fuel, low = [f0, f1], [low0, low1]
                    result = apply(mx, rate, stock, cargo, fuel, low, phase, order)
                    config = dict(max=mx, rate=rate, stock=stock, cargo=cargo,
                                  fuel=fuel, low=low, phase=phase, order=order)
                    yield dict(id=f'm{mx}/r{rate}/s{stock}/c{cargo}/f{f0}{f1}/l{str(low0).lower()}{str(low1).lower()}/{phase}/{order}',
                               input=config, stock=result[0], fuel=result[1], excess=result[2],
                               low=result[3], status=result[4], warnings=result[5],
                               partial_ready=sum(s=='READY' and f<mx for s, f in zip(result[4], result[1])),
                               full=sum(f==mx for f in result[1]), events=result[6])


if __name__ == '__main__':
    for row in records():
        print(json.dumps(row, sort_keys=True, separators=(',', ':')))
