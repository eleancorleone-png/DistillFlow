'use strict';
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const html=fs.readFileSync(path.join(__dirname,'index.html'),'utf8');
const src=html.match(/<script id="reducer">([\s\S]*?)<\/script>/)[1],ctx=vm.createContext({});
vm.runInContext(src,ctx); const run=ctx.assess;
const base=[['start',0],['pre',1,{marker:'public-pre-A'}],['pointer-send',2],['click-send',3],['terminal',50,{marker:'public-terminal-Z'}],['seal',850]];
const make=arr=>arr.map(([kind,t,opt],i)=>({kind,t,tab:'fixture-tab-A',gen:'fixture-1',seq:i+1,...opt}));
const add=(kind,t,opt)=>[...base,[kind,t,opt]].sort((a,b)=>a[1]-b[1]); const at=(i,ev)=>base.map((v,k)=>k===i?ev:v);
const c=[
 ['one mouse action',base,'SYNTHETIC_WINDOW_MATCH'],
 ['second mouse down',add('pointer-send',4),'HOLD'],
 ['second click',add('click-send',4),'HOLD'],
 ['extra key, no text logged',add('key',4),'HOLD'],
 ['other-target click',add('other-click',5),'HOLD'],
 ['simulated confirmation',add('prompt',15),'HOLD'],
 ['same URL different stable tab',at(4,['terminal',50,{marker:'public-terminal-Z',tab:'fixture-tab-B'}]),'HOLD'],
 ['same tab new generation',at(4,['terminal',50,{marker:'public-terminal-Z',gen:'fixture-2'}]),'HOLD'],
 ['missed visible segment',add('gap',10),'HOLD'],
 ['browser loses focus',add('blur',10),'HOLD'],
 ['navigation before close',add('navigation',550),'HOLD'],
 ['late prompt before end',add('prompt',820),'HOLD'],
 ['horizon boundary before seal',[...base.slice(0,-1),['key',850],base.at(-1)],'HOLD'],
 ['delayed seal conservative', [...base.slice(0,-1),['prompt',851],['seal',855]],'HOLD'],
 ['event beyond completed window',add('prompt',851),'SYNTHETIC_WINDOW_MATCH',1],
 ['premature seal',at(5,['seal',849]),'HOLD'],
 ['terminal not equivalent to close',base.slice(0,5),'PENDING'],
 ['missing visible prestart',base.filter((v,i)=>i!==1),'HOLD'],
 ['marker mismatch',at(4,['terminal',50,{marker:'public-pre-A'}]),'HOLD'],
 ['no pointer origin',base.filter((v,i)=>i!==2),'HOLD'],
 ['before-start event', [['key',0],...base],'HOLD'],
 ['unknown preseal event',add('unrecognized',5),'HOLD'],
 ['backwards clock',at(5,['seal',20]),'HOLD'],
];
for(const [name,arr,want,n] of c){const r=run(make(arr));assert.equal(r.state,want,name);if(n)assert.equal(r.afterSeal,n,name);}
const bad=make(base);bad[1].seq=50;assert.equal(run(bad).state,'HOLD');
const short=make(at(5,['seal',51]));assert.equal(run(short,1).state,'HOLD','window cannot be shortened');
assert.equal(run(make(base)).windowMs,800,'positive result records the fixed horizon');
console.log(JSON.stringify({passed:c.length+3,scope:'Node executes the exact HTML reducer; constructed inputs only',page_driven:false,real_browser_observed:false,launch_allowed:false,reducer_sha256:crypto.createHash('sha256').update(src).digest('hex')},null,2));
