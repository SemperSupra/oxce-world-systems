#!/usr/bin/env python3
"""Original finite-agent model exercised through Mesa 3.5.4 runtime components.

An actual external framework-backed execution, but NOT an upstream Mesa
reference model or an OXCE engine/native gameplay qualification.
"""
from __future__ import annotations
import json
import sys
import mesa

EXPECTED_VERSION = '3.5.4'

class Client(mesa.Agent):
    def __init__(self, model: 'ServiceWorld', actor_id: int, demand: int):
        super().__init__(model)
        self.actor_id = actor_id
        self.demand = demand
        self.served = 0
        self.proposal = None

    def step(self):
        self.served = self.model.allocate(self.actor_id, self.demand)
        self.model.trace.append(f'{chr(65+self.actor_id)}:{self.served}')

    def propose(self):
        self.proposal = self.demand

    def accept(self):
        self.served = self.model.allocation[self.actor_id]

class ServiceWorld(mesa.Model):
    def __init__(self, stocks, demands, shared, schedule, order):
        super().__init__(rng=0)  # fixed but unused by this deterministic fixture
        self.stocks = list(stocks)
        self.pool = sum(stocks)
        self.shared = shared
        self.schedule = schedule
        self.order = order
        self.trace = []
        self.allocation = [0, 0]
        # Reverse creation order deliberately to detect accidental reliance on
        # implicit registry/insertion order instead of explicit activation order.
        for idx in (1, 0):
            Client(self, idx, demands[idx])

    def allocate(self, agent_id, amount):
        available = self.pool if self.shared else self.stocks[agent_id]
        taken = min(available, amount)
        if self.shared:
            self.pool -= taken
        else:
            self.stocks[agent_id] -= taken
        return taken

    def run_one_step(self):
        if self.schedule == 'sequential':
            # This exercises Mesa AgentSet.sort and AgentSet.do, rather than
            # calling a hand-rolled loop over actors.
            self.agents.sort(key=lambda a: a.actor_id, ascending=self.order == 'AB').do('step')
            self.trace = self.trace  # order is preserved for causal replay
        elif self.schedule == 'staged':
            # Use two distinct Mesa activation stages and explicit fixed ID
            # tie-break to make activation order irrelevant by design.
            self.agents.do('propose')
            by_id = sorted(self.agents, key=lambda a: a.actor_id)
            assert all(a.proposal == a.demand for a in by_id)
            if self.shared:
                remaining = self.pool
                while remaining and any(self.allocation[a.actor_id] < a.proposal for a in by_id):
                    for a in by_id:
                        if remaining and self.allocation[a.actor_id] < a.proposal:
                            self.allocation[a.actor_id] += 1
                            remaining -= 1
                self.pool = remaining
            else:
                for a in by_id:
                    self.allocation[a.actor_id] = self.allocate(a.actor_id, a.proposal)
            self.agents.do('accept')
            self.trace = ['propose:A', 'propose:B']
            self.trace.extend(f'grant:{chr(65+a.actor_id)}:{a.served}' for a in by_id)
        else:
            raise ValueError(f'unknown schedule: {self.schedule}')


def generate():
    version = getattr(mesa, '__version__', 'unknown')
    if version != EXPECTED_VERSION:
        raise RuntimeError(f'Mesa runtime drift: expected {EXPECTED_VERSION}, got {version}')
    for phase, limit in (('explore', 3), ('stress', 4)):
        for a in range(limit+1):
            for b in range(limit+1):
                for x in range(limit+1):
                    for y in range(limit+1):
                        for shared in (False, True):
                            for mode in ('sequential', 'staged'):
                                for order in ('AB', 'BA'):
                                    m = ServiceWorld((a, b), (x, y), shared, mode, order)
                                    m.run_one_step()
                                    clients = sorted(m.agents, key=lambda p: p.actor_id)
                                    served = [p.served for p in clients]
                                    remaining = m.pool if shared else sum(m.stocks)
                                    if remaining + sum(served) != a+b:
                                        raise AssertionError('stock conservation violation')
                                    yield {
                                        'id': f'{phase}/{a}{b}{x}{y}/{str(shared).lower()}/{mode}/{order}',
                                        'phase': phase,
                                        'stock_a': a, 'stock_b': b,
                                        'demand_a': x, 'demand_b': y,
                                        'shared': shared, 'schedule': mode, 'order': order,
                                        'served_a': served[0], 'served_b': served[1],
                                        'remaining_total': remaining,
                                        'unmet_total': x+y-sum(served),
                                        'trace': m.trace,
                                    }

if __name__ == '__main__':
    for case in generate():
        print(json.dumps(case, sort_keys=True, separators=(',', ':')))
