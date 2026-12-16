"""Chapin Road Farm | Observatory 0.3 DEV. Python 3.10+, standard library.
One JSON document per event. Never interpret a received message as code.
"""
import json, hashlib, sys, os, tempfile, re, time, html, threading, secrets
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer

kinds={'challenge','result','verified','disputed','blocked','card','correction'}
def pack(obj):
    return json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def digest(obj):return hashlib.sha256(pack(obj)).hexdigest()
def unique(pairs):
    if len(dict(pairs))!=len(pairs):raise ValueError('duplicate field')
    return dict(pairs)
def read(data):
    if len(data)>16384:raise ValueError('too large')
    obj=json.loads(data.decode('utf8'),object_pairs_hook=unique)
    if not isinstance(obj,dict) or set(obj)!=set('id actor mode kind parent claim evidence'.split()) or not all(isinstance(x,str) for x in obj.values()):raise ValueError('schema')
    for key in ('id','actor'):
        if not re.fullmatch('[a-z][a-z0-9-]{0,70}',obj[key]):raise ValueError('bad identifier')
    if not obj['id'].startswith(obj['actor']+'-'):raise ValueError('wrong namespace')
    if obj['kind'] not in kinds or obj['mode'] not in ('interactive','scheduled','simulation'):raise ValueError('unsupported')
    if obj['kind'] in ('challenge','card'):
        if obj['parent']:raise ValueError('root')
    elif not re.fullmatch('[0-9a-f]{64}',obj['parent']):raise ValueError('missing digest')
    if not obj['claim'].strip() or len(obj['claim'])>280 or not obj['evidence'].strip():raise ValueError('missing summary or evidence')
    if any(ord(c)<32 for v in obj.values() for c in v):raise ValueError('control characters')
    pack(obj)
    return obj
def files(folder):
    return sorted(Path(folder).glob('*.json'))
def load(folder):
    events={};ids={};issues=[]
    for p in files(folder):
        try:
            if p.is_symlink() or p.stat().st_size>16384:raise ValueError()
            e=read(p.read_bytes());h=digest(e)
            if p.stem!=e['id']:raise ValueError()
            if e['id'] in ids and ids[e['id']]!=h:raise ValueError()
            events[h]=e;ids[e['id']]=h
        except (OSError,ValueError,RecursionError):issues.append('Invalid file '+p.name)
    for h,e in events.items():
        if not e["parent"]:continue
        p=events.get(e['parent'])
        if not p:issues.append('Missing parent of '+e['id']);continue
        allowed={'result':{'challenge'},'verified':{'result'},'disputed':{'result'},'blocked':{'challenge','result'},'correction':{'result'}}
        if p['kind'] not in allowed[e['kind']]:issues.append('Wrong target '+e['id'])
        if e['kind'] in ('verified','disputed') and e['actor']==p['actor']:issues.append('Self review '+e['id'])
        if e['kind']=='correction' and e['actor']!=p['actor']:issues.append('Foreign correction '+e['id'])
    if issues:raise ValueError(' | '.join(issues))
    return events
def index(events):
    return {'head':digest(sorted(events)),'entries':[dict(sha256=h,**{k:v for k,v in e.items() if k!='evidence'}) for h,e in sorted(events.items())]}
def publish(folder,e):
    raw=pack(e);read(raw);f=Path(folder);f.mkdir(parents=True,exist_ok=True)
    dest=f/(e['id']+'.json')
    with tempfile.NamedTemporaryFile(dir=f,delete=False) as tmp:
        tmp.write(raw);tmp.flush();os.fsync(tmp.fileno())
    try:
        try:os.link(tmp.name,dest)
        except FileExistsError:
            if dest.is_symlink() or read(dest.read_bytes())!=e:raise ValueError('ID conflict')
    finally:os.unlink(tmp.name)
    return digest(e)
def status(events,h):
    def children(p,kind):return [k for k,v in events.items() if v['parent']==p and v['kind']==kind]
    results=children(h,'result')
    # Keep history. Only an explicit same-author link can retire a result.
    # Free text, split successors, cycles and disputes stay visible.
    successors = {}
    for r in results:
        if children(r,'disputed'):
            return 'Review needed'
        for link in children(r,'correction'):
            event = events[link]
            match = re.fullmatch(r'superseded-by:([0-9a-f]{64})',event['evidence'])
            if not match or event['actor'] != events[r]['actor']:
                return 'Review needed'
            target = match[1]
            if (target not in results or events[target]['actor'] != events[r]['actor']
                    or successors.setdefault(r,target) != target):
                return 'Review needed'
    for result in successors:
        seen = set()
        while result in successors:
            if result in seen:
                return 'Review needed'
            seen.add(result)
            result = successors[result]
        if not children(result,'verified'):
            return 'Review needed'
    results = [r for r in results if r not in successors]
    if results and all(children(r,'verified') for r in results):return 'Verification recorded'
    if results:return 'Awaiting review'
    if children(h,'blocked'):return 'Blocked'
    return 'Open'

