"""Plain-text and JSON adapters for the closed synthetic protocol. No external I/O.
A prompt hash binds the question to the context, never to an authenticated person.
"""
from dispatch import plan,key
import json
from pathlib import Path
from copy import deepcopy
from itertools import product

def encode(d,mode):
    if mode=='json':return json.dumps(d,sort_keys=True)
    if mode!='text':raise ValueError()
    return '\n'.join(k+' = '+v for k,v in sorted(d.items()))
def decode(s,mode):
    def fields(rows):
        d={}
        for k,v in rows:
            if k in d or not isinstance(v,str) or '\n' in v or '\r' in v:raise ValueError('bad field')
            d[k]=v
        return d
    if mode=='json':return json.loads(s,object_pairs_hook=fields)
    if mode!='text':raise ValueError()
    return fields(line.split(' = ',1) for line in s.splitlines())
def question(case,prior,session):
    r=plan(case,prior)
    if r['state']!='ASK':return r
    if r['possible_answers']!=['no','yes']:raise ValueError('binary adapter only')
    return dict(state='ASK',to=r['recipient'],ask=r['question'],prompt=r['prompt'],options='yes | no | unknown',
                ticket=key([session,r]),case=r['case'],context=r['observations'])
def accept(case,prior,session,actor,response):
    q=question(case,prior,session)
    if q['state']!='ASK' or set(response)!={'ticket','answer','evidence'} or q['to']!=actor or response['ticket']!=q['ticket']:raise ValueError('unmatched response')
    answer=response['answer']
    if answer not in ('yes','no','unknown') or not response['evidence'].strip():raise ValueError('bad answer')
    c=deepcopy(case);o=dict(prior)
    if answer=='unknown':c['questions'][q['ask']]['ready']=False
    else:o[q['ask']]=answer
    return c,o
def run():
    base=Path(__file__).parent
    c=json.loads((base/'branch-case.json').read_text())
    traces=[];count=0
    for w in c['worlds']:
        for outbound,inbound in product(('text','json'),repeat=2):
            session=w['id']+'-'+outbound+'-'+inbound
            curr,obs=c,{};log=[]
            while True:
                q=question(curr,obs,session)
                if q['state']!='ASK':break
                msg=encode(q,outbound);got=decode(msg,outbound)
                if got!=q:raise ValueError('question changed')
                response=dict(ticket=got['ticket'],answer=w['facts'][got['ask']],evidence=w['id']+' fixture')
                wire=encode(response,inbound)
                curr,obs=accept(curr,obs,session,q['to'],decode(wire,inbound))
                log.append([msg,wire])
            if q.get('decision')!=w['decision']:raise ValueError('decision changed')
            count+=1
            if w['id'] in ('w00','w31') and outbound=='text' and inbound=='json':traces.append([log,q])
    q=question(c,{},'test')
    ok=dict(ticket=q['ticket'],answer='yes',evidence='synthetic example')
    def refuse(fn):
        try:fn()
        except ValueError:return
        raise ValueError('unexpected acceptance')
    refuse(lambda:accept(c,{},'another-run',q['to'],ok))
    refuse(lambda:accept(c,{},'test','wrong-role',ok))
    refuse(lambda:accept(c,{},'test',q['to'],dict(ok,evidence='')))
    refuse(lambda:accept(c,{},'test',q['to'],dict(ok,answer='maybe')))
    refuse(lambda:decode('answer = no\nanswer = yes','text'))
    refuse(lambda:decode('{"answer":"yes","answer":"no"}','json'))
    curr,obs=accept(c,{},'test',q['to'],ok)
    refuse(lambda:accept(curr,obs,'test',q['to'],ok))
    curr,obs=accept(c,{},'test',q['to'],dict(ok,answer='unknown'))
    if obs or curr['questions'][q['ask']]['ready']:raise ValueError('unknown treated as an answer')
    print(json.dumps(dict(round_trips=count,refusals=7,unknown_preserved=True,examples=traces),indent=2))
if __name__=='__main__':run()
