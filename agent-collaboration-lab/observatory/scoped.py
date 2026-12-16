"""OBSERVATORY DEV. Pure local planning with explicit, reviewed handoffs.
A plan never executes network calls, grants permissions or authenticates an actor.
"""
from dataclasses import dataclass, asdict
import hashlib, json, re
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


def check_fact(f):
    if type(f) is not Fact or any(type(x) is not str or not re.fullmatch(
            r'[A-Za-z0-9][A-Za-z0-9_.@/-]{0,95}', x) for x in vars(f).values()):
        raise ValueError('invalid case-sensitive identifier')


def grant(edge):
    """Fingerprint a locally reviewed contract. No automatic approvals."""
    validate([edge])
    raw=json.dumps(asdict(edge),sort_keys=True,separators=(',',':')).encode()
    return hashlib.sha256(b'observatory-edge/1\0'+raw).hexdigest()


def validate(edges):
    if len(edges)>256 or len({e.name for e in edges})!=len(edges):
        raise ValueError('bad catalog')
    for e in edges:
        if (type(e.name)!=str or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.@/-]{0,95}',e.name)
                or type(e.cost)!=int or e.cost<1 or type(e.needs)!=tuple):
            raise ValueError('invalid edge')
        for f in (*e.needs,e.gives):
            check_fact(f)
        if len(set(e.needs))!=len(e.needs):
            raise ValueError('duplicate prerequisite')
        if any(f.evidence!=e.gives.evidence for f in e.needs):
            raise ValueError('evidence change requires independent review')
        if not e.needs and e.gives.evidence not in ('fixture','claimed'):
            raise ValueError('observations must enter as supplied facts')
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
    inputs=tuple(inputs)
    for fact in (*inputs,goal):
        check_fact(fact)
    given=frozenset(inputs)
    allowed=frozenset(allowed)
    if any(type(k)!=str or not re.fullmatch('[0-9a-f]{64}',k) for k in allowed):
        raise ValueError('use pinned contract hashes')
    edges=cone([e for e in edges if grant(e) in allowed],given,goal)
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
                if len(queue)>=4096:
                    return 'UNKNOWN',None,()
                heappush(queue,(pair[0]+lower(edges,nxt,goal),*pair,nxt))
    return 'NO_ROUTE_WITHIN_LIMIT',None,()


def compare(before,after,jobs):
    # Recompute against complete snapshots. One timeout never erases other jobs.
    before,after=((tuple(c),frozenset(a)) for c,a in (before,after))
    for job,(inputs,goal) in jobs.items():
        inputs=tuple(inputs)
        old,new=(plan(c,inputs,goal,a) for c,a in (before,after))
        if old!=new or new[0]=='UNKNOWN':
            yield job,old,new


def opportunities(catalog, allowed, jobs, offers):
    """Rank reviewed hypothetical additions by exact replanning, never grant them."""
    catalog=tuple(catalog)
    allowed=frozenset(allowed)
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
            c,d,_=plan(catalog+(offer,),inputs,goal,set(allowed)|{grant(offer)})
            if 'UNKNOWN' in (a,c):
                row['unknown'].append(job)
            elif c=='FOUND':
                if a!='FOUND':
                    row['opened'].append(job)
                else:
                    row['savings']+=b-d
        rows.append(row)
    return sorted(rows,key=lambda r:(-len(r['opened']),-r['savings'],r['offer']))
