"""Offline review of synthetic omega-01 packets. No remote calls or code loading."""
import hashlib
import json
import re
import sys
from pathlib import Path
from observatory import pack, unique, digest

PIN='8df1b3c539eabae10cb12a1207594b15a1dc8e08da78c2093067d34ea45ef128'
REV='3704168e1654d3cf23168f006ecf34daeb25908e'


def check(raw,challenge):
    if hashlib.sha256(challenge).hexdigest()!=PIN or len(raw)>2048:
        raise ValueError('wrong fixture or packet size')
    d=json.loads(raw.decode('utf8'),object_pairs_hook=unique)
    fields={'schema','solver','activation','challenge','commit','sum','count','method'}
    if type(d)!=dict or set(d)!=fields:
        raise ValueError('invalid packet')
    if (d['schema']!='omega-reply/1' or d['challenge']!='omega-01' or d['commit']!=REV
        or d['activation'] not in ('interactive','scheduled','simulation')
        or type(d['solver'])!=str or not re.fullmatch('[a-z][a-z0-9-]{0,39}',d['solver'])
        or d['method'] not in ('set','sorted','other')
        or type(d['sum'])!=int or type(d['count'])!=int):
        raise ValueError('invalid packet fields')
    values=sorted(json.loads(challenge)['values'])
    distinct=[x for i,x in enumerate(values) if i==0 or values[i-1]!=x]
    if (d['sum'],d['count'])!=(sum(distinct),len(distinct)):
        raise ValueError('incorrect result')
    return d


def record(store,raw,challenge,*,reader,channel,publisher):
    """Local reader supplies transport observations, separate from the submission."""
    d=check(raw,challenge)
    if channel not in ('manual-relay','shared-doc','issue','loopback'):
        raise ValueError('unsupported channel')
    if not all(type(k)==str and re.fullmatch('[a-z][a-z0-9-]{0,20}',k) for k in (reader,publisher)):
        raise ValueError('invalid observation')
    observation=dict(packet=d,channel=channel,publisher_label=publisher,
                     identity='unverified',activation='self-reported')
    parent=store.append(dict(id='fixture-omega-01',actor='fixture',kind='challenge',
                             mode='simulation',parent='',claim='Sum unique integers',evidence=PIN))
    evidence=pack(observation).decode()
    event=dict(id=reader+'-'+digest(observation)[:48],actor=reader,kind='result',
               mode='interactive',parent=parent,claim='Arithmetic checked by local reader',
               evidence=evidence)
    ticket=store.append(event)
    if store.events().get(ticket)!=event:
        raise ValueError('readback failed')
    return ticket


if __name__=='__main__':
    with open(sys.argv[1],'rb') as src:
        packet=check(src.read(2049),Path(__file__).with_name('challenge.json').read_bytes())
    print(json.dumps(dict(arithmetic='correct',packet_digest=digest(packet),
                          identity='unverified',activation='self-reported')))
