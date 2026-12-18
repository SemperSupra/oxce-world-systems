"""Fail-closed R15 negative/positive control tests; stdlib only."""
from __future__ import annotations
import copy
import json
from pathlib import Path
import unittest
from tools.compare import strict_json, check_allocation,check_information, metrics_allocation, metrics_information

ROOT=Path(__file__).resolve().parents[1]

def sample(mode):
    if mode=='allocation':
        p={'served':[0,0,0],'remaining_stock':0,'total':0,'min_satisfaction_12':0,'events':[]}
        return {'id':'d111/a000','input':{'demand':[1,1,1],'arrival':[0,0,0]},
                'policies':{name:copy.deepcopy(p) for name in ('fixed','rotate','ratio','slack')},
                'offline_future_oracle':{'served':[0,0,0],'remaining_stock':0,'total':0,
                                         'min_satisfaction_12':0,'reachable_final_vectors':1}}
    if mode=='information':
        return {'id':'d111/s000/t0/k0',
                'input':{'demand':[1,1,1],'served':[0,0,0],'time':0,'stock':0},
                'public_observation':{'served':[0,0,0],'active':[True,True,True],'time':0,'stock':0},
                'orders':{name:[0,1,2] for name in ('fixed','rotate','absolute','ratio','slack')}}
    raise ValueError(mode)

def reject(fn,arg):
    try:fn(arg)
    except ValueError:return
    raise AssertionError('mutant accepted')

class FailClosedControls(unittest.TestCase):
    def test_baseline_allocation(self):check_allocation(sample('allocation'))
    def test_baseline_information(self):check_information(sample('information'))
    def test_duplicate_json_key(self):
        with self.assertRaises(ValueError):strict_json('{"a":1,"a":2}')
    def test_nonfinite_json(self):
        with self.assertRaises(ValueError):strict_json('{"a":NaN}')
    def test_allocation_forged_identity(self):
        x=sample('allocation');x['id']='d999/a999';reject(check_allocation,x)
    def test_allocation_conservation(self):
        x=sample('allocation');x['policies']['fixed']['remaining_stock']+=1;reject(check_allocation,x)
    def test_allocation_illegal_event(self):
        x=sample('allocation');x['policies']['fixed']['events']=['t0:a5'];reject(check_allocation,x)
    def test_allocation_oracle_false_optimality(self):
        x=sample('allocation');x['offline_future_oracle']['total']+=1;reject(check_allocation,x)
    def test_allocation_missing_expected_policy(self):
        x=sample('allocation');del x['policies']['slack'];reject(check_allocation,x)
    def test_information_forged_observation(self):
        x=sample('information');x['public_observation']['active']=[False]*3;reject(check_information,x)
    def test_information_illegal_permutation(self):
        x=sample('information');x['orders']['fixed']=[0,0,1];reject(check_information,x)
    def test_information_leaked_priority(self):
        x=sample('information');x['orders']['ratio']=[3,0,1];reject(check_information,x)
    def test_information_forged_id(self):
        x=sample('information');x['id']='d111/s999/t1/k1';reject(check_information,x)

if __name__=='__main__':unittest.main()
