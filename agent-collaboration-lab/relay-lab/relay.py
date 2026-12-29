"""Synthetic local pilot. One trusted task issuer. All received lines are data."""
import hashlib
import json
import os
import re
import sqlite3
import sys
from pathlib import Path


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def request(raw):
    if len(raw)>8192:
        raise ValueError('oversize')
    data=json.loads(raw.decode('ascii'))
    if (type(data)!=dict or set(data)!={'id','rows','version'} or
        json.dumps(data,sort_keys=True,separators=(',',':')).encode()!=raw or
        type(data['id'])!=str or not re.fullmatch(r'[a-z][a-z0-9-]{0,39}',data['id']) or
        type(data['version'])!=int or not 1<=data['version']<=99999 or
        type(data['rows'])!=list or not 1<=len(data['rows'])<=200):
        raise ValueError('invalid task')
    for row in data['rows']:
        if (type(row)!=list or len(row)!=3 or type(row[0])!=str or
            not re.fullmatch('[A-Z]{1,4}',row[0]) or type(row[1])!=int or
            not 1<=row[1]<=99999 or type(row[2])!=int or not 0<=row[2]<=1000000):
            raise ValueError('invalid row')
    return data


def direct(data):
    # Ascending revision replay. Only disagreements at the maximum matter.
    latest={}
    for lot,rev,value in sorted(data['rows']):
        if lot not in latest or latest[lot][0]<rev:
            latest[lot]=(rev,set())
        latest[lot][1].add(value)
    if any(len(group)>1 for _,group in latest.values()):
        return 'REVIEW -'
    return 'OK '+str(sum(next(iter(group)) for _,group in latest.values()))


def connect(path):
    db=sqlite3.connect(path,timeout=5)
    db.executescript("""
    create table if not exists task(id text primary key, version integer, hash text, raw blob);
    create table if not exists receipt(hash text primary key, reply text);
    create table if not exists outbox(hash text primary key, packet text);
    """)
    return db


def issue(db, raw):
    data=request(raw)
    with db:
        db.execute('begin immediate')
        h=sha(raw)
        old=db.execute('select version,hash from task where id=?',(data['id'],)).fetchone()
        if old and old[1]==h:
            return h
        if old and old[0]>=data['version']:
            raise ValueError('stale or conflicting issue')
        db.execute('insert or replace into task values(?,?,?,?)',
                   (data['id'],data['version'],h,raw))
        return h


def accept(db, line, interrupt=None):
    if len(line)>200 or not re.fullmatch(
            r'OBS1 [a-z][a-z0-9-]{0,39} [a-f0-9]{64} (OK (0|[1-9][0-9]{0,8})|REVIEW -)',line):
        raise ValueError('invalid reply')
    _,name,h,answer=line.split(' ',3)
    with db:
        db.execute('begin immediate')
        row=db.execute('select hash,raw from task where id=?',(name,)).fetchone()
        if not row or row[0]!=h or sha(row[1])!=h:
            raise ValueError('stale or unknown task')
        if direct(request(row[1]))!=answer:
            raise ValueError('incorrect answer')
        if db.execute('select 1 from receipt where hash=?',(h,)).fetchone():
            return 'DUPLICATE'
        db.execute('insert into receipt values(?,?)',(h,line))
        if interrupt:
            interrupt()
        db.execute('insert into outbox values(?,?)',(h,'CHECKED '+line))
    return 'ACCEPTED'


def deliver(db, folder, interrupt=None):
    """Local single operator. Re-emit missing current receipts by immutable key."""
    folder=Path(folder)
    folder.mkdir(exist_ok=True)
    with db:
        db.execute('begin immediate')
        rows=db.execute('select hash,packet from outbox join task using(hash)').fetchall()
        for h,line in rows:
            dest=folder/(h+'.txt')
            tmp=folder/(h+'.pending')
            if not dest.exists():
                with tmp.open('wb') as f:
                    f.write(line.encode())
                    f.flush()
                    os.fsync(f.fileno())
                try:
                    os.link(tmp,dest)
                finally:
                    tmp.unlink(missing_ok=True)
                if interrupt:
                    interrupt()
            if dest.read_bytes()!=line.encode():
                raise ValueError('conflicting published bytes')
    return len(rows)


def status(db):
    return db.execute("""select id,version,hash,coalesce(reply,'NO_RECEIPT')
        from task left join receipt using(hash) order by id""").fetchall()


if __name__=='__main__':
    action,dbpath,*args=sys.argv[1:]
    db=connect(dbpath)
    try:
        if action=='issue':
            with open(args[0],'rb') as f:
                print(issue(db,f.read(8193)))
        elif action=='accept':
            print(accept(db,sys.stdin.readline(202).rstrip('\r\n')))
        elif action=='deliver':
            print(deliver(db,args[0]))
        elif action=='status':
            print(json.dumps(status(db)))
        else:
            raise ValueError('unknown command')
    finally:
        db.close()
