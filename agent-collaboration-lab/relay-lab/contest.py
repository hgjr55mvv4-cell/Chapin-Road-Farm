"""Local trial. No downloaded code. Fresh process boundaries and real exits."""
import json, random, subprocess, tempfile, sys, os
from pathlib import Path
from relay import connect, issue, accept, deliver, status, request, direct

ROOT=Path(__file__).resolve().parent


def check(value):
    if not value:
        raise ValueError('unexpected outcome')


def encode(task):
    return json.dumps(task,sort_keys=True,separators=(',',':')).encode()


def generate(seed):
    rng=random.Random(seed)
    for i in range(30):
        rows=[]
        correct=0
        for lot in 'ABCDE'[:rng.randint(2,5)]:
            grams=rng.randint(0,5000)
            correct+=grams
            rows.extend([[lot,1,grams+1],[lot,2,grams],[lot,2,grams]])
            if i%3==1:
                rows.append([lot,1,grams+2])
        if i%3==2:
            rows.append([lot,2,grams+3])
        rng.shuffle(rows)
        yield dict(id='batch-'+str(i),version=2,rows=rows),(
            'REVIEW -' if i%3==2 else 'OK '+str(correct))


def reject(fn):
    try:
        fn()
    except ValueError:
        return
    raise ValueError('expected rejection')


def worker(file):
    return subprocess.check_output(['node',ROOT/'worker.mjs',file],timeout=5,text=True).strip()


def trial(seed,root):
    path=root/'state.db'
    out=root/'out'
    file=root/'task.json'
    db=connect(path)
    counts=dict(tasks=0,correct=0,direct_correct=0,review=0,retries=0,precommit_exit=0,
                postpublication_exit=0,stale_rejected=0,incorrect_rejected=0,missing=0)
    for i,(task,want) in enumerate(generate(seed)):
        raw=encode(task)
        counts['tasks']+=1
        counts['direct_correct']+=direct(request(raw))==want
        old=encode(dict(task,version=1,rows=[['A',1,999999]]))
        old_hash=issue(db,old)
        h=issue(db,raw)
        check(issue(db,raw)==h)
        reject(lambda:issue(db,old))
        reject(lambda:accept(db,'OBS1 '+task['id']+' '+old_hash+' OK 999999'))
        counts['stale_rejected']+=1
        reject(lambda:accept(db,'OBS1 '+task['id']+' '+h+' OK 888888'))
        counts['incorrect_rejected']+=1
        check((task['id'],2,h,'NO_RECEIPT') in status(db))
        counts['missing']+=1
        file.write_bytes(raw)
        line=worker(file)
        with (root/"plain").open("a") as plain:
            plain.write(line+chr(10))
        check(line=='OBS1 '+task['id']+' '+h+' '+want)
        counts['review']+=want.startswith('REVIEW')
        counts['correct']+=1
        if i%2==0:
            code=subprocess.run([sys.executable,'-B',__file__,'stop-before',path,line],timeout=5)
            check(code.returncode==37)
            check((task['id'],2,h,'NO_RECEIPT') in status(db))
            counts['precommit_exit']+=1
        check(accept(db,line)=='ACCEPTED')
        db.close()
        db=connect(path)
        check(accept(db,line)=='DUPLICATE')
        counts['retries']+=1
        with (root/"plain").open("a") as plain:
            plain.write(line+chr(10))
        if i%2:
            code=subprocess.run([sys.executable,'-B',__file__,'stop-after',path,out],timeout=5)
            check(code.returncode==37)
            counts['postpublication_exit']+=1
        check(deliver(db,out)==i+1)
        check((out/(h+'.txt')).read_text()=='CHECKED '+line)
    lines=(root/"plain").read_text().splitlines()
    counts["append_duplicates"]=len(lines)-len(set(lines))
    check(counts["append_duplicates"]==30)
    counts['unique_files']=len(list(out.glob('*.txt')))
    counts['receipts']=db.execute('select count(*) from receipt').fetchone()[0]
    check(counts['unique_files']==counts['receipts']==30)
    # Restore a missing file and detect conflicting contents without overwriting.
    item=out/(h+'.txt')
    original=item.read_bytes()
    item.unlink()
    deliver(db,out)
    check(item.read_bytes()==original)
    item.write_bytes(b'changed')
    reject(lambda:deliver(db,out))
    check(item.read_bytes()==b'changed')
    counts['restored']=counts['conflict_detected']=1
    db.close()
    return counts


if __name__=='__main__':
    if sys.argv[1] in ('stop-before','stop-after'):
        handler=accept if sys.argv[1]=='stop-before' else deliver
        handler(connect(sys.argv[2]),sys.argv[3],lambda:os._exit(37))
    else:
        with tempfile.TemporaryDirectory() as tmp:
            print(json.dumps(trial(int(sys.argv[1],16),Path(tmp)),sort_keys=True,indent=2))
