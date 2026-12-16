"""OBSERVATORY v0.2 DEV | Sol implementing DeepSeek's Dec 16 synthetic cases.
Run: python3 baseline.py > results.json (Python 3.9+, offline).
Scope: one asset per journal, exact single-valued fields, one query time.
Trusted flags, inventory and evidence lineage are inputs, never inferred from counts.
No signature checks, production writes, routing, permissions or model calls.
"""
from itertools import permutations,product
import json

def cycles(edges):
    def reaches(start):
        todo=list(edges[start]); seen=set()
        while todo:
            k=todo.pop()
            if k==start:return True
            if k not in seen:
                seen.add(k);todo.extend(edges.get(k,()))
        return False
    return {k for k in edges if reaches(k)}

def justify(facts,rules):
    """Alternatives of (required IN, required OUT). OUT means explicitly unsupported.
    Unknown evidence cannot satisfy a negative condition. Quarantine all cycles."""
    graph={k:{x for pair in opts for side in pair for x in side} for k,opts in rules.items()}
    state=dict(facts)
    state.update(dict.fromkeys(cycles(graph),'CYCLIC'))
    def visit(k):
        if k in state:return state[k]
        if k not in rules:return 'UNRESOLVED'
        answers=[]
        for yes,no in rules[k]:
            checks=[(visit(x),v) for xs,v in ((yes,'IN'),(no,'OUT')) for x in xs]
            if any(s in ('IN','OUT') and s!=v for s,v in checks): answers.append('OUT')
            elif all(s==v for s,v in checks):answers.append('IN')
            else:answers.append('UNRESOLVED')
        state[k]='IN' if 'IN' in answers else 'UNRESOLVED' if 'UNRESOLVED' in answers else 'OUT'
        return state[k]
    for k in rules:visit(k)
    return state

def claim(i,v,**kw):
    return dict(id=i,fields=v if isinstance(v,dict) else {'count':v},**kw)

def project(events,inventory=None,valid=5,known=100,env='farm',rechecked=()):
    raw={}
    for e in events:
        if e.get('recorded',0)>known:continue
        if raw.setdefault(e['id'],e)!=e:raise ValueError('conflicting event ID')
    flags=set();rows={};states={};evidence={}
    absent=set(inventory or ())-raw.keys()
    coverage='INCOMPLETE' if absent else 'UNKNOWN' if inventory is None else 'COVERED_THROUGH_INVENTORY'
    for k,e in raw.items():
        if not e.get('trusted',True):
            flags.add('INVALID:'+k);continue
        if e.get('start',0)<=valid<e.get('end',101):rows[k]=e
        elif 'fields' in e:states[k]='HISTORICAL'
    claims={k:e for k,e in rows.items() if 'fields' in e}
    withdrawn={e['withdraw'] for e in rows.values() if 'withdraw' in e and e.get('authorized') and e.get('env',env)==env}
    active={}
    for k,e in claims.items():
        if k in withdrawn:states[k]='WITHDRAWN'
        elif e.get('env',env)!=env:states[k]='APPLICABILITY_UNKNOWN'
        else:active[k]=e
    output={}
    for field in sorted({f for e in active.values() for f in e['fields']}):
        group={k:e for k,e in active.items() if field in e['fields']}
        status={}; edges={k:set() for k in group}
        for k,e in group.items():
            if 'replaces' not in e:continue
            p=e['replaces'];scope=e.get('scope')
            if scope is not None and field not in scope:continue
            if not e.get('authorized',False) or (p in raw and not raw[p].get('trusted',True)):
                flags.add('INVALID_LINK:'+k);continue
            if p not in raw:
                flags.add('DANGLING:'+p);status[k]='UNRESOLVED';continue
            if p not in group:continue
            if scope is None:
                status[p]=status[k]='SCOPE_UNKNOWN';continue
            edges[k].add(p)
        cyc=cycles(edges)
        for k in cyc:status[k]='CYCLIC'
        for k in group:
            if k not in status and any(k in targets for targets in edges.values()):status[k]='HISTORICAL'
        candidates=set(group)-status.keys()
        winners=set()
        for k,e in rows.items():
            if 'winner' not in e or e.get('field')!=field:continue
            if (e.get('authorized') and e.get('env',env)==env and
                set(e['parties'])==candidates and e['winner'] in candidates):
                winners.add(e['winner'])
            else:flags.add('INVALID_DECISION:'+k)
        if len(winners)==1:
            for k in candidates-winners:status[k]='HISTORICAL'
            candidates=winners
        if len(winners)>1:flags.add('CONFLICTING_DECISIONS')
        # Withdrawal opens review. Require an explicit fresh support check to restore.
        for k in list(candidates):
            if any(claims[w].get('replaces')==k and field in (claims[w].get('scope') or [])
                   and claims[w].get('authorized') for w in withdrawn.intersection(claims)):
                if not (group[k].get('roots') and k in rechecked):
                    status[k]='UNRESOLVED'
                    candidates.remove(k)
        values={group[k]['fields'][field] for k in candidates}
        label=('UNRESOLVED' if absent or any(v in ('UNRESOLVED','SCOPE_UNKNOWN','CYCLIC') for v in status.values())
               else 'CONTESTED' if len(values)>1 else 'SUPPORT' if len(candidates)>1 else 'CURRENT')
        for k in candidates:status[k]=label
        output[field]=status
        byvalue={}
        for k in sorted(candidates):
            e=group[k];v=str(e['fields'][field])
            byvalue.setdefault(v,[]).append(dict(id=k,roots=sorted(set(e.get('roots',[]))),quality=e.get('quality','unverified')))
        evidence[field]={v:dict(reports=rs,distinct_roots=len({r for x in rs for r in x['roots']})) for v,rs in byvalue.items()}
    return dict(coverage=coverage,missing=sorted(absent),flags=sorted(flags),events=states,fields=output,evidence=evidence)

