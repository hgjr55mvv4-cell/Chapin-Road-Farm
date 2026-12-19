"""Check an untrusted reply to the synthetic pilot against a local source file."""
from ledger import read, unpack, digest, calculate, require, validate, packet
import json,sys
from pathlib import Path


def check(request,reply):
    src=unpack(request)
    rows=unpack(reply)
    a,heads=validate(src)
    b,current=validate(rows)
    require(heads==current and a.keys()<=b.keys(),'changed request or incomplete history')
    require(len(heads)>0 and all(e['kind']=='task' for e in src),'pilot must start with tasks only')
    results=[e for e in rows if e['kind']=='result']
    require(len({e['actor'] for e in results})==1 and len(results)==len(heads)
            and {e['task'] for e in results}==set(heads.values()),'one complete answer set required')
    for r in results:
        t=a[r['task']]
        require(r['value']==calculate(t['recipe'],t['data']),'wrong answer')
    return dict(arithmetic='matched',tasks=len(heads),label=results[0]['actor'],
                root=json.loads(reply)['root'],identity='unverified',
                independent_activation='unknown',publication='unknown')


if __name__=='__main__':
    print(json.dumps(check(read(Path(__file__).with_name('pilot.obs')),read(sys.argv[1])),indent=2))
