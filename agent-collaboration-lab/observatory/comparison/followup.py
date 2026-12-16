"""Post-freeze DEV. Restrict to the transitive producers of a goal."""
import json
from pathlib import Path
from contest import cases, score, oracle
from routes import discover, Skill, changes


def relevant(skills, goal):
    needed = {goal}
    while True:
        before = len(needed)
        for s in skills:
            if s.gives in needed:
                needed.update(s.needs)
        if len(needed) == before:
            return [s for s in skills if s.gives in needed]


def check(seed):
    passed = nulls = 0
    for skills in cases(seed):
        after = skills + [Skill('irrelevant',('x',),'unused',1,None)]
        a,b = [relevant(group,'g') for group in (skills,after)]
        for subset,group in [(a,skills),(b,after)]:
            path = discover(subset, {'x'},'g')
            passed += score(path,group,oracle(group)) == 'correct'
        nulls += not list(changes(a,b,{'job':({'x'},'g')}))
    return passed, nulls


def sharing():
    # A shared prerequisite branches to a and b. All outputs are interchangeable.
    old = [Skill(name,tuple(inputs),name,cost,None) for name,inputs,cost in
           [('p','x',5),('a','p',1),('b','p',1),('g','ab',1)]]
    new = old + [Skill('shortcut',('x',),'g',9,None)]
    actual = [discover(s,{'x'},'g')[0] for s in (old,new)]
    tree = 5+1+5+1+1
    return dict(exact_costs=actual, tree_baseline=tree,
                tree_gain=tree-9, actual_gain=actual[0]-actual[1])


if __name__ == '__main__':
    result = check(int(json.loads(Path('rows.json').read_text())['seed'],16))
    print(result,sharing())
    if result != (60,30) or sharing()['actual_gain'] != 0:
        raise ValueError('unexpected result')
