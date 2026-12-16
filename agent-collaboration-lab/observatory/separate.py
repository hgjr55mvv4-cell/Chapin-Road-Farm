"""Exploratory DeepSeek vectors, including intentional revisions. Run from this directory."""
from itertools import product, combinations
import baseline
import json
results={}
def test(key,value,expected):
    if value!=expected:raise AssertionError((key,value,expected))
    results[key]=value
def subsets(items):
    for i in range(len(items)+1):
        for row in combinations(sorted(items),i):yield set(row)
def derive(seed,rules,dag=False):
    nodes=set(rules);pending=set(nodes);out=set(seed)
    while pending:
        ready={k for k in pending if all(not (p & pending) for p in rules[k])} if dag else {k for k in pending if any(p<=out for p in rules[k])}
        if not ready:break
        out.update(k for k in ready if any(p<=out for p in rules[k]))
        pending-=ready
    return sorted(out),sorted(pending)
def stable(program):
    # Bounded finite normal programs. Enumerate reducts only for tiny fixtures.
    atoms={a for a,p,n in program}
    if len(atoms)>8:raise ValueError()
    answers=[]
    for choice in subsets(atoms):
        rules={k:[p for a,p,n in program if k==a and not n&choice] for k in atoms}
        if set(derive(set(),rules)[0])==choice:answers.append(sorted(choice))
    return answers
def repairs(routes,available):
    missing=[r-available for r in routes]
    return sorted({tuple(sorted(m)) for m in missing if not any(n<m for n in missing)})
def profile(a,b,classes):
    return {c:('shared' if a.get(c,set())&b.get(c,set()) else
               'unknown' if not a.get(c) or not b.get(c) else 'disjoint recorded roots') for c in classes}
# dictionaries contain already-expanded ancestor sets, not claims of independence
rules={'a':[{'b'},{'e'}],'b':[{'a'}]}
test('01 dag',derive({'e'},rules,True),(['e'],['a','b']))
test('01 closure',derive({'e'},rules),(['a','b','e'],[]))
test('01 v02',baseline.justify({'e':'IN'},{'a':[(['b'],[]),(['e'],[])],'b':[(['a'],[])]})['a'],'CYCLIC')
test('02',stable([('a',set(),{'b'}),('b',set(),{'a'})]),[['a'],['b']])
test('odd negation',stable([('a',set(),{'a'})]),[])
checks=[lambda x:x>10,lambda x:x<15,lambda x:x<=10]
test('03',[any(f(x) and g(x) for x in range(9,17)) for f,g in combinations(checks,2)],[True,False,True])
test('04',len(set.union(*[{'E1'}]*3)),1)
def support(first):return baseline.justify({'e1':first,'e2':'IN'},{'a':[(['e1'],[]),(['e2'],[])]})['a']
test('05',support('OUT'),'IN')
test('06',repairs([{'A.compute','B.publish','A>B'}],{'A.compute','B.publish'}),[('A>B',)])
a=baseline.claim('a',40);b=baseline.claim('b',41,replaces='a',scope=['count'],authorized=True)
test('07 no restoration',baseline.project([a,b,dict(id='w',withdraw='b',authorized=True)])['fields']['count']['a'],'UNRESOLVED')
test('08 known outside range',6<=7.5<=7,False)
test('09',profile({'account':{'x'}},{'account':{'x'}},['account']),{'account':'shared'})
before={'truth':'supported','available':set()};after={**before,'available':{'compute'}}
test('10',[before['truth']==after['truth'],repairs([{'compute'}],after['available'])],[True,[()]])
test('11',profile({'family':{'m'}},{'family':{'m'}},['family','training']),{'family':'shared','training':'unknown'})
test('12',support('UNRESOLVED'),'IN')
test('13',baseline.justify({'live':'UNRESOLVED'},{'a':[(['live'],[])]})['a'],'UNRESOLVED')
test('14',profile({'checkpoint':{'x'}},{'checkpoint':{'x'}},['checkpoint']),{'checkpoint':'shared'})
test('15',baseline.justify({},{'a':[(['missing'],[])]})['a'],'UNRESOLVED')
test('16 open evidence',derive(set(),{'a':[{'e'}],'e':[{'f'}],'f':[{'e'}]}),([],['a','e','f']))
test('16 closed positive program',stable([('a',{'e'},set()),('e',{'f'},set()),('f',{'e'},set())]),[[]])
test('disjoint alternatives',repairs([{'x'},{'y'}],set()),[('x',),('y',)])
test('already feasible',repairs([{'link'},set()],set()),[()])
# Compare minimal repairs with brute force acquisition across every 3-feature route family.
universe=set('abc'); all_routes=list(subsets(universe)); n=0
for enabled in product((0,1),repeat=8):
    routes=[r for on,r in zip(enabled,all_routes) if on]
    for initial in all_routes:
        best=[]
        for add in subsets(universe-initial):
            if any(r<=initial|add for r in routes) and not any(p<=add for p in best):best.append(add)
        if repairs(routes,initial)!=sorted(tuple(sorted(p)) for p in best):raise AssertionError()
        n+=1
test('route comparisons',n,2048)
print(json.dumps(results,indent=2,sort_keys=True))
