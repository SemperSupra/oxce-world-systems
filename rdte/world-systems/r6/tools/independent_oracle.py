#!/usr/bin/env python3
"""Independent, standard-library mathematical oracle for the original 3-site toy."""
import itertools
import json

def run():
    domain=range(3)
    for numbers in itertools.product(domain,repeat=6):
        stock=tuple(numbers[:3]);demand=tuple(numbers[3:]);
        for radius in range(3):
            for order in ('F','R'):
                live=list(stock);served=[0]*3;events=[]
                # Independently express reachable stock as a sorted candidate list.
                for dest in (range(3) if order=='F' else range(2,-1,-1)):
                    options=sorted((src for src in range(3) if abs(src-dest)<=radius),key=lambda src:(abs(src-dest),src))
                    for src in options:
                        quantity=min(demand[dest]-served[dest],live[src])
                        if quantity:
                            live[src]-=quantity
                            served[dest]+=quantity
                            events.append(f'{dest}<-{src}:{quantity}')
                yield dict(id=''.join(map(str,stock))+'/'+''.join(map(str,demand))+f'/r{radius}/{order}',
                    stock=list(stock),demand=list(demand),radius=radius,order=order,
                    served=served,remaining=live,events=events)
if __name__=='__main__':
 for row in run():print(json.dumps(row,separators=(',',':'),sort_keys=True))
