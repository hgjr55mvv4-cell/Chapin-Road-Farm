from pathlib import Path
import tempfile
import unittest
from scoped import Fact,Edge,plan,grant
from receipts import check,record,REV,pack
from stores import Folder,Database


class Checks(unittest.TestCase):
    def test_evidence(self):
        raw=Fact('raw','A','demo','claimed')
        table=Fact('table','A','demo','observed')
        for needs in [(raw,),(),(table,table)]:
            with self.assertRaises(ValueError):
                plan([Edge('test',needs,table,1)],[raw],table,set())

    def test_substitution(self):
        raw=Fact('raw','A','demo','observed')
        table=Fact('table','A','demo','observed')
        old=Edge('use',(raw,),table,1)
        new=Edge('use',(raw,),table,2)
        self.assertEqual(plan([new],[raw],table,{grant(old)})[0],'NO_ROUTE_WITHIN_LIMIT')
        with self.assertRaises(ValueError):
            plan([old],[raw],table,{'use'})
        bad=Fact('table',' A','demo','observed')
        for inp,goal in [([bad],table),([raw],bad)]:
            with self.assertRaises(ValueError):
                plan([],inp,goal,set())

    def test_receipts(self):
        challenge=Path(__file__).with_name('challenge.json').read_bytes()
        import json
        values=set(json.loads(challenge)['values'])
        d=dict(schema='omega-reply/1',solver='fixture',challenge='omega-01',commit=REV,
               activation='simulation',method='set',sum=sum(values),count=len(values))
        raw=pack(d)
        with tempfile.TemporaryDirectory() as tmp:
            db=Database(Path(tmp)/'test.db')
            self.addCleanup(db.db.close)
            tickets=[]
            for store in [Folder(Path(tmp)/'box'),db]:
                for _ in range(2):
                    tickets.append(record(store,raw,challenge,reader='lab',channel='loopback',publisher='sim'))
                self.assertEqual(len(store.events()),2)
            self.assertEqual(len(set(tickets)),1)
        for bad in [dict(d,sum=0),dict(d,count=True),dict(d,commit='other'),dict(d,verified=True)]:
            with self.assertRaises(ValueError):
                check(pack(bad),challenge)
        with self.assertRaises(ValueError):
            check(raw,challenge+b' ')
        with self.assertRaises(ValueError):
            check(b'{"sum":0,'+raw[1:],challenge)

    def test_capsule(self):
        from capsule import inspect_capsule,compute
        import json
        raw=Path(__file__).with_name('capsule.json').read_bytes()
        edge,r=inspect_capsule(raw,'offline',set())
        _,other=inspect_capsule(raw,'alternate',set())
        self.assertNotEqual(r['edge_sha256'],other['edge_sha256'])
        self.assertEqual(r['capsule_sha256'],other['capsule_sha256'])
        self.assertIsNone(plan([edge],edge.needs,edge.gives,set())[1])
        with self.assertRaises(ValueError):
            inspect_capsule(raw,'offline',{r['capsule_sha256']})
        for changes in [dict(implementation='delegated'),dict(tests=[[[3,3],6]])]:
            with self.assertRaises(ValueError):
                inspect_capsule(pack(dict(json.loads(raw),**changes)),'offline',set())
        for data in [[True],[1000001],['3']]:
            with self.assertRaises(ValueError):
                compute(data)
