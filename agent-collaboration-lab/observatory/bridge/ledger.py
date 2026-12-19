"""Observatory 0.5 DEV. Offline, additive, synthetic packets. Python 3.10+."""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import tempfile

CORE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CORE))
import observatory as legacy
import capsule

VERSION = 'observatory/5'
MAX_BYTES = 2_000_000
MAX_EVENTS = 1000
RECIPES = ('distinct', 'mass', 'dependency')
LABEL = re.compile('[a-z][a-z0-9-]{0,39}')
HASH = re.compile('[a-f0-9]{64}')


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def encode(obj):
    return legacy.pack(obj)


def digest(obj):
    return legacy.digest(obj)


def parse(raw):
    require(len(raw) <= MAX_BYTES, 'packet size limit')
    try:
        return json.loads(raw.decode('utf8'), object_pairs_hook=legacy.unique)
    except RecursionError as exc:
        raise ValueError('too deeply nested') from exc


def shape(obj, fields):
    require(type(obj) is dict and set(obj) == set(fields.split()), 'schema mismatch')


def integer(v, lo, hi):
    require(type(v) is int and lo <= v <= hi, 'invalid integer')
    return v


def calculate(recipe, data):
    """Trusted local kernels only. Integer mass readings are explicit g or kg."""
    require(type(data) is list and 0 < len(data) <= 128, 'input length')
    if recipe == 'distinct':
        return capsule.compute(data)
    if recipe == 'mass':
        total = 0
        for pair in data:
            require(type(pair) is list and len(pair) == 2 and pair[1] in ('g','kg'), 'unknown unit')
            total += integer(pair[0], 0, 1000000) * (1000 if pair[1] == 'kg' else 1)
        return total
    if recipe == 'dependency':
        # Four sources, then ordered strict binary operators. Return source mask.
        masks = [1, 2, 4, 8]
        for pair in data:
            require(type(pair) is list and len(pair) == 2, 'edge shape')
            a,b = (integer(x, 0, len(masks)-1) for x in pair)
            masks.append(masks[a] | masks[b])
        return masks[-1]
    raise ValueError('unknown recipe')


def task(name, recipe, data, previous=''):
    return dict(kind='task', name=name, recipe=recipe, data=data, previous=previous)


def answer(t, actor):
    return dict(kind='result', task=digest(t), actor=actor,
                value=calculate(t['recipe'], t['data']))


def validate(events):
    require(type(events) is list and len(events) <= MAX_EVENTS, 'event limit')
    index, roots, replies, children = {}, {}, {}, {}
    for e in events:
        require(type(e) is dict, 'invalid row')
        if e.get('kind') == 'task':
            shape(e, 'kind name recipe data previous')
            require(type(e['name']) is str and LABEL.fullmatch(e['name']), 'bad task id')
            prev=e['previous']
            require(type(prev) is str and (not prev or HASH.fullmatch(prev)), 'bad predecessor')
            calculate(e['recipe'],e['data'])
            if not prev:
                require(e['name'] not in roots, 'conflicting task identity')
                roots[e['name']]=digest(e)
            else:
                require(prev not in children, 'competing corrections')
                children[prev]=digest(e)
        else:
            shape(e,'kind task actor value')
            require(e['kind']=='result' and type(e['task']) is str and HASH.fullmatch(e['task']), 'bad target')
            require(type(e['actor']) is str and LABEL.fullmatch(e['actor']), 'bad label')
            integer(e['value'],-10**12,10**12)
            key=(e['task'],e['actor'])
            require(key not in replies,'conflicting reply')
            replies[key]=e
        h=digest(e)
        require(h not in index,'duplicate event in packet')
        index[h]=e
    for p,h in children.items():
        require(p in index and index[p]['kind']=='task' and
                index[p]['name']==index[h]['name'], 'orphan or renamed correction')
    for h,actor in replies:
        require(h in index and index[h]['kind']=='task','orphan result')
    active={}
    visited=set()
    for name,h in sorted(roots.items()):
        while h in children:
            require(h not in visited,'cycle')
            visited.add(h)
            h=children[h]
        active[name]=h
    require(len(visited)==len(children),'unreachable correction')
    return index,active


def packet(events):
    idx,_=validate(events)
    body=dict(schema=VERSION,events=[idx[h] for h in sorted(idx)])
    raw=encode(dict(body,root=digest(body)))
    require(len(raw)<=MAX_BYTES,'snapshot size limit')
    return raw


def unpack(raw):
    obj=parse(raw)
    shape(obj,'events schema root')
    require(obj['schema']==VERSION and packet(obj['events'])==raw,'noncanonical packet or digest mismatch')
    return obj['events']


def summary(events):
    index,active=validate(events)
    rows=[]
    for name,h in active.items():
        t=index[h]
        expected=calculate(t['recipe'],t['data'])
        reports=[e for e in events if e.get('task')==h]
        bad=sum(e['value']!=expected for e in reports)
        rows.append(dict(name=name,version=h,recipe=t['recipe'],received=len(reports),
                         status='review' if bad else ('matched' if reports else 'open')))
    return dict(root=parse(packet(events))['root'],events=len(events),tasks=rows,
                identity='unverified',scope='synthetic')


