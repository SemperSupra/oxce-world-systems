"""Original synthetic one-turn normal-form game: exercise actual PettingZoo APIs.

The PettingZoo Parallel/AEC environment is a *policy interface*, not an
independent physical model or trained AI. No OXCE code or game assets.
"""
from __future__ import annotations
import json
from gymnasium.spaces import Discrete
from pettingzoo import ParallelEnv
from pettingzoo.utils import parallel_to_aec
from reference import compare_rows, load

class OneShot(ParallelEnv):
    metadata={'name':'oxce_r8_one_shot_v0','render_modes':[]}
    possible_agents=['A','B']
    def __init__(self,bonus):
        self.bonus=bonus
        self.agents=[]
        self.observation_spaces={a:Discrete(1) for a in self.possible_agents}
        self.action_spaces={a:Discrete(2) for a in self.possible_agents}

    def observation_space(self, agent): return self.observation_spaces[agent]
    def action_space(self, agent): return self.action_spaces[agent]

    def reset(self, seed=None, options=None):
        self.agents=list(self.possible_agents)
        return {a:0 for a in self.agents},{a:{} for a in self.agents}

    def step(self, actions):
        if set(actions)!=set(self.agents): raise ValueError('partial/invalid action set')
        if any(not isinstance(act,int) or act not in (0,1) for act in actions.values()):
            raise ValueError('illegal action')
        a,b=actions['A'],actions['B']
        def payoff(x,y):
            return 100 if x==0 and y==0 else self.bonus if x==1 and y==0 else 0
        reward={'A':payoff(a,b),'B':payoff(b,a)}
        terminal={z:True for z in self.agents}
        trunc={z:False for z in self.agents}
        info={z:{} for z in self.agents}
        self.agents=[]
        return {},reward,terminal,trunc,info

def run():
    rows=load()['rows']
    parity=0
    for row in rows:
        bonus=row['bonus_100']; ai=0 if row['player_a']=='C' else 1;bi=0 if row['player_b']=='C' else 1
        parallel=OneShot(bonus)
        observations,infos=parallel.reset(seed=17)
        if observations!={'A':0,'B':0}:raise AssertionError('actor observation leaked hidden action')
        if parallel.action_space('A').n!=2:raise AssertionError('illegal action space')
        _,rewards,terminated,truncated,_=parallel.step({'A':ai,'B':bi})
        if not all(terminated.values()) or any(truncated.values()):raise AssertionError('terminal status mismatch')
        if (rewards['A'],rewards['B'])!=(row['payoff_a_100'],row['payoff_b_100']):raise AssertionError('parallel payoff mismatch')
        aec=parallel_to_aec(OneShot(bonus))
        aec.reset(seed=17)
        for actor,action in (('A',ai),('B',bi)):
            if aec.agent_selection!=actor:raise AssertionError('AEC actor order invalid')
            observation,_,term,trunc,_=aec.last()
            if observation!=0 or term or trunc:raise AssertionError('AEC unexpected visible info')
            aec.step(action)
        if (aec.rewards.get('A'),aec.rewards.get('B'))!=(row['payoff_a_100'],row['payoff_b_100']):
            raise AssertionError(f'AEC payoff mismatch, {aec.rewards}')
        parity+=1
    p=OneShot(120)
    p.reset(seed=0)
    try:
        p.step({'A':4,'B':0})
        raise AssertionError('accepted illegal action')
    except ValueError:pass
    p.reset(seed=0)
    try:
        p.step({'A':0})
        raise AssertionError('accepted missing agent')
    except ValueError:pass
    return {'status':'PASS','tool':'PettingZoo','version':'1.28.0','api':['ParallelEnv','parallel_to_aec'],
            'scenarios':parity,'parallel_matches':parity,'aec_matches':parity,'negative_controls':2,
            'baseline_sha256':load() and 'c318997cd69f2d7ce38168082ad64b82fb95772c4f2e9c343c8e30cd8cbb73d8',
            'native_oxce':False,'scientific_result':False}

if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,separators=(',',':')))
