"""Synthetic routing contest. Python 3.12. Run with a saved hexadecimal seed."""
import hashlib, itertools, json, random, sys, time
from routes import discover, Skill, changes


def manual(skills, inputs, goal):
    # Work backwards. Select one producer for each needed fact, paying once.
    best = None

    def choose(needed, selected):
        nonlocal best
        missing = needed - set(inputs) - selected.keys()
        if missing:
            target = min(missing)
            for s in skills:
                if s.gives == target:
                    choose(needed.union(s.needs), {**selected, target:s})
            return
        pending = dict(selected)
        ready = set(inputs)
        path = []
        while pending:
            possible = [s for s in pending.values() if ready.issuperset(s.needs)]
            if not possible:
                return
            s = min(possible, key=lambda s:s.name)
            path.append(s.name)
            ready.add(s.gives)
            del pending[s.gives]
        candidate = sum(s.cost for s in selected.values()), tuple(path)
        if best is None or candidate < best:
            best = candidate

    choose({goal}, {})
    return best


def oracle(skills):
    # Independent exhaustive subset check, forward closure. At most eight steps.
    costs = []
    for size in range(1, min(8,len(skills))+1):
        for subset in itertools.combinations(skills,size):
            reach = {'x'}
            for _ in subset:
                reach |= {s.gives for s in subset if all(k in reach for k in s.needs)}
            if 'g' in reach:
                costs.append(sum(s.cost for s in subset))
    return min(costs, default=None)


def cases(seed):
    r = random.Random(seed)
    for i in range(30):
        skills = []
        def add(needs, out, cost):
            skills.append(Skill('s%02d'%len(skills),tuple(needs),out,cost,None))
        if i%3 == 0:
            for k in 'abcd':
                add('x',k,r.randint(1,7))
            add('ab','g',r.randint(1,7))
            add('cd','g',r.randint(1,7))
            add('a','c',r.randint(1,7))
            add('b','d',r.randint(1,7))
        elif i%3 == 1:
            for _ in range(8):
                add(r.sample('xabcdg', r.randint(1,2)), r.choice('abcdg'), r.randint(1,7))
        else:
            add('x','a',r.randint(5,8))
            add('a','g',r.randint(5,8))
            for j in range(9):
                add('x','n'+str(j),1)
        r.shuffle(skills)
        yield skills


def score(route, skills, expected):
    if route is None:
        return 'correct' if expected is None else 'wrong'
    cost,path = route
    known = {'x'}
    paid = 0
    for name in path:
        s = next(s for s in skills if s.name == name)
        if not known.issuperset(s.needs):
            return 'wrong'
        known.add(s.gives)
        paid += s.cost
    return 'correct' if 'g' in known and paid == cost == expected and len(path)<=8 else 'wrong'


def run(seed):
    rows = []
    cpu = {'manual':0,'discover':0}
    for i,skills in enumerate(cases(seed)):
        pair = [skills, skills+[Skill('irrelevant',('x',),'unused',1,None)]]
        row = dict(case=i, costs=[], manual=[], discover=[])
        for group in pair:
            expected = oracle(group)
            row['costs'].append(expected)
            for method in ([manual,discover] if i%2 else [discover,manual]):
                t = time.process_time_ns()
                try:
                    route = method(group,{'x'},'g')
                except RuntimeError:
                    status = 'unknown'
                else:
                    status = score(route,group,expected)
                cpu[method.__name__] += time.process_time_ns()-t
                row[method.__name__].append(status)
        try:
            delta = list(changes(*pair,{'job':({'x'},'g')}))
            row['null'] = 'unexpected' if delta else 'empty'
        except RuntimeError:
            row['null'] = 'unknown'
        rows.append(row)
    print(json.dumps(dict(seed=hex(seed),rows=rows),sort_keys=True))
    print('method CPU ns excluding oracle, scoring and null check',cpu,file=sys.stderr)


if __name__ == '__main__':
    run(int(sys.argv[1],16))
