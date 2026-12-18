"""Actual pyspiel MatrixGame runtime vs exact independent R7 public Go payoff rows.

This evaluates OpenSpiel's payoff representation and a separately computed
best-response/Pareto oracle; it does not train a player or claim OXCE parity.
"""
from __future__ import annotations
import json
import pyspiel
from reference import compare_rows

ACTIONS=('C','D')
BONUSES=(120,160,200)

def matrix_rows():
    records=[]
    for bonus in BONUSES:
        # Player matrices use rows A:C/D, columns B:C/D.
        game=pyspiel.create_matrix_game(
            f'oxce-r8-{bonus}', 'Original two-choice synthetic game',
            list(ACTIONS),list(ACTIONS),
            [[1.0,0.0],[bonus/100.0,0.0]],
            [[1.0,bonus/100.0],[0.0,0.0]],
        )
        ua=game.player_utilities(0)
        ub=game.player_utilities(1)
        assert len(ua)==2 and len(ub)==2 and all(len(r)==2 for r in ua)
        pay=lambda m,i,j:round(float(m[i][j])*100)
        for i,a in enumerate(ACTIONS):
            for j,b in enumerate(ACTIONS):
                x,y=pay(ua,i,j),pay(ub,i,j)
                nash=(x>=max(pay(ua,z,j) for z in range(2)) and
                      y>=max(pay(ub,i,z) for z in range(2)))
                dominated=any(
                    pay(ua,k,l)>=x and pay(ub,k,l)>=y and
                    (pay(ua,k,l)>x or pay(ub,k,l)>y)
                    for k in range(2) for l in range(2)
                )
                records.append(dict(bonus_100=bonus,player_a=a,player_b=b,
                                    payoff_a_100=x,payoff_b_100=y,
                                    pure_nash=nash,pareto_dominated=dominated))
    return records

if __name__=='__main__':
    result=compare_rows(matrix_rows())
    result.update(tool='OpenSpiel',version='2.0.2',engine='actual_pyspiel_MatrixGame',
                  evidence='verified-runtime-on-artificial-matrix-only',native_oxce=False)
    print(json.dumps(result,sort_keys=True,separators=(',',':')))
