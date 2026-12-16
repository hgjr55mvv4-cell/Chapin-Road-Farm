"""Synthetic three-surface reporting drill. Local only. No live grants."""
from scoped import Fact, Edge, plan, grant
from collections import Counter
from tempfile import TemporaryDirectory
from pathlib import Path
from stores import Database, Folder, copy_to
import json


def fact(name, surface):
    return Fact(name,surface,'synthetic-report','fixture')


def action(name,src,dst,cost):
    return Edge(name,(src,),dst,cost,'transfer' if src.surface!=dst.surface else 'pure')


csv,scan,pdf,table=[fact(k,'A') for k in ('csv','scan','pdf','table')]
received,summary=fact('table','B'),fact('summary','B')
draft,verified=fact('summary','C'),fact('checked','C')
catalog=[action('read',csv,table,4),action('ocr',scan,csv,15),
         action('extract',pdf,table,3),action('vision',scan,table,2),
         action('ab',table,received,2),action('summarize',received,summary,3),
         action('bc',summary,draft,2),action('check',draft,verified,2)]
base={'read','ocr','ab','summarize','bc','check'}
plus=base|{'extract'}
changes=[base,plus,plus|{'vision'},plus,plus-{'ab'},plus]


pins={e.name:grant(e) for e in catalog}

def direct(source,allowed):
    # One shared, hand-written dispatch rule. Same permitted catalog each time.
    if not {'ab','summarize','bc','check'}<=allowed:
        return None
    if source==scan and 'vision' in allowed:
        return 11
    if source==scan and {'ocr','read'}<=allowed:
        return 28
    if source==csv and 'read' in allowed:
        return 13
    if source==pdf and 'extract' in allowed:
        return 12
    return None


def run():
    stats=[]
    with TemporaryDirectory() as d:
        folder=Folder(Path(d)/'out')
        db=Database(Path(d)/'events.db')
        for tick,allowed in enumerate(changes):
            states=Counter()
            for source in (csv,scan,pdf):
                state,cost,path=plan(catalog,[source],verified,{pins[n] for n in allowed})
                if state=='UNKNOWN' or cost!=direct(source,allowed):
                    raise ValueError('comparison mismatch')
                states[source.kind]=cost
                # One event per distinct snapshot and input class. Retry identical bytes.
                event=dict(actor='sim',id=f'sim-{tick}-{source.kind}',kind='card',
                           claim='Synthetic report planning only',mode='simulation',parent='',
                           evidence=json.dumps([state,cost,path],separators=(',',':')))
                for _ in range(2):
                    db.append(event)
            stats.append(dict(states))
        copy_to(db,folder)
        db.db.close()
        if len(folder.events())!=18:
            raise ValueError('retry mismatch')
    return stats


if __name__=='__main__':
    print(json.dumps(run(),indent=2))
