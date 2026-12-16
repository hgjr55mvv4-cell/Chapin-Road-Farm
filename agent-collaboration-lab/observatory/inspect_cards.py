"""Read-only comparison of two local snapshots. Never import a submitted skill."""
import json
import sys
from pathlib import Path
from experiment import catalog, offers
from routes import changes
from stores import Folder
from observatory import index


def compare_cards(old, new, jobs, allowed_before, allowed_now):
    before = catalog(offers(old, allowed_before))
    after = catalog(offers(new, allowed_now))
    return dict(schema='observatory-review/1', baseline=index(old)['head'],
                candidate=index(new)['head'], disposition='DEV_ONLY',
                proposals=list(changes(before, after, jobs)))


if __name__=='__main__':
    a,b,config = map(Path,sys.argv[1:])
    if not a.is_dir() or not b.is_dir():
        raise ValueError('missing snapshot')
    cfg = json.loads(config.read_text())
    print(json.dumps(compare_cards(Folder(a).events(), Folder(b).events(), cfg['jobs'],
                                   set(cfg['before']), set(cfg['after'])), indent=2))
