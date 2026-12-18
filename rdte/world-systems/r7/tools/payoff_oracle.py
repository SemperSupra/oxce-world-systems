"""Independent mathematical payoff oracle. Standard library only, no Mesa import."""
import json
from itertools import product

def compute():
    out=[]
    for bonus in (120,160,200):
        def pay(pair):
            a,b=pair
            return (100 if a=='C' and b=='C' else bonus if a=='D' and b=='C' else 0,
                    100 if b=='C' and a=='C' else bonus if b=='D' and a=='C' else 0)
        table={x:pay(x) for x in product('CD',repeat=2)}
        for (a,b), (x,y) in table.items():
            nash=all(x>=table[(other,b)][0] for other in 'CD') and all(y>=table[(a,other)][1] for other in 'CD')
            dominated=any(u>=x and v>=y and (u>x or v>y) for u,v in table.values())
            out.append(dict(bonus_100=bonus,player_a=a,player_b=b,payoff_a_100=x,payoff_b_100=y,pure_nash=nash,pareto_dominated=dominated))
    return dict(schema='oxce.synthetic.game-payoff.r7.v1',status='PASS',rows=out,total=len(out),nash_rows=sum(r['pure_nash'] for r in out),pareto_dominated_rows=sum(r['pareto_dominated'] for r in out))
if __name__=='__main__':
    print(json.dumps(compute(),sort_keys=True,separators=(',',':')))
