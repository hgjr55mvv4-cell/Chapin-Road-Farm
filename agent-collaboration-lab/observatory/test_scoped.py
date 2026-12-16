import itertools
import random
import unittest
from scoped import Fact, Edge, plan, compare, grant


def f(kind,surface='A',scope='demo',evidence='observed'):
    return Fact(kind,surface,scope,evidence)


def allowed(edges):
    return {grant(e) for e in edges}


class Routing(unittest.TestCase):
    def test_handoff(self):
        p=Edge('parse',(f('raw'),),f('table'),1)
        t=Edge('send',(p.gives,),f('table','B'),2,'transfer')
        v=Edge('check',(t.gives,),f('checked','B'),1)
        c=[p,t,v]
        args=(c,p.needs,v.gives)
        self.assertEqual(plan(*args,allowed(c)),('FOUND',4,('parse','send','check')))
        for revoked in allowed(c):
            self.assertIsNone(plan(*args,allowed(c)-{revoked})[1])
        for wrong in [f('raw','B'),f('raw',scope='elsewhere'),f('raw',evidence='claimed')]:
            self.assertIsNone(plan(c,[wrong],v.gives,allowed(c))[1])
        for bad in [Edge('bad',p.needs,t.gives,1), Edge('use',p.needs,p.gives,1,'consume'),
                    Edge('bad',t.needs,f('table','B',scope='elsewhere'),1,'transfer')]:
            with self.assertRaises(ValueError):
                plan([bad],p.needs,v.gives,set())

    def test_dense(self):
        for last in (6,7,9):
            c=[Edge('direct',(f('x'),),f('g'),8)]
            for i in range(12):
                mid=f(str(i))
                c.extend([Edge('m'+str(i),(f('x'),),mid,1),Edge('finish'+str(i),(mid,),f('g'),last)])
            self.assertEqual(plan(c,[f('x')],f('g'),allowed(c))[1],min(8,1+last))
            self.assertEqual(plan(c,[f('x')],f('g'),allowed(c),budget=0)[0],'UNKNOWN')

    def test_alternative_and_loss(self):
        direct=Edge('old',(f('x'),),f('g'),9)
        new=Edge('new',(f('x'),),f('g'),3)
        c=[direct,new]
        changes=list(compare((c,allowed(c)),(c,{grant(direct)}),{'job':([f('x')],f('g')),'same':([],f('y'))}))
        self.assertEqual(changes,[('job',('FOUND',3,('new',)),('FOUND',9,('old',)))])

    def test_exhaustive(self):
        rng=random.Random(740213)
        facts=[f(k,evidence='fixture') for k in 'abcdef']
        for _ in range(400):
            c=[Edge(str(i),tuple(rng.sample(facts,rng.randrange(3))),rng.choice(facts),rng.randint(1,4))
               for i in range(rng.randint(1,7))]
            given=set(rng.sample(facts,rng.randrange(4)))
            goal=rng.choice(facts)
            for limit in (0,1,2,4):
                want=None
                for size in range(limit+1):
                    for path in itertools.permutations(c,size):
                        have=set(given)
                        for e in path:
                            if not have.issuperset(e.needs) or e.gives in have:
                                break
                            have.add(e.gives)
                        else:
                            if goal in have:
                                ans=sum(e.cost for e in path),tuple(e.name for e in path)
                                if want is None or ans<want:
                                    want=ans
                answer=plan(c,given,goal,allowed(c),limit=limit)
                self.assertEqual(answer,('FOUND',*want) if want else ('NO_ROUTE_WITHIN_LIMIT',None,()))

    def test_shared_bridge(self):
        from scoped import opportunities
        c=[Edge(k,(f('x','B'),),f(k,'B'),1) for k in 'uv']
        c.append(Edge('join',tuple(e.gives for e in c),f('g','B'),1))
        bridge=Edge('relay',(f('x'),),f('x','B'),1,'transfer')
        jobs={'both':([f('x')],f('g','B'))}
        rows=opportunities(c,allowed(c),jobs,[bridge])
        self.assertEqual(rows[0]['opened'],['both'])
        self.assertIsNone(plan(c,*jobs['both'],allowed(c))[1])

    def test_shared_cost(self):
        from scoped import opportunities
        c=[Edge('shared',(f('x'),),f('p'),5),
           Edge('a',(f('p'),),f('a'),1),Edge('b',(f('p'),),f('b'),1),
           Edge('join',(f('a'),f('b')),f('g'),1)]
        jobs={'job':([f('x')],f('g'))}
        rows=opportunities(c,allowed(c),jobs,[Edge('shortcut',(f('x'),),f('g'),9)])
        self.assertEqual(rows[0]['savings'],0)
        self.assertEqual(plan(c,*jobs['job'],allowed(c))[1],8)

    def test_shadow(self):
        import shadow, json
        from pathlib import Path
        self.assertEqual(shadow.run(),json.loads(Path(__file__).with_name('shadow.json').read_text()))
