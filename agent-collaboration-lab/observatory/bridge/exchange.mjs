// Observatory 0.5. Browser and Node share a data-only codec.
// Integers and identifiers only. Canonical byte comparison rejects duplicate keys.
const limit = 2_000_000;
const schema = 'observatory/5';
function ensure(ok, message) { if (!ok) throw Error(message); }
export function canonical(x) {
  if (Array.isArray(x)) return '['+x.map(canonical).join(',')+']';
  if (x && typeof x === 'object')
    return '{'+Object.keys(x).sort().map(k=>JSON.stringify(k)+':'+canonical(x[k])).join(',')+'}';
  return JSON.stringify(x);
}
export async function sha(x) {
  const bytes = new TextEncoder().encode(canonical(x));
  const out = await crypto.subtle.digest('SHA-256', bytes);
  return Array.from(new Uint8Array(out), n=>n.toString(16).padStart(2,'0')).join('');
}
function keys(x,s) {
  ensure(x && typeof x==='object' && !Array.isArray(x) &&
    Object.keys(x).sort().join(' ')===s,'Wrong record fields');
}
function int(x,lo,hi) {
  ensure(Number.isSafeInteger(x) && x>=lo && x<=hi,'Integer outside range');
  return x;
}
function label(x) { ensure(typeof x==='string' && /^[a-z][a-z0-9-]{0,39}$/.test(x),'Use a short lowercase ID'); }
function hash(x) { ensure(typeof x==='string' && /^[a-f0-9]{64}$/.test(x),'Bad link'); }
export function solve({recipe,data}) {
  ensure(Array.isArray(data) && data.length>0 && data.length<=128,'Use 1–128 inputs');
  if (recipe==='distinct') {
    const nums=data.map(x=>int(x,-1e6,1e6)).sort((a,b)=>a-b);
    return nums.reduce((v,n,i)=>v+(i>0 && n===nums[i-1]?0:n),0);
  }
  const deps=[[0],[1],[2],[3]];
  let grams=0;
  for (const pair of data) {
    ensure(Array.isArray(pair) && pair.length===2,'Expected pairs');
    const [a,b]=pair;
    if (recipe==='mass') {
      ensure(b==='kg'||b==='g','Missing or unknown mass unit');
      grams+=int(a,0,1e6)*(b==='g'?1:1000);
    } else {
      ensure(recipe==='dependency','Unsupported operation');
      const refs=[a,b].flatMap(j=>deps[int(j,0,deps.length-1)]);
      deps.push([...new Set(refs)]);
    }
  }
  return recipe==='mass'?grams:deps.at(-1).reduce((sum,n)=>sum+2**n,0);
}
export async function view(events) {
  ensure(Array.isArray(events) && events.length<=1000,'Event limit');
  const index=new Map(),roots=new Map(),next=new Map(),answers=new Map();
  for (const e of events) {
    const h=await sha(e);
    ensure(!index.has(h),'Duplicate event');
    index.set(h,e);
    if (e.kind==='task') {
      keys(e,'data kind name previous recipe');
      label(e.name);solve(e);
      if(e.previous==='') {
        ensure(!roots.has(e.name),'Conflicting task ID');
        roots.set(e.name,h);
      } else {
        hash(e.previous);
        ensure(!next.has(e.previous),'Competing revisions');
        next.set(e.previous,h);
      }
    } else {
      keys(e,'actor kind task value');
      ensure(e.kind==='result','Unsupported event');
      label(e.actor);hash(e.task);int(e.value,-1e12,1e12);
      const group=answers.get(e.task)||[];
      ensure(!group.some(x=>x.actor===e.actor),'Conflicting reply');
      group.push(e);answers.set(e.task,group);
    }
  }
  for (const h of answers.keys()) ensure(index.get(h)?.kind==='task','Orphan result');
  const all=[];
  for (const name of [...roots.keys()].sort()) {
    let h=roots.get(name), version=1;
    const history=[];
    while(next.has(h)){
      history.push({h,task:index.get(h),results:answers.get(h)||[]});
      h=next.get(h);
      ensure(++version<=events.length && index.get(h).name===name,'Invalid chain');
    }
    const task=index.get(h), results=answers.get(h)||[];
    const status=results.some(e=>e.value!==solve(task))?'review':results.length?'matched':'open';
    all.push({name,task,h,status,results,version,history});
  }
  ensure(all.reduce((n,t)=>n+t.version,0)===roots.size+next.size,'Missing prior version');
  return {index,all};
}
export async function pack(events) {
  const {index}=await view(events);
  const body={schema,events:[...index.keys()].sort().map(h=>index.get(h))};
  const raw=canonical({...body,root:await sha(body)});
  ensure(raw.length<=limit,'Snapshot size limit');
  return raw;
}
export async function unpack(raw) {
  ensure(typeof raw==='string' && raw.length<=limit,'File size limit');
  const packet=JSON.parse(raw);
  ensure(await pack(packet.events)===raw,'File changed or not canonical');
  return packet.events;
}
export async function work(events,actor) {
  label(actor);
  const {all}=await view(events);
  return events.concat(all.filter(x=>!x.results.some(r=>r.actor===actor))
    .map(x=>({kind:'result',actor,task:x.h,value:solve(x.task)})));
}
export async function merge(first,second) {
  const unique=new Map([...first,...second].map(e=>[canonical(e),e]));
  const rows=[...unique.values()];
  await pack(rows);
  return rows;
}
