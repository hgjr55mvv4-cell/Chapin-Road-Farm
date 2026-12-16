"""Observatory research 0.1 • next-question planner for finite, deterministic cases.
No network, credentials, autonomous actions or grants. Inputs must be reviewed.
python3 dispatch.py case.json observations.json
"""
import json,sys,hashlib
from functools import lru_cache
from fractions import Fraction
from itertools import combinations

def key(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def plan(case,observed,policy='adaptive'):
    q=case['questions'];worlds=case['worlds']
    if not (1<=len(worlds)<=64 and 1<=len(q)<=8):raise ValueError('outside small-case bounds')
    if any(type(a['cost'])!=int or a['cost']<1 or type(a['ready'])!=bool for a in q.values()):raise ValueError('bad costs or reachability')
    if any(set(w['facts'])!=set(q) for w in worlds):raise ValueError('partial world')
    if len(set(w['id'] for w in worlds))!=len(worlds):raise ValueError('duplicate world id')
    if not set(observed)<=set(q):raise ValueError('unknown question')
    available=tuple(k for k in sorted(q) if q[k]['ready'] and k not in observed)
    ids=tuple(i for i,w in enumerate(worlds) if all(w['facts'][k]==v for k,v in observed.items()))
    def value(i):return worlds[i]['decision']
    def partition(group,k):
        parts={}
        for i in group:parts.setdefault(worlds[i]['facts'][k],[]).append(i)
        return {a:tuple(xs) for a,xs in parts.items()}
    def distinguishable(group,remaining):
        return any(value(i)!=value(j) and any(worlds[i]['facts'][k]!=worlds[j]['facts'][k] for k in remaining) for i,j in combinations(group,2))
    @lru_cache(None)
    def solve(group,remaining):
        # Stop once the finest reachable answer is known. A terminal group can remain ambiguous.
        if not distinguishable(group,remaining):return Fraction(0),None
        options=[]
        for k in remaining:
            parts=partition(group,k)
            if len(parts)<2:continue
            rest=tuple(v for v in remaining if v!=k)
            if policy=='adaptive':
                cost=q[k]['cost']+sum(Fraction(len(g),len(group))*solve(g,rest)[0] for g in parts.values())
            elif policy=='cheapest':cost=q[k]['cost']
            elif policy=='greedy':
                pairs=sum(value(i)!=value(j) and worlds[i]['facts'][k]!=worlds[j]['facts'][k] for i,j in combinations(group,2))
                cost=-Fraction(pairs,q[k]['cost'])
            else:raise ValueError('unknown baseline')
            options.append((cost,k))
        return min(options)
    receipt={'case':key(case),'observations':key(observed),'remaining':len(ids)}
    if not ids:return dict(receipt,state='CONFLICT')
    if len({value(i) for i in ids})==1:return dict(receipt,state='DECIDED',decision=value(ids[0]))
    cost,k=solve(ids,available)
    pairs=[(i,j) for i,j in combinations(ids,2) if value(i)!=value(j)]
    if k is None:
        i,j=pairs[0]
        return dict(receipt,state='UNKNOWN',same_observations=[worlds[t]['id'] for t in (i,j)],
                    missing=[a for a in sorted(q) if worlds[i]['facts'][a]!=worlds[j]['facts'][a]])
    i,j=next((i,j) for i,j in pairs if worlds[i]['facts'][k]!=worlds[j]['facts'][k])
    return dict(receipt,state='ASK',question=k,recipient=q[k]['actor'],prompt=q[k]['prompt'],
                alternatives=[worlds[t]['id'] for t in (i,j)],possible_answers=sorted(partition(ids,k)),
                expected_remaining_cost=str(cost) if policy=='adaptive' else None)

if __name__=='__main__':
    from pathlib import Path
    print(json.dumps(plan(*(json.loads(Path(p).read_text()) for p in sys.argv[1:3])),indent=2))