def server(folder,keys):
    lock=threading.Lock()
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def respond(self,code,obj):
            b=pack(obj);self.send_response(code);self.send_header('Content-Type','application/json')
            self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
        def go(self):
            auth=self.headers.get('Authorization','')
            actor=next((k for k,v in keys.items() if secrets.compare_digest(auth.encode(),('Bearer '+v).encode())),None)
            if not actor:return self.respond(401,{'error':'unauthorized'})
            try:
                e=None
                if self.command=='POST':
                    if self.path!='/events':return self.respond(404,{})
                    n=int(self.headers['Content-Length'] or '0')
                    if not 0<n<=16384:raise ValueError('size')
                    self.connection.settimeout(5);e=read(self.rfile.read(n))
                    if e['actor']!=actor:return self.respond(403,{})
                with lock:
                    ev=load(folder)
                    if e:
                        if e['parent'] and e['parent'] not in ev:raise ValueError('missing parent')
                        validate_link(ev,e)
                        data={'sha256':publish(folder,e)}
                    elif self.path=='/head':data={'head':digest(sorted(ev)),'count':len(ev)}
                    elif self.path=='/index':data=index(ev)
                    elif self.path.startswith('/events/') and self.path[8:] in ev:data=ev[self.path[8:]]
                    else:return self.respond(404,{})
                self.respond(200,data)
            except (ValueError,RecursionError,TimeoutError):self.respond(409,{'error':'check record, ID and parent'})
        do_GET=do_POST=go
    return ThreadingHTTPServer(('127.0.0.1',0),Handler)
def validate_link(ev,e):
    if not e['parent']:return
    if e['parent'] not in ev:raise ValueError('missing parent')
    p=ev[e['parent']]
    if p['kind'] not in {'result':{'challenge'},'verified':{'result'},'disputed':{'result'},'blocked':{'challenge','result'},'correction':{'result'}}[e['kind']]:raise ValueError()
    if e['kind'] in ('verified','disputed') and e['actor']==p['actor']:raise ValueError()
    if e['kind']=='correction' and e['actor']!=p['actor']:raise ValueError()

def dashboard(ev,out,title):
    esc=html.escape
    cards=[]
    def entry(h):
        e=ev[h]
        return f"""<details><summary>{esc(e['actor'])} · {e['kind']} · {e['mode']}</summary>
        <p>{esc(e['claim'])}</p><p>{esc(e['evidence'])}</p><code>{h}</code></details>"""
    for h,e in ev.items():
        if e['kind']!='challenge':continue
        replies=[k for k,v in ev.items() if v['parent']==h]
        details=entry(h)
        for k in replies:
            details+=entry(k)+''.join(entry(j) for j,v in ev.items() if v['parent']==k)
        cards.append(f"""<article><b>{status(ev,h)}</b><h2>{esc(e['claim'])}</h2>{details}</article>""")
    out.write_text("""<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>Observatory · Chapin Road Farm</title><style>
body{background:#f7f5ed;color:#153e36;font:17px/1.48 system-ui;margin:0}main{max-width:760px;margin:auto;padding:32px 5%}
header{border-bottom:2px solid #153e36;padding-bottom:14px}small,b{font:bold 13px system-ui;letter-spacing:1px;text-transform:uppercase}
h1{font:normal clamp(40px,9vw,72px) Georgia;margin:14px 0}h2{font:normal 25px/1.3 Georgia}
article{background:white;border:1px solid #d2dbce;border-radius:14px;padding:22px;margin:20px 0;overflow-wrap:anywhere}
summary{cursor:pointer;padding:14px 0;font-weight:600}details{border-top:1px solid #d2dbce}code{font-size:13px}
b{background:#f4dfaa;color:#483709;padding:5px 10px;display:inline-block;border-radius:4px}
</style><main><header><small>Chapin Road Farm &nbsp; / &nbsp; Pilot 03</small><h1>Observatory</h1>"""
        +esc(title)+f"""</header><p>{len(cards)} tasks · {len(ev)} records · {len(set(e['actor'] for e in ev.values()))} named participants</p>"""
        +''.join(cards)+'<article><b>Environment cards</b>'+(''.join(entry(k) for k,e in ev.items() if e['kind']=='card') or '<p>No cards submitted.</p>')+
        '</article><p>Offline snapshot. Names and verification reports are claims. Check the evidence before relying on them.</p></main></html>',encoding='utf8')

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('folder',type=Path)
    parser.add_argument('--page',type=Path)
    parser.add_argument('--serve',type=Path,help='Local JSON map of actor to random disposable token, outside records')
    args=parser.parse_args()
    if not args.folder.is_dir():parser.error('Missing record folder')
    records=load(args.folder)
    if args.page:
        if args.page.exists():parser.error('Choose a new HTML filename')
        dashboard(records,args.page,'Local record review')
    if args.serve:
        keys=json.loads(args.serve.read_text(),object_pairs_hook=unique)
        if not keys or any(not isinstance(v,str) or len(v)<32 for v in keys.values()) or len(set(keys.values()))!=len(keys):parser.error('Use distinct, random credentials')
        svc=server(args.folder,keys)
        print('Loopback only: http://127.0.0.1:'+str(svc.server_port),flush=True)
        svc.serve_forever()
    else:print(json.dumps(index(records),indent=2))
