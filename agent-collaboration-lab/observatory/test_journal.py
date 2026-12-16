import sqlite3
import tempfile
import unittest
from pathlib import Path
import observatory as o
from stores import Folder, Database


def event(i,kind='result',parent='',actor='lab',evidence='example'):
    return dict(id=actor+'-'+str(i),actor=actor,kind=kind,mode='simulation',
                parent=parent,claim='Synthetic observation',evidence=evidence)


class Journal(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.path = Path(d.name)/'lab.db'
        self.db = Database(self.path)
        self.addCleanup(self.db.db.close)
        self.folder = Folder(Path(d.name)/'files')

    def test_missing(self):
        for store in (self.db,self.folder):
            with self.assertRaisesRegex(ValueError,'missing parent'):
                store.append(event(1,parent='0'*64))
            self.assertFalse(store.events())

    def test_cache(self):
        calls = []
        self.db.db.set_trace_callback(calls.append)
        for i in range(100):
            self.db.append(event(i,'card'))
        self.assertEqual(calls.count('select id, raw from events'),1)
        with sqlite3.connect(self.path) as conn:
            conn.execute('delete from events where id=?',('lab-0',))
        conn.close()
        self.db.append(event(101,'card'))
        self.assertEqual(calls.count('select id, raw from events'),2)
        self.assertEqual(len(self.db.events()),100)

    def test_removed_parent(self):
        record = event(1,'challenge')
        h = self.db.append(record)
        record['kind'] = 'card'
        self.db.append(event(2,parent=h))
        with sqlite3.connect(self.path) as conn:
            conn.execute('delete from events')
        conn.close()
        with self.assertRaisesRegex(ValueError,'missing parent'):
            self.db.append(event(3,parent=h))

    def test_resolution(self):
        for store in (self.db,self.folder):
            h = store.append(event(1,'challenge'))
            first = store.append(event(2,parent=h))
            second = store.append(event(3,parent=h))
            store.append(event(4,'correction',first,evidence='superseded-by:'+second))
            self.assertEqual(o.status(store.events(),h),'Review needed')
            store.append(event(5,'verified',second,'reviewer'))
            self.assertEqual(o.status(store.events(),h),'Verification recorded')
            self.assertEqual(len(store.events()),5)
            store.append(event(6,'disputed',second,'peer'))
            self.assertEqual(o.status(store.events(),h),'Review needed')

    def test_invalid_resolution(self):
        for case in ('wrong-author','other-job','ambiguous','cycle','prose','missing'):
            rows = {}
            def add(e):
                h = o.digest(e)
                rows[h] = e
                return h
            h = add(event(1,'challenge'))
            first = add(event(2,parent=h))
            dest = add(event(3,'challenge')) if case=='other-job' else h
            actor = 'peer' if case=='wrong-author' else 'lab'
            second = add(event(4,parent=dest,actor=actor))
            add(event(5,'verified',second,'reviewer'))
            link = 'superseded-by:'
            target = '0'*64 if case=='missing' else second
            add(event(6,'correction',first,evidence='see next' if case=='prose' else link+target))
            if case=='cycle':
                add(event(7,'correction',second,evidence=link+first))
            if case=='ambiguous':
                other = add(event(8,parent=h))
                add(event(9,'verified',other,'reviewer'))
                add(event(10,'correction',first,evidence=link+other))
            self.assertEqual(o.status(rows,h),'Review needed',case)
