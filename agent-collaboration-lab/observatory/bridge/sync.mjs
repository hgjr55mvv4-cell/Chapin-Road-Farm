// A single read / work / conditional append / independent readback.
// Never resend writes on uncertain response. Use ledger status to reconcile.
import {readFileSync} from 'node:fs';
import {unpack,pack,work,canonical} from './exchange.mjs';
const [path,actor='reader']=process.argv.slice(2);
const {port,secret}=JSON.parse(readFileSync(path,'utf8'));
if(!Number.isInteger(port)||port<=0||port>65535||!/^[a-f0-9]{64}$/.test(secret))throw Error('session');
async function request(body,base) {
  const headers={Authorization:'Bearer '+secret};
  if(body)headers['If-Match']='"'+base+'"';
  const r=await fetch('http://127.0.0.1:'+port+'/packet',{
    headers,method:body?'POST':'GET',body,redirect:'error',signal:AbortSignal.timeout(5000)});
  if(r.status===412)return null;
  if(!r.ok)throw Error('HTTP '+r.status);
  const raw=await r.text();
  return {events:await unpack(raw),root:JSON.parse(raw).root};
}
try {
  for(let i=0;i<2;i++){
    const {events,root}=await request();
    const result=await work(events,actor);
    if(result.length===events.length){console.log('QUIET',root);break;}
    const saved=await request(await pack(result),root);
    if(!saved){if(i===1)throw Error('concurrent change');continue;}
    const readback=await request();
    const observed=new Set(readback.events.map(canonical));
    if(!result.every(e=>observed.has(canonical(e))))throw Error('missing receipt');
    console.log('RECORDED',result.length-events.length,readback.root);
    break;
  }
} catch(e) {
  console.error('UNKNOWN — inspect ledger before retry:',e.message);
  process.exitCode=2;
}
