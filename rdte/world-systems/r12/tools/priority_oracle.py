#!/usr/bin/env python3
"""Independent, standard-library mathematical oracle for one source-informed refuel step.

This is original synthetic code, not copied/executed OXCE engine source.
"""
from itertools import product
import json


def records():
    for mx in range(1, 5):
        for rate in range(1, 5):
            for initial_fuel, initial_stock, carry, low, rearm in product(
                    range(mx + 1), range(4), range(rate), (False, True), (False, True)):
                fuel, stock, excess = initial_fuel, initial_stock, carry
                low_now = low
                status = 'REFUELLING'
                warning = False
                events = []
                if fuel == mx:
                    status = 'REARMING' if rearm else 'READY'
                elif stock == 0:
                    if not low_now:
                        warning = True
                        events.append('shortage')
                        if fuel:
                            status = 'READY'
                        else:
                            low_now = True
                else:
                    stock -= 1
                    events.append('consume:1')
                    fuel += rate
                    if fuel > mx:
                        recovered, excess = divmod(fuel - mx + excess, rate)
                        stock += recovered
                        if recovered:
                            events.append(f'refund:{recovered}')
                        fuel = mx
                    low_now = False
                    if fuel == mx:
                        status = 'REARMING' if rearm else 'READY'
                if fuel + rate*stock + excess != initial_fuel + rate*initial_stock + carry:
                    raise AssertionError('equivalent fuel conservation')
                input_case = dict(max=mx, rate=rate, fuel=initial_fuel,
                                  stock=initial_stock, excess=carry, low=low, rearming=rearm)
                yield dict(id=f'm{mx}/r{rate}/f{initial_fuel}/s{initial_stock}/e{carry}/l{str(low).lower()}/w{str(rearm).lower()}',
                           input=input_case, fuel=fuel, stock=stock, excess=excess,
                           low=low_now, status=status, warning=warning, events=events)


if __name__ == '__main__':
    for row in records():
        print(json.dumps(row, sort_keys=True, separators=(',', ':')))
