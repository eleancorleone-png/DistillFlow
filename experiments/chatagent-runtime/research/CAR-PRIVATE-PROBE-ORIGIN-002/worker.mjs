const SLOT="synthetic:probe:1";
const RAW='{"fixture":"permission-probe","value":9}\n';
const encode=new TextEncoder();
const hex=b=>Array.from(new Uint8Array(b),x=>x.toString(16).padStart(2,"0")).join("");
const nonce=()=>hex(crypto.getRandomValues(new Uint8Array(16)));
const digest=async raw=>hex(await crypto.subtle.digest("SHA-256",encode.encode(raw)));
const headers={"Cache-Control":"no-store","X-Content-Type-Options":"nosniff","Content-Security-Policy":"default-src 'none'; form-action 'self'; frame-ancestors 'none'","Referrer-Policy":"no-referrer"};
const reply=(status,data)=>Response.json(data,{status,headers});
export async function selfTest(){
 const caps=new Map();
 let epoch=1,reserved=false,receipt=null,effects=0;
 const hash=await digest(RAW);
 const mint=role=>{const t=nonce(); caps.set(t,{role,slot:SLOT,epoch,expires:Date.now()+15000}); return t;};
 const control=mint("control"),writer=mint("writer"),observer=mint("observer");
 const act=(op,token,slot)=>{
  const a=caps.get(token);
  if(!a||a.epoch!==epoch||Date.now()>=a.expires)return {status:401};
  if(slot!==SLOT||slot!==a.slot)return {status:403};
  if(op==="reserve"&&a.role==="control"){if(reserved)return {status:409};reserved=true;return {status:201};}
  if(op==="commit"&&a.role==="writer"){if(!reserved||receipt)return {status:409};receipt=Object.freeze({slot:SLOT,bytes:RAW,sha256:hash});effects++;return {status:201};}
  if(op==="observe"&&a.role==="observer"){if(!receipt)return {status:404};return {status:200,receipt,effects};}
  if(op==="revoke"&&a.role==="control"){epoch++;return {status:204};}
  return {status:403};
 };
 const snapshot=()=>JSON.stringify({reserved,receipt,effects,epoch});
 const noChange=(op,t,s,status)=>{const before=snapshot();return act(op,t,s).status===status&&snapshot()===before;};
 const tests={
  no_capability:noChange("reserve",null,SLOT,401),
  deny_observer_reservation:noChange("reserve",observer,SLOT,403),
  deny_other_slot:noChange("reserve",control,"synthetic:wrong",403),
  reserve_exact:act("reserve",control,SLOT).status===201,
  no_original_before_write:noChange("observe",observer,SLOT,404),
  deny_observer_mutation:noChange("commit",observer,SLOT,403),
  deny_observer_revoke:noChange("revoke",observer,SLOT,403),
  write_exact:act("commit",writer,SLOT).status===201,
  deny_duplicate:noChange("commit",writer,SLOT,409),
  deny_wrong_slot_observation:noChange("observe",observer,"synthetic:wrong",403),
  deny_writer_observation:noChange("observe",writer,SLOT,403),
  observe_no_mutation:noChange("observe",observer,SLOT,200)
 };
 const read=act("observe",observer,SLOT);
 tests.original=read.status===200&&read.effects===1&&read.receipt.slot===SLOT&&read.receipt.bytes===RAW&&read.receipt.sha256===hash;
 tests.revoke=act("revoke",control,SLOT).status===204;
 tests.deny_revoked_observer=noChange("observe",observer,SLOT,401);
 tests.deny_revoked_writer=noChange("commit",writer,SLOT,401);
 caps.clear();
 return {schema:"isolated-sites-app-permissions-v1",passed:Object.values(tests).every(Boolean),tests,synthetic_effects:effects,
  actual_platform_observer_identity_proved:false,persistent_effects:0,formal_l2:false};
}
const HTML_HEADERS={...headers,"Referrer-Policy":"same-origin","Content-Security-Policy":"default-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'","Content-Type":"text/html; charset=utf-8"};
function pinnedOrigin(env){
 const value=env?.CAR_PROBE_PUBLIC_ORIGIN;
 if(typeof value!=="string")return null;
 try { const u=new URL(value); return u.protocol==="https:"&&u.origin===value?value:null; } catch { return null; }
}
async function bodyless(req){
 const len=req.headers.get("content-length");
 if(len!==null&&len!=="0")return false;
 if(req.body===null)return true;
 const r=req.body.getReader();
 try {
  const first=await r.read();
  if(first.done)return true;
  if(first.value?.byteLength!==0)return false;
  return (await r.read()).done===true;
 } catch { return false; }
 finally { r.cancel().catch(()=>{}); r.releaseLock(); }
}
export default {async fetch(req,env){
 // Gateway identity is Site-scoped, not an owner role or observer grant.
 if(!req.headers.get("oai-authenticated-user-id")?.trim())return reply(401,{error:"platform_auth_required"});
 const expected=pinnedOrigin(env);
 if(!expected)return reply(503,{error:"probe_origin_not_configured"});
 const u=new URL(req.url);
 if(u.origin!==expected)return reply(403,{error:"probe_route_unverified"});
 if(u.search)return reply(404,{error:"not_found"});
 if(u.pathname==="/"&&req.method==="GET")return new Response('<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>CAR 私有权限探针</title><main><h1>CAR 私有权限探针</h1><p>仅在内存中核对合成角色，不使用真实资料，不验证正式 L2。</p><form method="post" action="/permission-probe"><button>运行一次权限探针</button></form></main>',{headers:HTML_HEADERS});
 if(u.pathname!=="/permission-probe")return reply(404,{error:"not_found"});
 if(req.method!=="POST")return reply(405,{error:"method_not_allowed"});
 if(req.headers.get("Origin")!==expected)return reply(403,{error:"origin_required"});
 if(!await bodyless(req))return reply(400,{error:"unexpected_body"});
 const out=await selfTest();
 return reply(out.passed?200:500,out);
}};
