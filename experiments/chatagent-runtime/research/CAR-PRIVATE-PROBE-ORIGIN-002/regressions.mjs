import assert from 'node:assert/strict';
import worker from './worker.mjs';
const origin='https://probe.example.invalid';
const env={CAR_PROBE_PUBLIC_ORIGIN:origin}, id={'oai-authenticated-user-id':'synthetic-identity-only'};
const path='/permission-probe', input=(url,method,headers={},body)=>new Request(url,{method,headers,...(body!==undefined?{body,duplex:'half'}:{})});
const fixtures=[
 ['GET serving same-origin policy',origin+'/', 'GET',id,undefined,env,200],
 ['normal native form empty body',origin+path,'POST',{...id,Origin:origin},'',env,200],
 ['no config',origin+path,'POST',{...id,Origin:origin},undefined,{},503],
 ['noncanonical config',origin+path,'POST',{...id,Origin:origin},undefined,{CAR_PROBE_PUBLIC_ORIGIN:origin+'/'},503],
 ['origin without login',origin+path,'POST',{Origin:origin},undefined,env,401],
 ['origin missing',origin+path,'POST',id,undefined,env,403],
 ['origin null',origin+path,'POST',{...id,Origin:'null'},undefined,env,403],
 ['related site not exact origin',origin+path,'POST',{...id,Origin:'https://sub.probe.example.invalid'},undefined,env,403],
 ['insecure origin',origin+path,'POST',{...id,Origin:origin.replace('https','http')},undefined,env,403],
 ['nondefault port',origin+path,'POST',{...id,Origin:origin+':444'},undefined,env,403],
 ['combined origins',origin+path,'POST',{...id,Origin:origin+', '+origin},undefined,env,403],
 ['forwarded origin not authority',origin+path,'POST',{...id,'X-Forwarded-Host':'probe.example.invalid'},undefined,env,403],
 ['unverified worker route rewrite', 'https://internal.example.invalid'+path,'POST',{...id,Origin:origin},undefined,env,403],
 ['probe GET prohibited',origin+path,'GET',id,undefined,env,405],
 ['nonempty body',origin+path,'POST',{...id,Origin:origin},'x',env,400],
 ['nonempty claimed length',origin+path,'POST',{...id,Origin:origin,'Content-Length':'2'},'',env,400],
 ['zero length claim may not mask data',origin+path,'POST',{...id,Origin:origin,'Content-Length':'0'},'x',env,400],
 ['no query inputs',origin+path+'?alternate=true','POST',{...id,Origin:origin},undefined,env,404],
 ['empty streamed form',origin+path,'POST',{...id,Origin:origin},new ReadableStream({start(c){c.enqueue(new Uint8Array());c.close()}}),env,200],
 ['empty chunk cannot mask data',origin+path,'POST',{...id,Origin:origin},new ReadableStream({start(c){c.enqueue(new Uint8Array());c.enqueue(new Uint8Array([42]));c.close()}}),env,400]
];
const results=[];
for(const [name,url,method,head,body,cfg,want] of fixtures){
 const r=await worker.fetch(input(url,method,head,body),cfg);
 assert.equal(r.status,want,name);
 if(want===200&&method==='GET'){
  assert.equal(r.headers.get('Referrer-Policy'),'same-origin');
  assert.match(r.headers.get('Content-Security-Policy'),/form-action 'self'/);
 }else if(want===200&&method==='POST'){
  const x=await r.json();
  assert(x.passed&&Object.keys(x.tests).length===16&&x.persistent_effects===0&&x.formal_l2===false);
 }
 results.push({name,http:r.status});
}
console.log(JSON.stringify({scope:"offline_request_fixtures_only",passed:results.length,live_retry:false,formal_acceptance:false,results},null,2));
