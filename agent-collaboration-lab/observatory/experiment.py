"""Exploration only. Local synthetic channels supply either a list or a short proof."""
import json
from copy import deepcopy
from pathlib import Path
import re
from dispatch import key, plan
from routes import Skill, changes, discover, execute

ROOT = Path(__file__).parent
CARD = 'parse-tip@1'


def parse(raw):
    match = re.fullmatch(rb'v1 ([1-9][0-9]{0,6}) ([0-9a-f]{64})', raw)
    if not match:
        raise ValueError('invalid witness format')
    return int(match[1]), match[2].decode()


def compare(receipt, expected):
    return 'yes' if receipt == expected else 'no'


def full(raw):
    rows = json.loads(raw)
    return len(rows), key(rows)


def catalog(approved):
    # Only this local code can provide implementations. A card is an offer.
    old = [Skill('inventory@1', ('full',), 'receipt', 12, full),
           Skill('compare@1', ('receipt','expected'), 'coverage', 1, compare),
           Skill('screen@1', ('coverage',), 'screen', 1,
                 lambda x: 'review' if x == 'yes' else 'hold')]
    return old + ([Skill(CARD, ('tip',), 'receipt', 1, parse)] if CARD in approved else [])


def offers(events, approved):
    return approved & {e['evidence'] for e in events.values() if e['kind']=='card'}


def sample(covered):
    # Trusted synthetic inventory at the exact cutoff. Raw input authenticity
    # and matching time/scope must be established outside this fixture.
    rows = [key(['synthetic', i]) for i in range(32)]
    expected = len(rows), key(rows)
    if not covered:
        rows.pop()
    return dict(full=json.dumps(rows).encode(), expected=expected,
                tip=f'v1 {len(rows)} {key(rows)}'.encode())


def trial(case, mode, arm):
    c = deepcopy(case)
    skills = catalog({CARD} if arm != 'old' else set())
    names = ['tip','expected'] + (['full'] if mode=='both' else [])
    route = (2, ()) if arm=='direct' else discover(skills, names, 'coverage', limit=1 if arm=='one' else 8)
    # The one-pass control can still use the complete incumbent workflow.
    if arm == 'one' and route is None:
        skills = catalog(set())
        route = discover(skills, names, 'coverage')
    c['questions']['coverage'].update(ready=bool(route), cost=route[0] if route else 1)
    totals = dict(correct=0, wrong=0, unknown=0, witness_bytes=0, questions=0)
    for w in c['worlds']:
        obs = {}
        while True:
            r = plan(c, obs)
            if r['state'] != 'ASK':
                break
            name = r['question']
            totals['questions'] += 1
            if name == 'coverage':
                data = sample(w['facts'][name]=='yes')
                if arm == 'direct':
                    answer = compare(parse(data['tip']), data['expected'])
                    source = 'tip'
                else:
                    answer = execute(skills, {k:data[k] for k in names}, name, route)
                    source = 'tip' if CARD in route[1] else 'full'
                totals['witness_bytes'] += len(data[source])
                obs[name] = answer
            else:
                obs[name] = w['facts'][name]
        status = 'unknown' if r['state']=='UNKNOWN' else (
            'correct' if r.get('decision')==w['decision'] else 'wrong')
        totals[status] += 1
    return totals


def report():
    cases = [json.loads((ROOT/name).read_text()) for name in ('case.json','branch-case.json')]
    jobs = {'new': (['tip','expected'], 'screen'),
            'existing': (['tip','expected','full'], 'coverage'),
            'unrelated': (['full'], 'receipt')}
    delta = list(changes(catalog(set()),catalog({CARD}),jobs))
    results = {}
    for mode in ('tip-only','both'):
        results[mode] = {}
        for arm in ('old','one','composed','direct'):
            rows = [trial(c, mode, arm) for c in cases]
            results[mode][arm] = {k:sum(r[k] for r in rows) for k in rows[0]}
    return dict(exploratory=True, changes=delta, outcomes=results)


if __name__ == '__main__':
    print(json.dumps(report(), indent=2))
