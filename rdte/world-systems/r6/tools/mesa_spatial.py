#!/usr/bin/env python3
"""Original spatial microfixture, executed using Mesa 3.5.4 actual CellAgent + discrete grid + AgentSet.

Does not claim an upstream Mesa reference model or OXCE parity.
"""
import itertools
import json
import mesa
from mesa.discrete_space import CellAgent, OrthogonalVonNeumannGrid

class Site(CellAgent):
    def __init__(self,model,index,cell,stock,demand):
        super().__init__(model)
        self.index=index
        self.cell=cell
        self.stock=stock
        self.demand=demand
        self.served=0
    def step(self):
        if self.model.radius==0:
            neighborhood=[self.cell]
        else:
            neighborhood=self.cell.get_neighborhood(radius=self.model.radius,include_center=True)
        sources=sorted((agent for cell in neighborhood for agent in cell.agents if isinstance(agent,Site)),
            key=lambda src:(abs(src.index-self.index),src.index))
        for source in sources:
            quantity=min(self.demand-self.served,source.stock)
            if quantity>0:
                source.stock-=quantity
                self.served+=quantity
                self.model.events.append(f'{self.index}<-{source.index}:{quantity}')

class World(mesa.Model):
    def __init__(self,stocks,demands,radius,order):
        super().__init__(rng=0)
        self.radius=radius;self.order=order;self.events=[]
        self.grid=OrthogonalVonNeumannGrid((3,1),torus=False,random=self.random)
        cells={cell.coordinate[0]:cell for cell in self.grid.all_cells}
        # Deliberately non-geographic insertion order to test stable actor sort.
        for index in (2,0,1):Site(self,index,cells[index],stocks[index],demands[index])
    def execute(self):
        self.agents.sort(key=lambda agent:agent.index,ascending=self.order=='F').do('step')
        agents=sorted(self.agents,key=lambda agent:agent.index)
        return [a.served for a in agents],[a.stock for a in agents]

def run():
    if mesa.__version__!='3.5.4':raise RuntimeError('Mesa version mismatch')
    for numbers in itertools.product(range(3),repeat=6):
        stock=list(numbers[:3]);demand=list(numbers[3:]);
        for radius in range(3):
            for order in ('F','R'):
                m=World(stock,demand,radius,order)
                served,remaining=m.execute()
                if sum(served)+sum(remaining)!=sum(stock):raise RuntimeError('conservation')
                yield dict(id=''.join(map(str,stock))+'/'+''.join(map(str,demand))+f'/r{radius}/{order}',
                    stock=stock,demand=demand,radius=radius,order=order,
                    served=served,remaining=remaining,events=m.events)
if __name__=='__main__':
 for row in run(): print(json.dumps(row,sort_keys=True,separators=(',',':')))
