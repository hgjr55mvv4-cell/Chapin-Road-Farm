"""Small PCC-inspired demonstrator. Accept data, never user-supplied code."""
import json,hashlib
from pathlib import Path
from observatory import unique
from scoped import Fact, Edge, grant

CONTRACT=dict(name='sum-distinct@1',input='integer-list',output='integer',
              cost=1,scope='synthetic',evidence='fixture',effect='pure')


def compute(values):
    if (type(values)!=list or len(values)>1000 or
            any(type(v)!=int or abs(v)>10**6 for v in values)):
        raise ValueError('outside recipe domain')
    return sum(set(values))


def inspect_capsule(raw,surface,withdrawn):
    if len(raw)>8192:
        raise ValueError('size')
    address=hashlib.sha256(raw).hexdigest()
    if address in withdrawn:
        raise ValueError('withdrawn')
    d=json.loads(raw.decode(),object_pairs_hook=unique)
    if (type(d)!=dict or set(d)!={'contract','implementation','tests','provenance','revocation'}
            or d['contract']!=CONTRACT or type(d['contract']['cost'])!=int
            or d['implementation']!='recipe/sum-distinct-v1'
            or d['revocation']!='withdraw-by-capsule-sha256'
            or type(d['provenance'])!=str or not d['provenance'].strip()
            or type(d['tests'])!=list or not 1<=len(d['tests'])<=32):
        raise ValueError('unsupported capsule')
    for pair in d['tests']:
        if type(pair)!=list or len(pair)!=2 or type(pair[1])!=int or compute(pair[0])!=pair[1]:
            raise ValueError('failed vector')
    def fact(k):
        return Fact(k,surface,'synthetic','fixture')
    edge=Edge('sum-distinct@1/'+address,(fact('integer-list'),),fact('integer'),1)
    receipt=dict(capsule_sha256=address,passed=len(d['tests']),edge_sha256=grant(edge),
                 surface=surface,status='candidate-only')
    return edge,receipt


if __name__=='__main__':
    print(json.dumps(inspect_capsule(Path(__file__).with_name('capsule.json').read_bytes(),
                                     'offline',set())[1],indent=2))
