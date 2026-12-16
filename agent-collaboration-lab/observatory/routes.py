"""Bounded, local-only composition. Artifact types are versioned contract names."""
from dataclasses import dataclass
from heapq import heappop, heappush
from typing import Callable


@dataclass(frozen=True)
class Skill:
    name: str
    needs: tuple[str, ...]
    gives: str
    cost: int
    run: Callable


def discover(skills, inputs, goal, limit=8, budget=1024):
    """Find a minimum-cost executable sequence for pure, interchangeable outputs.
    Shared prerequisites are paid once. No skill can erase facts or self-ground.
    """
    catalog = {s.name: s for s in skills}
    if (len(catalog) != len(skills) or len(skills) > 32 or
            any(type(s.cost) is not int or s.cost < 1 for s in skills)):
        raise ValueError('invalid catalog')
    queue = [(0, (), frozenset(inputs))]
    seen = set()
    while queue:
        cost, path, facts = heappop(queue)
        if goal in facts:
            return cost, path
        state = facts, len(path)
        if state in seen:
            continue
        seen.add(state)
        if len(seen) > budget:
            raise RuntimeError('unknown: state budget exhausted')
        if len(path) >= limit:
            continue
        for s in catalog.values():
            if s.gives not in facts and facts.issuperset(s.needs):
                heappush(queue, (cost+s.cost, path+(s.name,), facts | {s.gives}))
    return None


def execute(skills, inputs, goal, route):
    """Recheck against the caller's current approved catalog at point of use."""
    if not route or route != discover(skills, inputs, goal):
        raise ValueError('stale or invalid route')
    values = dict(inputs)
    catalog = {s.name: s for s in skills}
    for name in route[1]:
        s = catalog[name]
        values[s.gives] = s.run(*(values[k] for k in s.needs))
    return values[goal]


def changes(before, after, jobs):
    """Scope the comparison to one environment and permission set per call."""
    for name, (inputs, goal) in jobs.items():
        old, new = (discover(c, inputs, goal) for c in (before, after))
        if old != new:
            yield dict(job=name, before=old, after=new,
                       status='unblocked' if old is None else 'blocked' if new is None
                       else 'cheaper' if new[0] < old[0] else 'changed')
