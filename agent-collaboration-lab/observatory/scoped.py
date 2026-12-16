"""OBSERVATORY DEV. Pure local planning with explicit, reviewed handoffs.
A plan never executes network calls, grants permissions or authenticates an actor.
"""
from dataclasses import dataclass
from heapq import heappush, heappop
from math import inf


@dataclass(frozen=True)
class Fact:
    kind: str
    surface: str
    scope: str
    evidence: str


@dataclass(frozen=True)
class Edge:
    name: str
    needs: tuple[Fact,...]
    gives: Fact
    cost: int
    effect: str = 'pure'


def validate(edges):
    if len(edges)>256 or len({e.name for e in edges})!=len(edges):
        raise ValueError('bad catalog')
    for e in edges:
        if not e.name or type(e.cost)!=int or e.cost<1:
            raise ValueError('invalid cost or identity')
        for f in (*e.needs,e.gives):
            if not isinstance(f,Fact) or not all(type(x)==str and x.strip() for x in vars(f).values()):
                raise ValueError('incomplete fact')
        if e.effect=='transfer':
            if len(e.needs)!=1:
                raise ValueError('transfer needs one input')
            a,b=e.needs[0],e.gives
            if (a.kind,a.scope,a.evidence)!=(b.kind,b.scope,b.evidence) or a.surface==b.surface:
                raise ValueError('invalid transfer')
        elif e.effect!='pure' or any(f.surface!=e.gives.surface or f.scope!=e.gives.scope for f in e.needs):
            raise ValueError('unsupported effect or implicit hop')


def cone(edges, given, goal):
    reachable=set(given)
    while True:
        before=len(reachable)
        for e in edges:
            if reachable.issuperset(e.needs):
                reachable.add(e.gives)
        if before==len(reachable):
            break
    possible=[e for e in edges if e.gives not in given and reachable.issuperset(e.needs)]
    wanted={goal}
    while True:
        before=len(wanted)
        for e in possible:
            if e.gives in wanted:
                wanted.update(e.needs)
        if before==len(wanted):
            return [e for e in possible if e.gives in wanted]


def lower(edges, given, goal):
    # A shared prerequisite can be reused. Charge only the most expensive
    # prerequisite as a lower bound, then add the cost of its consumer.
    costs=dict.fromkeys(given,0)
    while True:
        improved=False
        for e in edges:
            c=e.cost+max((costs.get(f,inf) for f in e.needs),default=0)
            if c<costs.get(e.gives,inf):
                costs[e.gives]=c
                improved=True
        if not improved:
            return costs.get(goal,inf)


def plan(catalog, inputs, goal, allowed, limit=8, budget=1024):
    edges=tuple(catalog)
    validate(edges)
    given=frozenset(inputs)
    edges=cone([e for e in edges if e.name in allowed],given,goal)
    queue=[(lower(edges,given,goal),0,(),given)]
    best={given:(0,())}
    expanded=0
    while queue:
        bound,cost,path,state=heappop(queue)
        if bound==inf or best[state]!=(cost,path):
            continue
        if goal in state:
            return 'FOUND',cost,path
        if expanded>=budget:
            return 'UNKNOWN',None,()
        expanded+=1
        if len(path)>=limit:
            continue
        for e in edges:
            if e.gives in state or not state.issuperset(e.needs):
                continue
            nxt=state|{e.gives}
            pair=(cost+e.cost,path+(e.name,))
            if pair<best.get(nxt,(inf,())):
                best[nxt]=pair
                heappush(queue,(pair[0]+lower(edges,nxt,goal),*pair,nxt))
    return 'NO_ROUTE_WITHIN_LIMIT',None,()


def compare(before,after,jobs):
    # Recompute against complete snapshots. One timeout never erases other jobs.
    for job,(inputs,goal) in jobs.items():
        old,new=(plan(c,inputs,goal,a) for c,a in (before,after))
        if old!=new or new[0]=='UNKNOWN':
            yield job,old,new


def opportunities(catalog, allowed, jobs, offers):
    """Rank reviewed hypothetical additions by exact replanning, never grant them."""
    catalog=tuple(catalog)
    offers=tuple(offers)
    if len(offers)>32 or len(jobs)>64:
        raise ValueError('outside small planning bounds')
    validate(catalog+offers)
    jobs={job:(tuple(inputs),goal) for job,(inputs,goal) in jobs.items()}
    before={job:plan(catalog,inputs,goal,allowed) for job,(inputs,goal) in jobs.items()}
    rows=[]
    for offer in offers:
        row=dict(offer=offer.name,opened=[],savings=0,unknown=[])
        for job,(inputs,goal) in jobs.items():
            a,b,_=before[job]
            c,d,_=plan(catalog+(offer,),inputs,goal,set(allowed)|{offer.name})
            if 'UNKNOWN' in (a,c):
                row['unknown'].append(job)
            elif c=='FOUND':
                if a!='FOUND':
                    row['opened'].append(job)
                else:
                    row['savings']+=b-d
        rows.append(row)
    return sorted(rows,key=lambda r:(-len(r['opened']),-r['savings'],r['offer']))
