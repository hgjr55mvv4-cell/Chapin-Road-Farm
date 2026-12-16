import json
import tempfile
import unittest
from pathlib import Path
from experiment import CARD, sample, catalog, parse, report, ROOT
from routes import Skill, discover, execute
from stores import Folder, Database, copy_to
from inspect_cards import compare_cards
from observatory import digest

card = dict(id='lab-1', actor='lab', kind='card', mode='simulation', parent='',
            claim='Synthetic adapter offer', evidence=CARD)
jobs = {'new': (['tip','expected'], 'screen'),
        'existing': (['tip','expected','full'], 'coverage'),
        'unrelated': (['full'], 'receipt')}


class Lab(unittest.TestCase):
    def test_migration(self):
        with tempfile.TemporaryDirectory() as root:
            a = Folder(Path(root)/'old')
            b = Database(Path(root)/'db')
            c = Folder(Path(root)/'restored')
            self.addCleanup(b.db.close)
            a.append(card)
            start = a.append(dict(card, id='lab-2',kind='challenge'))
            a.append(dict(card, id='lab-3',kind='result',parent=start))
            copy_to(a,b)
            copy_to(b,c)
            for store in (a,b,c):
                self.assertEqual(store.append(card),digest(card))
                with self.assertRaises(ValueError):
                    store.append(dict(card,claim='different'))
                self.assertEqual(len(store.events()),3)
                self.assertEqual(compare_cards({},store.events(),jobs,set(),{CARD}),
                                 compare_cards({},a.events(),jobs,set(),{CARD}))

    def test_scope_and_rollback(self):
        ev = {digest(card):card}
        def states(a,b,x,y):
            return [r['status'] for r in compare_cards(a,b,jobs,x,y)['proposals']]
        self.assertEqual(states({},ev,set(),set()),[])
        self.assertEqual(states({},ev,set(),{CARD}),['unblocked','cheaper'])
        self.assertEqual(states(ev,ev,{CARD},{CARD}),[])
        self.assertEqual(states(ev,ev,{CARD},set()),['blocked','changed'])
        stale = discover(catalog({CARD}),sample(True),'screen')
        with self.assertRaises(ValueError):
            execute(catalog(set()),sample(True),'screen',stale)

    def test_bad_inputs(self):
        for raw in (b'', b'v2 1 '+b'0'*64,b'v1 0 '+b'1'*64, sample(True)['tip']+b' '):
            with self.assertRaises(ValueError):
                parse(raw)
        s = catalog({CARD})
        d = sample(True)
        d['tip'] = d['tip'][:-1]+(b'a' if d['tip'][-1:]!=b'a' else b'b')
        self.assertEqual(execute(s,d,'screen',discover(s,d,'screen')),'hold')
        self.assertIsNone(discover(s,{'tip'},'screen'))

    def test_grounding(self):
        s = [Skill('a',('b',),'a',1,str), Skill('b',('a',),'b',1,str)]
        self.assertIsNone(discover(s,[],'b'))
        self.assertEqual(discover(s,['a'],'b'),(1,('b',)))
        with self.assertRaises(ValueError):
            discover(s+s,[],'b')
        with self.assertRaises(RuntimeError):
            discover(s,[],'b',budget=0)

    def test_replay(self):
        result = report()
        self.assertEqual(json.loads(json.dumps(result)),json.loads((ROOT/'results.json').read_text()))
        for arm in result['outcomes'].values():
            self.assertEqual(arm['composed'],arm['direct'])
            self.assertEqual(arm['composed']['correct'],64)
            self.assertEqual(arm['old'],arm['one'])
        self.assertLess(result['outcomes']['both']['composed']['witness_bytes'],
                        result['outcomes']['both']['old']['witness_bytes'])


if __name__=='__main__':
    unittest.main()
