'use strict';
// DF6-W07-Q03-RT-READY-F2. Pure offline reducer of decoded synthetic JSON.
// Not a live credential parser. H1 scope and first marker, R1 callback projection.
// One existing reservation only: no reserve/release/enable/close/retry here.
// A: before StartTrace, prove only the shape of a fresh, witnessed observer ack.
// B: after separately admitted start + marker #1, check actual callback *shape*.
// OpenTraceW expects an active logger. B must NEVER be used to justify A.
const scope='host boot lane generation lease attempt root session enrollment warrant seal observer';
const roles='controller collector provider challenge process context';
const keys=s=>s.split(' ');
const fields=(x,s)=>x&&Object.getPrototypeOf(x)===Object.prototype &&
  Object.keys(x).length===keys(s).length && keys(s).every(k=>Object.hasOwn(x,k));
const same=(x,y,s)=>fields(x,s)&&keys(s).every(k=>x[k]===y[k]);
const select=(x,s)=>Object.fromEntries(keys(s).map(k=>[k,x[k]]));
const tag=x=>typeof x==='string'&&/^T_[A-Z0-9]{1,32}$/.test(x);
const tick=x=>Number.isSafeInteger(x)&&x>=0&&x<100;
const tuple=(a,b)=>Array.isArray(a)&&a.length===b.length&&b.every((x,j)=>Object.hasOwn(a,j)&&a[j]===x);
const binding='host boot lane generation lease';
const eventBind='attempt boot generation lane root session';
const deny=reason=>({reason,decision:'HOLD',fixtureOnly:true,gate:79,native:'not_run',
  authorize:false,start:false,enable:false,release:false,retry:false,qualified:false,
  independence:'unverified'});
