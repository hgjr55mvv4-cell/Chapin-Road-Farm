// Pure DOM stub. Exercise the bundled handler logic without a browser.
import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
const elements=new Map();
class Element {
  constructor(){this.children=[];this.value='';this.textContent='';}
  append(...nodes){this.children.push(...nodes)}
  replaceChildren(){this.children=[]}
  setAttribute(k,v){this[k]=v}
  focus(){}
  click(){return this.onclick()}
}
const document={
  getElementById(id){if(!elements.has(id))elements.set(id,new Element());return elements.get(id)},
  querySelector(s){return this.getElementById(s)},
  createElement(){return new Element()}
};
const src=readFileSync('Observatory.html','utf8').split('<script>')[1].split('</script>')[0];
const exercise=new Function('document','assert','initial','return (async()=>{'+src+`
await render();
assert.equal(await pack(events),initial);
assert.equal($('tasks').children.length,3);
await $('run').click();
assert.equal($('headline').textContent,'All answers match');
assert.equal(events.length,6);
const old=await pack(events);
const previous=(await view(events)).all[0];
edit(previous);
$('data').value='[[1,"kg"],[5,"g"]]';
document.querySelector('form').onsubmit({preventDefault(){}});
while(busy) await new Promise(r=>setTimeout(r,5));
assert.equal($('headline').textContent,'1 open task');
await $('run').click();
assert.equal(events.length,8);
assert.equal((await view(events)).all[0].results[0].value,1005);
assert.equal((await merge(events,await unpack(old))).length,8);
await assert.rejects(unpack(initial+' '));
await assert.rejects(pack([...events,{...previous.task,data:[[1,'g']]}]));
await assert.rejects(pack([{...previous.task,data:[[1,'s']]}]));
assert.equal((await view(events)).all[0].history.length,1);
console.log('Console event logic passed');
})()`);
await exercise(document,assert,readFileSync('starter.obs','utf8'));