def transition(req,old,new):
    # Inputs are already scoped, authorized and verified effective capabilities.
    if req<=new and not req<=old:return 'NEWLY_FEASIBLE'
    if req<=old and not req<=new:return 'TEMPORARILY_INAPPLICABLE'
    return 'UNCHANGED'

def affected(source,links):
    levels={'contextual':1,'supporting':2,'critical':3}
    scores={source:3};todo=[source]
    while todo:
        a=todo.pop()
        for parent,child,kind in links:
            if parent!=a:continue
            score=min(scores[a],levels[kind])
            if score>scores.get(child,0):scores[child]=score;todo.append(child)
    return {k:['','CONTEXT_ONLY','REVIEW_CONFIDENCE','REQUIRES_REVALIDATION'][v] for k,v in scores.items() if k!=source}

def test():
    results={}
    def record(name,result,ok,n=1):
        if not ok:raise ValueError(name,result)
        results[name]=dict(checks=n,output=result)
    def case(name,events,expect,extra=lambda r:True,**kw):
        first=None
        for n,p in enumerate(permutations(events),1):
            r=project(p,**kw)
            if first is None:first=r
            if r!=first or r['fields'].get('count',{})!=expect or not extra(r):raise ValueError(name,r)
        record(name,first,True,n)
    def corr(k,v,p,**kw):
        return claim(k,v,replaces=p,**dict({'authorized':True,'scope':['count']},**kw))
    a=claim('a',40,roots=['field1']);b=corr('b',41,'a');c=corr('c',42,'b')
    u='UNRESOLVED';h='HISTORICAL';y='CURRENT';x='CONTESTED';s='SUPPORT'
    case('01 missing middle',[a,c],{'a':u,'c':u},lambda r:r['missing']==['b'] and r['flags']==['DANGLING:b'],inventory='abc')
    case('02 silent middle omission',[a,claim('c',40)],{'a':s,'c':s},lambda r:r['coverage']=='UNKNOWN')
    case('03 missing tip',[a,b],{'a':h,'b':u},lambda r:r['coverage']=='INCOMPLETE' and r['missing']==['c'],inventory='abc')
    case('04 unknown tip',[a,b],{'a':h,'b':y},lambda r:r['coverage']=='UNKNOWN')
    case('05 scoped',[claim('a',dict(count=40,bed=2)),b],{'a':h,'b':y},lambda r:r['fields']['bed']=={'a':y})
    case('06 no scope',[a,dict(b,scope=None)],dict.fromkeys('ab','SCOPE_UNKNOWN'))
    for num,root,nroots in [('07','field2',2),('08','field1',1)]:
        case(num+' provenance',[a,claim('b',40,roots=[root])],{'a':s,'b':s},lambda r:r['evidence']['count']['40']['distinct_roots']==nroots)
    case('09 dispute',[a,claim('b',43)],{'a':x,'b':x})
    case('10 periods',[dict(a,end=5),claim('b',43,start=5)],{'b':y},lambda r:r['events']=={'a':h})
    case('11 unauthorized link',[a,dict(b,authorized=False,fields={'count':40})],{'a':s,'b':s},lambda r:r['flags']==['INVALID_LINK:b'])
    case('11b untrusted source',[a,dict(b,trusted=False)],{'a':y},lambda r:r['flags']==['INVALID:b'])
    case('12 cycle',[corr('a',40,'c'),b,c],dict.fromkeys('abc','CYCLIC'))
    case('13 challenge',[a,b,claim('e',42)],{'a':h,'b':x,'e':x})
    case('14 retracted replacement',[a,b,dict(id='w',withdraw='b',authorized=True)],{'a':y},lambda r:r['events']=={'b':'WITHDRAWN'},rechecked={'a'})
    case('extra review pending',[a,b,dict(id='w',withdraw='b',authorized=True)],{'a':u})
    case('15 environment',[a,claim('b',41,env='other')],{'a':y},lambda r:r['events']=={'b':'APPLICABILITY_UNKNOWN'})
    z=transition({'exec'},set(),{'exec'}),transition({'read'},{'read'},{'read','exec'})
    record('16 gain',z,z==('NEWLY_FEASIBLE','UNCHANGED'))
    z=transition({'exec'},{'exec'},set())
    record('17 loss',z,z=='TEMPORARILY_INAPPLICABLE')
    z=affected('measurement',[('measurement','yield','critical'),('yield','plan','critical'),('measurement','review','supporting'),('yield','notes','contextual')])
    record('18 dependencies',z,z=={'yield':'REQUIRES_REVALIDATION','plan':'REQUIRES_REVALIDATION','review':'REVIEW_CONFIDENCE','notes':'CONTEXT_ONLY'})
    pair=[dict(a,roots=['s1','s2','s3'],quality='reproduced'),claim('b',41,roots=['s4'])]
    case('19 evidence imbalance',pair,{'a':x,'b':x},lambda r:[r['evidence']['count'][v]['distinct_roots'] for v in ['40','41']]==[3,1])
    decision=dict(id='d',winner='b',parties=['a','b'],field='count',authorized=True)
    case('20 ruling',pair+[decision],{'a':h,'b':y})
    case('extra conflicting rulings',pair+[decision,dict(decision,id='e',winner='a')],{'a':x,'b':x},lambda r:'CONFLICTING_DECISIONS' in r['flags'])
    case('extra historical',[a,dict(b,recorded=8)],{'a':y},known=7)
    case('extra unsupported gap',[a,c],{'a':u,'c':u},lambda r:r['flags']==['DANGLING:b'])
    case('extra unauthorized retraction',[a,b,dict(id='w',withdraw='b')],{'a':h,'b':y})
    case('extra identical retry',[a,a],{'a':y})
    try:project([a,claim('a',41)])
    except ValueError:record('extra ID collision','rejected',True)
    else:raise ValueError('accepted collision')
    for p,q in product(['IN','OUT','UNRESOLVED'],repeat=2):
        state=justify({'p':p,'q':q},{'r':[(['p'],['q'])]})
        expected={('IN','OUT'):'IN',('IN','UNRESOLVED'):u,(u,'OUT'):u,(u,u):u}.get((p,q),'OUT')
        record('logic '+p+' '+q,state,state['r']==expected)
    z=justify({'a':'IN'},{'b':[(['missing'],[]),(['a'],[])],'c':[([],['missing'])],'d':[(['e'],[])],'e':[(['d'],[])]})
    record('logic alternatives and cycle',z,z['b']=='IN' and z['c']==u and z['d']==z['e']=='CYCLIC')
    print(json.dumps(dict(version='0.2 DEV',checks=sum(x['checks'] for x in results.values()),tests=results),indent=2,sort_keys=True))

if __name__=='__main__':test()
