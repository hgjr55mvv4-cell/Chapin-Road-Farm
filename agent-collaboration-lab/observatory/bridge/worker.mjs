// One finite scan. A scheduler is neither required nor installed.
import {readFileSync, readdirSync, lstatSync, mkdirSync, openSync, closeSync,
        writeFileSync, linkSync, unlinkSync, fsyncSync} from 'node:fs';
import {join} from 'node:path';
import {randomUUID} from 'node:crypto';
import {pack, unpack, work} from './exchange.mjs';
const [source, destination, actor='node']=process.argv.slice(2);
if(!source || !destination) throw Error('Usage: node worker.mjs IN OUT [label]');
mkdirSync(destination,{recursive:true});
const files=readdirSync(source).filter(f=>f.endsWith('.obs')).sort();
if(files.length>128) throw Error('Inbox limit');
let saved=0,duplicates=0,review=0;
for (const name of files) {
  try {
    const path=join(source,name),st=lstatSync(path);
    if(!st.isFile() || st.size>2000000) throw Error('Input size or type');
    const raw=await pack(await work(await unpack(readFileSync(path,'utf8')),actor));
    const out=join(destination,JSON.parse(raw).root+'.obs');
    const temp=join(destination,'.tmp-'+randomUUID());
    const fd=openSync(temp,'wx',0o600);
    try {
      try { writeFileSync(fd,raw);fsyncSync(fd); } finally { closeSync(fd); }
      try { linkSync(temp,out);saved++; }
      catch(err) {if(err.code!=='EEXIST')throw err;duplicates++;}
      if(!lstatSync(out).isFile() || readFileSync(out,'utf8')!==raw)throw Error('Output conflict');
    } finally {unlinkSync(temp);}
  } catch(err) {review++; console.error('Review',JSON.stringify(name),err.message);}
}
console.log(JSON.stringify({saved,duplicates,review}));
if(review)process.exitCode=2;