function pre(plan,pin,slot,acks) {
  try {
    if(!fields(plan,'scope mode markers bytes stopCalls attempts ticks provider history')||
       !fields(plan.scope,scope)||plan.scope.lane!=='Q03_RT'||plan.mode!==0x100||
       plan.provider!=='OWN_SYNTHETIC_ONLY'||plan.history!=='none_confirmed'||
       plan.attempts!==1||plan.stopCalls!==1||plan.markers!==2||plan.bytes!==64||
       plan.ticks!==100||!fields(pin,roles+' issued expires'))return deny('PROFILE');
    const s=plan.scope;
    const ids=[...keys(scope).filter(k=>k!=='lane').map(k=>s[k]),...keys(roles).map(k=>pin[k])];
    if(!ids.every(tag)||new Set(ids).size!==ids.length||!tick(pin.issued)||
       !Number.isInteger(pin.expires)||pin.expires<=pin.issued||pin.expires>100)return deny('PINS');
    if(!fields(slot,'phase lease')||slot.phase!=='RESERVED'||!same(slot.lease,s,binding))
      return deny('LEASE');
    if(!Array.isArray(acks)||acks.length!==3)return deny('PRE_ORDER');
    // These projections are role-separated but NOT proof of Windows identities.
    const steps=[[pin.collector,'COLLECTOR_ARMED'],[s.observer,'OBSERVER_READBACK'],
      [pin.controller,'FRESH_RECHECK']];
    let last=pin.issued-1;
    for(let i=0;i<3;i++){
      const a=acks[i];
      if(!fields(a,'scope pin actor kind tick effects route')||!same(a.scope,s,scope)||
         !same(a.pin,pin,roles+' issued expires')||a.actor!==steps[i][0]||a.kind!==steps[i][1]||
         !tick(a.tick)||a.tick<=last||a.tick>=pin.expires||a.effects!==0||
         !tuple(a.route,[256,'REAL_TIME','EVENT_RECORD','BUFFER_CONTINUE',null]))
        return deny('PRE_ACK');
      last=a.tick;
    }
    return deny('PRE_SHAPE_ONLY');
  } catch {return deny('MALFORMED');}
}
function prefix(plan,pin,slot,acks,report) {
  const p=pre(plan,pin,slot,acks);
  if(p.reason!=='PRE_SHAPE_ONLY')return p;
  try {
    const s=plan.scope;
    if(!fields(report,'collector observer')||report.collector===report.observer)
      return deny('READBACK');
    const a=report.collector,b=report.observer;
    // Deliberately narrow: exactly the first H1 event and its natural buffer,
    // no unrelated payload projected. An unexpected prefix is not a loss proof.
    const expect=[['BASE'],['OPEN'],['PROCESS_ENTER'],['EVENT_IN',1,'T_M1'],
      ['EVENT_OUT',1,'T_M1','RETAINED'],['BUFFER_IN',1,'T_BUF1'],['BUFFER_OUT',1,'T_BUF1','CONTINUE']];
    for(const [w,actor,role] of [[a,pin.collector,'consumer'],[b,s.observer,'observer']]){
      if(!fields(w,'actor scope pin handle stream marker')||w.actor!==actor||
         !same(w.scope,s,scope)||!same(w.pin,pin,roles+' issued expires')||
         !tag(w.handle)||w.handle!==a.handle||Object.values(s).includes(w.handle)||
         Object.values(pin).includes(w.handle)||!fields(w.stream,'bind role rows')||
         !same(w.stream.bind,s,eventBind)||w.stream.role!==role||
         !Array.isArray(w.stream.rows)||w.stream.rows.length!==expect.length)
        return deny('STREAM');
      if(!tuple(w.marker,[pin.provider,pin.process,pin.context,pin.challenge,'T_M1',64]))
        return deny('MARKER');
    }
    // The handle tag is an expected original-object identity projection, NOT
    // a numeric OpenTrace return or proof of held-handle custody. Same for pins.
    let last=acks[2].tick;
    for(let i=0;i<expect.length;i++){
      const x=a.stream.rows[i],y=b.stream.rows[i];
      if(!Array.isArray(x)||x===y||!tick(x[1])||x[1]<=last||x[1]>=pin.expires||
         x[2]!==s.generation||x[0]!==i+1)return deny('ORDER');
      if(i===0){ // R1 owns terminal comparisons; only validate BASE framing.
        if(x.length!==7||x[3]!=='BASE'||x[5]!==0||![x[4],x[6]].every(n=>
            Number.isInteger(n)&&n>=0&&n<=0xffffffff))return deny('BASE');
      }else if(!tuple(x,[i+1,x[1],s.generation,...expect[i]]))return deny('CALLBACK');
      if(!tuple(y,x))return deny('READBACK');
      last=x[1];
    }
    return deny('CALLBACK_PREFIX_ONLY');
  } catch {return deny('MALFORMED');}
}
function run(h1,mutex){
  const clone=x=>JSON.parse(JSON.stringify(x));
  const [plan,receipt,empty]=h1.fixture('Q03_RT'),s=plan.scope;
  const pin={controller:'T_CTRL',collector:'T_COL',provider:'T_PROV',challenge:'T_NONCE',
    process:'T_PROC',context:'T_CTX',issued:0,expires:100};
  const reserved=mutex.apply(empty,{kind:'prepare',binding:select(s,binding),
    history:plan.history,intent:'scoped_metadata_only'});
  if(reserved.reason!=='RESERVATION_FIXTURE_ONLY'||reserved.etw_start!==false)throw Error('mutex');
  const acks=[[pin.collector,'COLLECTOR_ARMED'],[s.observer,'OBSERVER_READBACK'],
    [pin.controller,'FRESH_RECHECK']].map(([actor,kind],tick)=>({actor,kind,scope:s,pin,tick,
      effects:0,route:[plan.mode,'REAL_TIME','EVENT_RECORD','BUFFER_CONTINUE',null]}));
  function log(actor,stream){
    const rows=stream.rows.slice(0,7).map(([i,t,...tail])=>[i,t+3,...tail]);
    return {actor,scope:s,pin,stream:{...stream,rows},handle:'T_HANDLE',
      marker:[pin.provider,pin.process,pin.context,pin.challenge,'T_M1',64]};
  }
  const r=receipt.result,report={collector:log(pin.collector,r.consumer),observer:log(s.observer,r.observer)};
  const original=[plan,pin,reserved.state,acks,report],cases={};
  function test(want,mutate=()=>{},phase=prefix){
    const args=clone(original); mutate(...args);
    const before=JSON.stringify(args),z=phase(...args);
    if(z.reason!==want||z.decision!=='HOLD'||z.gate!==79||z.native!=='not_run'||
       [z.authorize,z.start,z.enable,z.release,z.retry,z.qualified].some(v=>v!==false)||
       JSON.stringify(args)!==before)throw Error(want+':'+z.reason);
    cases[want]=(cases[want]||0)+1;
  }
  test('PRE_SHAPE_ONLY',()=>{},pre);test('CALLBACK_PREFIX_ONLY');
  for(const mode of [1,0x900,0x20100,0x101,0])test('PROFILE',p=>p.mode=mode);
  for(const lane of ['Q02','Q03_FILE'])test('PROFILE',p=>p.scope.lane=lane);
  for(const k of keys(roles))test('PINS',(p,u)=>u[k]=p.scope.observer);
  for(const phase of ['EMPTY','UNKNOWN','DRAIN_REQUIRED'])test('LEASE',(p,u,z)=>z.phase=phase);
  for(const k of keys(binding))test('LEASE',(p,u,z)=>z.lease[k]='T_OLD');
  for(let i=0;i<3;i++){
    test('PRE_ORDER',(p,u,z,a)=>a.splice(i,1));
    for(const k of keys(scope))test('PRE_ACK',(p,u,z,a)=>a[i].scope[k]='T_OLD');
    for(const k of keys(roles))test('PRE_ACK',(p,u,z,a)=>a[i].pin[k]='T_OLD');
    for(let j=0;j<5;j++)test('PRE_ACK',(p,u,z,a)=>a[i].route[j]='UNEXPECTED');
    test('PRE_ACK',(p,u,z,a)=>a[i].effects=1);
    test('PRE_ACK',(p,u,z,a)=>a[i].tick=100);
    test('PRE_ACK',(p,u,z,a)=>a[i].actor='T_OTHER');
  }
  test('PRE_ACK',(p,u,z,a)=>a.reverse());
  test('PRE_ACK',(p,u,z,a)=>a[1].tick=a[0].tick);
  test('READBACK',(p,u,z,a,r)=>r.observer=r.collector);
  test('STREAM',(p,u,z,a,r)=>r.observer.handle='T_OTHER');
  for(const side of ['collector','observer']){
    for(const k of keys(eventBind))test('STREAM',(p,u,z,a,r)=>r[side].stream.bind[k]='T_OLD');
    for(const k of keys(roles))test('STREAM',(p,u,z,a,r)=>r[side].pin[k]='T_OLD');
    for(let j=0;j<6;j++)test('MARKER',(p,u,z,a,r)=>r[side].marker[j]='OTHER');
    for(let n=0;n<7;n++)test('STREAM',(p,u,z,a,r)=>r[side].stream.rows.length=n);
  }
  for(let i=0;i<7;i++){
    test('ORDER',(p,u,z,a,r)=>r.collector.stream.rows[i][2]='T_OLD');
    test('READBACK',(p,u,z,a,r)=>r.observer.stream.rows[i][1]++);
    test('ORDER',(p,u,z,a,r)=>r.collector.stream.rows[i][1]=100);
  }
  for(const v of ['CANCEL','UNKNOWN',false,null])test('CALLBACK',(p,u,z,a,r)=>{
    for(const w of Object.values(r))w.stream.rows[6][6]=v;
  });
  test('ORDER',(p,u,z,a,r)=>r.collector.stream.rows[0][1]=2);
  test('BASE',(p,u,z,a,r)=>r.collector.stream.rows[0][5]=1);
  return {cases,total:Object.values(cases).reduce((x,y)=>x+y),native:'not_run',qualified:false};
}
module.exports={pre,prefix,run};