def put(path,raw):
    """Publish complete immutable bytes. Never replace a conflicting artifact."""
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        tmp=Path(f.name)
        try:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
    try:
        try:
            os.link(tmp,path)
        except FileExistsError:
            pass
        require(path.is_file() and not path.is_symlink() and read(path)==raw,'different file already exists')
    finally:
        tmp.unlink(missing_ok=True)


def read(path):
    with open(path,'rb') as f:
        raw=f.read(MAX_BYTES+1)
    require(len(raw)<=MAX_BYTES,'file size limit')
    return raw


class Ledger:
    """Serialize local writers. Receipts can only be derived from the local replay."""
    def __init__(self,path):
        self.db=sqlite3.connect(path,timeout=10)
        with self.db:
            self.db.execute('CREATE TABLE IF NOT EXISTS journal(h TEXT PRIMARY KEY, raw BLOB NOT NULL)')
            self.db.execute('CREATE TABLE IF NOT EXISTS checkpoint(id INTEGER PRIMARY KEY, root TEXT NOT NULL)')
            self.db.execute('INSERT OR IGNORE INTO checkpoint VALUES(1,?)',(parse(packet([]))['root'],))

    def close(self):
        self.db.close()

    def _snapshot(self):
        rows=[]
        for h,raw in self.db.execute('SELECT h,raw FROM journal ORDER BY h'):
            e=parse(raw)
            require(encode(e)==raw and digest(e)==h,'damaged row')
            rows.append(e)
        root=self.db.execute('SELECT root FROM checkpoint WHERE id=1').fetchone()
        require(root==(parse(packet(rows))['root'],),'incomplete local history')
        return rows

    def snapshot(self):
        with self.db:
            self.db.execute('BEGIN')
            return self._snapshot()

    def merge(self,raw,expected=None):
        incoming=unpack(raw)
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            old=self._snapshot()
            if expected is not None:
                require(parse(packet(old))['root']==expected,'stale view')
            idx,_=validate(old)
            for e in incoming:
                idx[digest(e)]=e
            merged=list(idx.values())
            root=parse(packet(merged))['root']
            self.db.executemany('INSERT OR IGNORE INTO journal VALUES(?,?)',
                                ((digest(e),encode(e)) for e in incoming))
            self.db.execute('UPDATE checkpoint SET root=? WHERE id=1',(root,))
            require(len(self._snapshot())==len(idx),'readback failed')
        return len(idx)-len(old)

    def run(self,actor):
        old=self.snapshot()
        idx,active=validate(old)
        present={(e['task'],e['actor']) for e in old if e['kind']=='result'}
        new=[answer(idx[h],actor) for h in active.values() if (h,actor) not in present]
        return self.merge(packet(old+new),parse(packet(old))['root'])


def scan(db,folder):
    """Bounded reconciliation pass. Invalid packets do not obstruct later ones."""
    report=[]
    require(Path(folder).is_dir(),'missing inbox')
    entries=sorted(Path(folder).glob('*.obs'))
    require(len(entries)<=128,'inbox limit')
    for p in entries:
        try:
            require(p.is_file() and not p.is_symlink(),'regular file required')
            raw=read(p)
            added=db.merge(raw)
            report.append((p.name,'added' if added else 'duplicate',added))
        except (ValueError,OSError,TypeError) as err:
            report.append((p.name,'review',str(err)))
    return report


def demo():
    return [task('harvest-count','distinct',[9,3,9,4,-2,3]),
            task('crate-weight','mass',[[15,'kg'],[10,'g']]),
            task('source-check','dependency',[[0,2],[4,3]])]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db',default='observatory.sqlite')
    sub=parser.add_subparsers(dest='action',required=True)
    for action in ('seed','status','import','export','scan','run','new','revise'):
        p=sub.add_parser(action)
        if action in ('import','export','scan'):p.add_argument('path')
        if action=='run':p.add_argument('actor')
        if action in ('new','revise'):
            p.add_argument('name')
            p.add_argument('recipe',choices=RECIPES)
            p.add_argument('data',help='JSON array')
            if action=='revise':p.add_argument('previous',help='expected active version')
    args=parser.parse_args()
    action=args.action
    with closing(Ledger(args.db)) as db:
        if action=='seed':db.merge(packet(demo()))
        if action=='import':db.merge(read(args.path))
        if action=='export':put(args.path,packet(db.snapshot()))
        if action=='scan':print(json.dumps(scan(db,args.path)))
        if action=='run':db.run(args.actor)
        if action in ('new','revise'):
            old=db.snapshot()
            previous=getattr(args,'previous','')
            if action=='revise':
                require(validate(old)[1].get(args.name)==previous,'stale task')
            t=task(args.name,args.recipe,parse(args.data.encode()),previous)
            db.merge(packet(old+[t]),parse(packet(old))['root'])
        print(json.dumps(summary(db.snapshot()),indent=2))


if __name__=='__main__':
    main()
