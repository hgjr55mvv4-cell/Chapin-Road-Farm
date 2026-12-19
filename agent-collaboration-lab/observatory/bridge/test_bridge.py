import http.client,json,unittest,tempfile,threading,subprocess,sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from ledger import (Ledger, demo, calculate, answer, validate, digest, task, packet,
                    summary, read, scan, put, unpack, encode, parse)
from audit import compare
from drill import run,HERE,node
from relay import listener
from build import build

class Bridge(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.path=self.root/'journal.db'
        self.db=Ledger(self.path)
        self.addCleanup(self.db.close)
        self.base=demo()
        self.first=self.base[0]
        self.rev=task(self.first['name'],'distinct',[1,2],digest(self.first))
        self.old=self.base+[answer(self.first,'a')]
        self.active=self.old+[self.rev,answer(self.rev,'b')]
        self.db.merge(packet(self.base))

    def test_cold_replay(self):
        self.assertEqual(run(self.root)['retry'],'quiet')

    def test_builder(self):
        self.assertEqual((HERE/'Observatory.html').read_text(),build())
        self.assertEqual(read(HERE/'starter.obs'),packet(self.base))

    def test_duplicate_and_retry(self):
        self.assertEqual(self.db.merge(packet(self.base)),0)
        self.assertEqual(self.db.run('alice'),3)
        self.assertEqual(self.db.run('alice'),0)

    def test_late_arrival(self):
        self.db.merge(packet(self.active))
        self.db.merge(packet(self.old))
        self.assertEqual(validate(self.db.snapshot())[1][self.first['name']],digest(self.rev))

    def test_wrong_answer_preserved(self):
        bad=dict(answer(self.first,'b'),value=-1)
        events=self.old+[bad]
        self.assertEqual(summary(events)['tasks'][1]['status'],'review')

    def test_measure_loss(self):
        self.assertEqual(compare(self.active,self.active)['verdict'],'MATCH')
        r=compare(self.active,self.old)
        self.assertEqual((len(r['missing_events']),r['lost_task_versions'],len(r['lost_result_bindings'])),(2,1,1))
        self.assertEqual(r['older_heads'],['harvest-count'])
        r=compare(self.old,self.base+[dict(self.old[-1],value=0)])
        self.assertEqual((len(r['lost_result_bindings']),r['added_replies']),(1,1))

    def test_no_stale_cas(self):
        root=summary(self.base)['root']
        self.db.merge(packet(self.old),root)
        with self.assertRaisesRegex(ValueError,'stale view'):
            self.db.merge(packet(self.active),root)

    def test_quarantine(self):
        self.db.merge(packet(self.active))
        conflict=dict(self.rev,data=[99])
        for rows in [[self.first,conflict,task('other','distinct',[3])],
                     [self.first,dict(self.old[-1],value=0)],
                     [dict(self.first,data=[8])]]:
            with self.assertRaises(ValueError):self.db.merge(packet(rows))
        self.assertEqual(len(self.db.snapshot()),len(self.active))

    def test_bad_packets(self):
        raw=packet(self.base)
        for bad in [raw+b' ',raw[:-1],raw.replace(b'15,',b'17,'),
                    b'{"schema":"observatory/5",'+raw[1:],b'{"events":[]}',b'x'*2000001]:
            with self.assertRaises(ValueError):unpack(bad)

    def test_bad_links(self):
        for rows in [[self.rev],[self.old[-1]],[self.first,dict(self.rev,name='wrong')],
                     [self.first,self.first]]:
            with self.assertRaises(ValueError):packet(rows)

    def test_domains(self):
        for recipe,values in [('mass',[[2,'s']]),('mass',[[True,'kg']]),('mass',[[-1,'g']]),
                              ('distinct',[False]),('distinct',[1000001]),('dependency',[[4,0]]),
                              ('run',[[1,2]]),('distinct',[1]*129)]:
            with self.assertRaises(ValueError):calculate(recipe,values)

    def test_damaged_storage(self):
        with self.db.db:self.db.db.execute('DELETE FROM journal WHERE h=?',(digest(self.first),))
        with self.assertRaisesRegex(ValueError,'incomplete'):self.db.snapshot()

    def test_concurrent_writers(self):
        def write(i):
            with closing(Ledger(self.path)) as db:
                return db.merge(packet(self.base+[answer(self.first,'actor-'+str(i%4))]))
        with ThreadPoolExecutor(8) as pool:
            self.assertEqual(sum(pool.map(write,range(32))),4)
        self.assertEqual(len(self.db.snapshot()),7)

    def test_file_recovery(self):
        put(self.root/'bad.obs',b'truncated')
        put(self.root/'ok.obs',packet(self.old))
        with self.assertRaises(ValueError):put(self.root/'ok.obs',packet(self.base))
        self.assertEqual([x[1] for x in scan(self.db,self.root)],['review','added'])
        self.assertEqual([x[1] for x in scan(self.db,self.root)],['review','duplicate'])

    def test_transport(self):
        key='x'*40
        with listener(self.path,key) as server:
            th=threading.Thread(target=server.serve_forever,daemon=True)
            th.start()
            def request(method,headers=None):
                conn=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=4)
                try:
                    conn.request(method,'/packet',body=packet(self.old) if method=='POST' else None,headers=headers or {})
                    r=conn.getresponse()
                    return r.status,r.read()
                finally:conn.close()
            try:
                auth={'Authorization':'Bearer '+key}
                self.assertEqual(request('GET')[0],403)
                self.assertEqual(request('GET',dict(auth,Origin='null'))[0],403)
                self.assertEqual(request('POST',auth)[0],428)
                headers={**auth,'If-Match':'"'+summary(self.base)['root']+'"'}
                self.assertEqual(request('POST',headers)[0],200)
                self.assertEqual(request('POST',headers)[0],412)
                self.assertEqual(request('GET',auth)[1],packet(self.old))
            finally:server.shutdown();th.join()

    def test_js_equivalence(self):
        import random
        rng=random.Random(9147)
        tasks=[]
        for i in range(100):
            tasks.append(task('t-'+str(i),'distinct',[rng.randint(-10,10) for j in range(30)]))
            tasks.append(task('m-'+str(i),'mass',[[rng.randint(0,4000),rng.choice(['g','kg'])] for j in range(6)]))
            tasks.append(task('d-'+str(i),'dependency',[[rng.randrange(j),rng.randrange(j)] for j in range(4,20)]))
        put(self.root/'in'/'batch.obs',packet(tasks))
        node('worker.mjs',self.root/'in',self.root/'out')
        raw=read(next((self.root/'out').glob('*.obs')))
        self.assertEqual(raw,packet(tasks+[answer(t,'node') for t in tasks]))

if __name__=='__main__':unittest.main()
