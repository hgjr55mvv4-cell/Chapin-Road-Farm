from dispatch import plan,key
from itertools import product,permutations
import json
from pathlib import Path
from collections import Counter
base=Path(__file__).parent
def save(name,x): (base/name).write_text(json.dumps(x,indent=2,sort_keys=True)+'\n')
def check(z):
    if not z:raise ValueError('disagreement')
questions={
 'coverage':dict(actor='archive',cost=3,ready=True,prompt='Does an independent inventory cover the observation through the stated cutoff?'),
 'conflict':dict(actor='review',cost=1,ready=True,prompt='Is there an unresolved competing correction for that same plot, period and field?'),
 'context':dict(actor='field',cost=1,ready=True,prompt='Is this the same plot and weighing convention?'),
 'approval':dict(actor='curator',cost=2,ready=True,prompt='Does the recorded decision cover this specific correction? Read only.'),
 'color':dict(actor='field',cost=1,ready=True,prompt='Was the marker blue?')}
worlds=[]
for bits in product(('no','yes'),repeat=5):
    cover,clash,scope,accepted,color=bits
    decision='hold' if scope=='no' or cover=='no' or (clash=='yes' and accepted=='no') else 'use'
    worlds.append(dict(id='w%02d'%len(worlds),decision=decision,facts=dict(zip(questions,bits))))
case={'questions':questions,'worlds':worlds}
save('case.json',case);save('observations.json',{})
save('first-question.json',plan(case,{}))
totals=Counter()
def run(w,policy):
    answers={};cost=0
    while True:
        r=plan(case,answers,policy)
        if r['state']!='ASK':break
        k=r['question'];check(k not in answers and questions[k]['ready'])
        answers[k]=w['facts'][k];cost+=questions[k]['cost']
    # Independent tabulation of what a full reachable transcript determines.
    possible={v['decision'] for v in worlds if all(v['facts'][k]==w['facts'][k] for k,d in questions.items() if d['ready'])}
    check((len(possible)==1 and r.get('decision')==w['decision']) or (len(possible)>1 and r['state']=='UNKNOWN'))
    return r['state'],cost,len(answers)
for mask in product((False,True),repeat=5):
    for k,v in zip(questions,mask):questions[k]['ready']=v
    for w in worlds:
        for policy in ('adaptive','greedy','cheapest'):
            status,c,n=run(w,policy);totals[policy+' '+status]+=1
            totals[policy+' cost']+=c;totals[policy+' questions']+=n
            if all(mask):
                totals[policy+' full cost']+=c;totals[policy+' full questions']+=n
# Strong static control: best question ordering chosen in hindsight, with early stopping.
def static(order):
    total=0
    for w in worlds:
        possible=worlds
        for k in order:
            if len({v['decision'] for v in possible})==1:break
            total+=questions[k]['cost']
            possible=[v for v in possible if v['facts'][k]==w['facts'][k]]
    return total
best=min((static(order),order) for order in permutations(questions))
check(plan(case,{'conflict':'not recorded'})['state']=='CONFLICT')
check(totals['adaptive full cost']<=best[0])
# Complementary specialists: selecting the second test depends on the first.
from copy import deepcopy
branch=deepcopy(case)
for w in branch['worlds']:
    f=w['facts'];w['decision']=f['approval' if f['context']=='yes' else 'coverage']
case0=case;case=branch;worlds=branch['worlds']
branch_best=min((static(order),order) for order in permutations(questions))
branch_total=sum(run(w,'adaptive')[1] for w in worlds)
save('branch-case.json',branch)
save('benchmark.json',dict(primary=totals,full_static=best,branch_static=branch_best,branch_adaptive=branch_total))
print((base/'benchmark.json').read_text())
