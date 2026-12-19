"""End-to-end drill. Uses disposable synthetic data, no account or internet."""
import json, tempfile, subprocess, threading, sys
from contextlib import closing
from pathlib import Path
from ledger import Ledger, demo, task, packet, digest, summary, put, scan, require, unpack
from relay import listener
import secrets

HERE=Path(__file__).resolve().parent
def node(*args):
    return subprocess.run(['node',*args],cwd=HERE,capture_output=True,check=True,text=True,timeout=20).stdout.strip()


def run(root):
    a,b=root/'origin',root/'restored'
    out,back=root/'out',root/'back'
    requests=demo()
    with closing(Ledger(a)) as db:
        db.merge(packet(requests))
        put(out/'one.obs',packet(db.snapshot()))
    first=node('worker.mjs',out,back)
    again=node('worker.mjs',out,back)
    require(json.loads(first)['saved']==1 and json.loads(again)['duplicates']==1,'non-idempotent')
    with closing(Ledger(a)) as db:
        scan(db,back)
        old=db.snapshot()
        require(all(t['status']=='matched' for t in summary(old)['tasks']),'review')
        revised=task('crate-weight','mass',[[15,'kg'],[20,'g']],digest(requests[1]))
        db.merge(packet(old+[revised]))
        scan(db,back)
        before=summary(db.snapshot())
        require([x['name'] for x in before['tasks'] if x['status']=='open']==['crate-weight'],'stale reply')
        put(root/'restore.obs',packet(db.snapshot()))
    # Cold import in a separate interpreter. Original database is unavailable to the worker.
    subprocess.run([sys.executable,'-B',str(HERE/'ledger.py'),'--db',str(b),'import',str(root/'restore.obs')],
                   check=True,capture_output=True,timeout=15)
    secret=secrets.token_hex(32)
    with listener(b,secret) as server:
        config=root/'session'
        put(config,json.dumps({'port':server.server_port,'secret':secret}).encode())
        t=threading.Thread(target=server.serve_forever,daemon=True)
        t.start()
        try:
            reply=node('sync.mjs',config,'node')
            quiet=node('sync.mjs',config,'node')
        finally:
            server.shutdown()
            t.join()
            config.unlink(missing_ok=True)
    with closing(Ledger(b)) as db:
        final=db.snapshot()
        report=summary(final)
        require(reply=='RECORDED 1 '+report['root'] and quiet=='QUIET '+report['root'],'sync')
        require(len(final)==8 and all(x['status']=='matched' for x in report['tasks']),'final')
        put(root/'final.obs',packet(final))
    with closing(Ledger(a)) as db:
        require(summary(db.snapshot())==before,'original changed')
    return dict(initial_matches=3,duplicate_files_suppressed=1,active_tasks_after_correction=3,
                tasks_reopened=1,reply_count_after_restore=1,retry='quiet',rollback_source='intact',
                final_events=len(final),root=report['root'],independent_provider='UNTESTED')


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        print(json.dumps(run(Path(tmp)),indent=2))
