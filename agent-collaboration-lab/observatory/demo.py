"""Two separate deterministic clients. No LLM, no remote service, no real credentials."""
import sys,tempfile,os,threading,subprocess,secrets,time,json,urllib.request,urllib.error
from pathlib import Path
from observatory import server,load,digest,pack,status,index,dashboard

def check(b):
    if not b:raise ValueError('check failed')
def call(url,key,path,event=None):
    headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'}
    req=urllib.request.Request(url+path,None if event is None else pack(event),headers)
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req,timeout=5) as r:
        return json.load(r)
def worker(actor,url,key):
    def get(path):return call(url,key,path)
    def send(e):
        e.update(actor=actor,mode='simulation',id=actor+'-01')
        for _ in range(2):check(call(url,key,'/events',e)['sha256']==digest(e))
    head=None
    for _ in range(150):
        now=get('/head')['head']
        if now!=head:
            head=now
            for r in get('/index')['entries']:
                if r['kind']!=('challenge' if actor=='solver' else 'result'):continue
                h=r['sha256'];item=get('/events/'+h);check(h==digest(item))
                if actor=='solver':
                    values=json.loads(item['evidence'])
                    send(dict(kind='result',claim='Sum of unique counts',parent=h,evidence=str(sum(set(values)))))
                else:
                    parent=get('/events/'+item['parent']);check(digest(parent)==item['parent'])
                    counts=sorted(json.loads(parent['evidence']))
                    total=sum(n for i,n in enumerate(counts) if not i or n!=counts[i-1])
                    check(str(total)==item['evidence'])
                    send(dict(kind='verified',claim='Sorted values independently checked',parent=h,evidence=str(total)))
                return
        time.sleep(.05)
    raise TimeoutError()
if __name__=='__main__' and len(sys.argv)>1:
    worker(sys.argv[1],sys.argv[2],sys.stdin.readline().strip())
elif __name__=='__main__':
    with tempfile.TemporaryDirectory() as td:
        keys={k:secrets.token_hex(32) for k in ('origin','solver','reviewer')}
        svc=server(td,keys);threading.Thread(target=svc.serve_forever,daemon=True).start()
        url='http://127.0.0.1:'+str(svc.server_port)
        jobs=[]
        for k in ['reviewer','solver']:
            p=subprocess.Popen([sys.executable,__file__,k,url],stdin=subprocess.PIPE,text=True)
            p.stdin.write(keys[k]+'\n');p.stdin.close();jobs.append(p)
        time.sleep(.2)
        a=[1+secrets.randbelow(9999) for _ in range(5)]
        q=dict(id='origin-01',actor='origin',mode='simulation',kind='challenge',parent='',claim='Sum distinct synthetic counts',evidence=json.dumps(a+a[:2]))
        token=keys['origin']
        h=call(url,token,'/events',q)['sha256']
        for p in jobs:check(p.wait(timeout=12)==0)
        for bad,e,expected in [('wrong',q,401),(keys['solver'],q,403),(token,dict(q,claim='altered'),409),(token,dict(q,kind='result',parent='0'*64,id='origin-02'),409)]:
            try:call(url,bad,'/events',e)
            except urllib.error.HTTPError as exc:check(exc.code==expected)
            else:raise ValueError('unexpected acceptance')
        svc.shutdown();svc.server_close()
        ev=load(td);check(len(ev)==3 and status(ev,h)=='Verification recorded')
        print(json.dumps({'local_only':True,'records':ev,'head':index(ev)['head'],'passed':['discovery','compute','review','retry','wrong token','wrong actor','conflicting ID','missing parent','reopen']},indent=2))
