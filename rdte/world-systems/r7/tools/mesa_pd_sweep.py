"""Executes the actual maintained Mesa 3.5.4 PD Grid example, no copied upstream source.

Each policy-regime and payoff treatment uses the identical seeded initial board.
This measures technical behavior, NOT game enjoyment, game balance, or player utility.
"""
from __future__ import annotations
import hashlib,json,sys
from collections import defaultdict
import mesa
from mesa.examples.advanced.pd_grid.model import PdGrid

VERSION='3.5.4'
BONUSES=(120,160,200)
REGIMES=('Sequential','Random','Simultaneous')
SEEDS=tuple(range(12))
WIDTH=6
HEIGHT=6
STEPS=12

def fingerprint(m):
    # Agent IDs are assigned deterministically at construction; sorted to avoid AgentSet ordering.
    return ''.join(a.move for a in sorted(m.agents,key=lambda x:x.unique_id))

def trial(seed, bonus, regime):
    payoffs={('C','C'):1,('C','D'):0,('D','C'):bonus/100,('D','D'):0}
    m=PdGrid(width=WIDTH,height=HEIGHT,activation_order=regime,payoffs=payoffs,rng=seed)
    initial=fingerprint(m)
    counts=[initial.count('C')]
    flips=[]
    totals=[]
    for _ in range(STEPS):
        before=fingerprint(m)
        m.step()
        after=fingerprint(m)
        if len(after)!=WIDTH*HEIGHT or any(k not in 'CD' for k in after): raise AssertionError('agent population invalid')
        counts.append(after.count('C'))
        flips.append(sum(a!=b for a,b in zip(before,after)))
        totals.append(round(sum(a.score for a in m.agents)*100))
    return {'seed':seed,'bonus_100':bonus,'regime':regime,'initial':initial,'cooperation_counts':counts,
            'flips':flips,'score_total_100':totals[-1],'final_cooperators':counts[-1]}

def run():
    if mesa.__version__ != VERSION: raise RuntimeError(f'expected Mesa {VERSION}, got {mesa.__version__}')
    rows=[trial(seed,b,r) for seed in SEEDS for b in BONUSES for r in REGIMES]
    assert len(rows)==len(SEEDS)*len(BONUSES)*len(REGIMES)==108
    assert len({(r['seed'],r['bonus_100'],r['regime']) for r in rows})==len(rows)
    # Same seed must produce identical initial agent board in ALL experimental treatments.
    for seed in SEEDS:
        boards={r['initial'] for r in rows if r['seed']==seed}
        if len(boards)!=1: raise AssertionError(f'baseline initial board drift at seed {seed}')
    # Each seed/bonus has three treatments; count differences, not statistical significance.
    pairs=defaultdict(dict)
    for r in rows:pairs[(r['seed'],r['bonus_100'])][r['regime']]=r
    final_diff=0;trace_diff=0;random_diff=0
    for p in pairs.values():
        a,b,c=(p[x] for x in REGIMES)
        final_diff+=int(a['final_cooperators']!=c['final_cooperators'])
        trace_diff+=int(a['cooperation_counts']!=c['cooperation_counts'])
        random_diff+=int(a['cooperation_counts']!=b['cooperation_counts'])
    # The independent replay check also verifies order, deterministic initialization,
    # rewards and complete per-tick counts, not merely a passing exit code.
    second=[trial(0,160,r) for r in REGIMES]
    if second != [r for r in rows if r['seed']==0 and r['bonus_100']==160]:
        raise AssertionError('seed-locked replay not deterministic')
    h=hashlib.sha256(json.dumps(rows,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    summary={'schema':'oxce.synthetic.official-mesa-pd.r7.v1','status':'PASS','mesa_version':mesa.__version__,
             'official_upstream_model':True,'native_oxce':False,'scientific_result':False,
             'width':WIDTH,'height':HEIGHT,'steps':STEPS,'seeds':list(SEEDS),'bonuses_100':list(BONUSES),
             'regimes':list(REGIMES),'episodes':len(rows),'paired_treatment_sets':len(pairs),
             'final_seq_vs_sim_differences':final_diff,'trace_seq_vs_sim_differences':trace_diff,
             'trace_seq_vs_random_differences':random_diff,'canonical_episode_sha256':h,
             'initial_state_consistency':'PASS','exact_replay':'PASS',
             'limitations':'synthetic third-party example; no OXCE native action, gameplay or human fun inference'}
    return summary,rows

if __name__=='__main__':
    receipt,_=run()
    print(json.dumps(receipt,sort_keys=True,separators=(',',':')))
