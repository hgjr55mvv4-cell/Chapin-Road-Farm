"""Single-writer adapters for one local, synthetic workspace."""
from pathlib import Path
import sqlite3
import observatory as o


class Folder:
    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(exist_ok=True)

    def events(self):
        return o.load(self.root)

    def append(self, event):
        o.read(o.pack(event))
        o.validate_link(self.events(), event)
        return o.publish(self.root, event)


class Database:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.execute('create table if not exists events(id text primary key, raw blob)')

    def events(self):
        rows = {}
        for ident, raw in self.db.execute('select id, raw from events'):
            event = o.read(raw)
            if event['id'] != ident:
                raise ValueError('wrong ID')
            rows[o.digest(event)] = event
        for event in rows.values():
            o.validate_link(rows, event)
        return rows

    def append(self, event):
        raw = o.pack(event)
        o.read(raw)
        o.validate_link(self.events(), event)
        with self.db:
            self.db.execute('insert or ignore into events values (?,?)', (event['id'], raw))
            if o.digest(event) not in self.events():
                raise ValueError('ID conflict')
        return o.digest(event)


def copy_to(source, target):
    """Use an empty staging destination. Keep the original until readback agrees."""
    rows = source.events()
    pending = dict(rows)
    while pending:
        ready = [h for h, e in pending.items() if e['parent'] not in pending]
        if not ready:
            raise ValueError('cycle')
        for h in ready:
            target.append(pending.pop(h))
    if target.events() != rows:
        raise ValueError('migration mismatch')
