'use strict';
// W07-Q03-RT-DRAIN-R1. Synthetic replay only. No ETW or file/OS access.
// Frozen inputs: decoded fixture JSON, not original bytes. Synthetic labels and
// row order model held-object identities and witnessed order; they prove neither.
// A V8/Node harness may call run() or replay(plan, consumer, witness).
// Do not sort by ETW timestamps. The ordering below is an instrumentation
// contract, not a claim that native ETW exposes a global sequence counter.
// A post-STOP tail may be empty. ProcessTrace success alone is insufficient:
// https://learn.microsoft.com/en-us/windows/win32/api/evntrace/nf-evntrace-processtrace
// https://learn.microsoft.com/en-us/windows/win32/api/evntrace/ns-evntrace-event_trace_properties
const label = x => typeof x === 'string' && /^T_[A-Z0-9]{1,32}$/.test(x);
const u32 = x => Number.isSafeInteger(x) && x >= 0 && x <= 4294967295;
const keys = (x,k) => x && Object.getPrototypeOf(x)===Object.prototype &&
  Object.keys(x).length===k.split(' ').length && k.split(' ').every(f=>Object.hasOwn(x,f));
const table = 'attempt boot generation lane root session';
function replay(plan,consumer,witness) {
  const result = (reason,counts=null) => ({
    reason,counts,fixtureMatch:reason==='TRACE_SHAPE_ONLY',
    scope:'synthetic',native:'not_run',authorization:false,qualified:false,
    independent_verification:'unverified',retry:false,decision:'HOLD'
  });
  try {
    if (!keys(plan,'bind expires issued') || !keys(plan.bind,table) ||
        plan.bind.lane!=='Q03_RT' || !Object.entries(plan.bind).every(([k,v])=>k==='lane'||label(v)) ||
        !u32(plan.issued) || !u32(plan.expires) || plan.issued>=plan.expires)
      return result('PLAN');
    for (const [log,role] of [[consumer,'consumer'],[witness,'observer']]) {
      if (!keys(log,'bind role rows') || log.role!==role || !keys(log.bind,table) ||
          !Object.keys(plan.bind).every(k=>log.bind[k]===plan.bind[k]) ||
          !Array.isArray(log.rows) || log.rows.length>4096) return result('BIND');
    }
    if (consumer.rows===witness.rows || consumer.rows.length!==witness.rows.length)
      return result('READBACK');
    let phase=0, stop=false, stopped=false, returned=false, closed=false, sealed=false;
    let events=0, buffers=0, tail=0, base=null, final=null, tick=plan.issued;
    let inflight=null;
    // Row: [ordinal,tick,generation,kind,...payload]. Last tick excluded.
    // One serialized callback stream; enter/return pairs are not inferred
    // from buffer counts. STOP calls may overlap a callback already in flight.
    for (let i=0;i<consumer.rows.length;i++) {
      const a=consumer.rows[i], b=witness.rows[i];
      if (!Array.isArray(a)||!Array.isArray(b)||a===b||a.length!==b.length||
          a.length<4||a.length>7) return result('READBACK');
      for (let j=0;j<a.length;j++) if (!Object.hasOwn(a,j)||!Object.hasOwn(b,j)||
        a[j]!==b[j]) return result('READBACK');
      const [seq,t,gen,op,x,y,z]=a, n=a.length-4;
      if (seq!==i+1 || gen!==plan.bind.generation || !u32(t)||t<tick||
          t>=plan.expires || sealed) return result('ORDER');
      tick=t;
      if (phase<3) {
        if (phase===0 && op==='BASE' && n===3 && [x,y,z].every(u32) && y===0)
          base={rt:x,file:y,events:z};
        else if (phase===1 && op==='OPEN' && !n) {}
        else if (phase===2 && op==='PROCESS_ENTER' && !n) {}
        else return result('PREFIX');
        phase++; continue;
      }
      switch (op) {
        case 'EVENT_IN': case 'BUFFER_IN':
          if (n!==2 || inflight || returned || !label(y) ||
              x!==(op==='EVENT_IN'?events:buffers)+1) return result('CALLBACK');
          inflight=[op,x,y]; break;
        case 'EVENT_OUT': case 'BUFFER_OUT':
          if (n!==3 || !inflight || inflight[0]!==op.replace('_OUT','_IN') ||
              inflight[1]!==x || inflight[2]!==y ||
              z!==(op==='BUFFER_OUT'?'CONTINUE':'RETAINED')) return result('RETURN');
          if (op==='EVENT_OUT') { events++; if (stopped) tail++; } else buffers++;
          inflight=null; break;
        case 'STOP_ENTER':
          if (n || stop || events===0 || buffers===0) return result('STOP');
          stop=true; break;
        case 'STOP_OK':
          // Payload ordered exactly as BASE: RealTimeBuffersLost,
          // LogBuffersLost, EventsLost. STOP snapshot, NOT callback counters.
          if (!stop || stopped || n!==3 || ![x,y,z].every(u32) ||
              x<=base.rt || y!==0 || z<base.events) return result('RT_COUNTER');
          stopped=true; final={rt:x,file:y,events:z}; break;
        case 'PROCESS_RETURN':
          if (n!==1 || x!==0 || !stop || returned || inflight) return result('DRAIN');
          returned=true; break;
        case 'CLOSE_RETURN':
          if (n!==1 || x!==0 || !stopped || !returned || closed) return result('CLOSE');
          closed=true; break;
        case 'SEALED':
          if (!closed || n!==3 || x!==events || y!==buffers || z!==0)
            return result('TERMINAL'); // z: application queue drops; never ETW loss
          sealed=true; break;
        default: return result('UNKNOWN');
      }
    }
    if (!sealed) return result('TRUNCATED');
    return result('TRACE_SHAPE_ONLY',{events,buffers,completedAfterStopReturn:tail,
      rtDelta:final.rt-base.rt,eventsLostDelta:final.events-base.events});
  } catch (_) { return result('MALFORMED'); }
}

function run() {
  const clone=x=>JSON.parse(JSON.stringify(x));
  const bind={lane:'Q03_RT',attempt:'T_A',boot:'T_B',generation:'T_G',root:'T_R',session:'T_S'};
  const plan={bind,issued:1,expires:100};
  const prefix=[['BASE',4,0,1],['OPEN'],['PROCESS_ENTER'],['EVENT_IN',1,'T_E1'],
    ['EVENT_OUT',1,'T_E1','RETAINED'],['BUFFER_IN',1,'T_B1'],['BUFFER_OUT',1,'T_B1','CONTINUE']];
  const end=[['CLOSE_RETURN',0],['SEALED',2,1,0]];
  const order={s:['STOP_ENTER'],t:['STOP_OK',5,0,1],i:['EVENT_IN',2,'T_E2'],
    o:['EVENT_OUT',2,'T_E2','RETAINED'],r:['PROCESS_RETURN',0]};
  const tally={assertions:0,schedules:0,matched:0,rejected:0};
  const check=(rows,expect,tag,edit=()=>{},tail=undefined)=>{
    const p=clone(plan);
    const c={role:'consumer',bind:clone(bind),rows:rows.map((r,i)=>[i+1,i+1,'T_G',...r])};
    const w=clone(c); w.role='observer';
    edit(p,c,w);
    const answer=replay(p,c,w);
    if (answer.fixtureMatch!==expect || answer.qualified!==false || answer.decision!=='HOLD' ||
        answer.retry || answer.authorization ||
        (expect && (answer.counts.rtDelta!==1 || answer.counts.completedAfterStopReturn!==tail)))
      throw Error(tag+': '+JSON.stringify(answer));
    tally.assertions++; tally[expect?'matched':'rejected']++;
  };
  // Independent linear extension oracle: s<t, s<r, i<o<r.
  const permute=(s,rest)=>{
    if (rest) { for (const ch of rest) permute(s+ch,rest.replace(ch,'')); return; }
    const lt=(a,b)=>s.indexOf(a)<s.indexOf(b);
    check([...prefix,...[...s].map(k=>order[k]),...end],
      lt('s','t')&&lt('s','r')&&lt('i','o')&&lt('o','r'),s,undefined,+lt('t','o'));
    tally.schedules++;
  };
  permute('','stior');
  const good=[...prefix,...[...'stior'].map(k=>order[k]),...end];
  for (const key of Object.keys(bind)) for(const role of [1,2])
    check(good,false,key,(...args)=>{args[role].bind[key]='T_OTHER';});
  for (let i=0;i<good.length;i++) {
    check(good,false,'truncate'+i,(_,c,w)=>{c.rows.length=w.rows.length=i;});
    check(good,false,'readback'+i,(_,c,w)=>{w.rows[i][3]='OTHER';});
    check(good,false,'stale'+i,(_,c,w)=>{c.rows[i][2]=w.rows[i][2]='T_OLD';});
    check(good,false,'ordinal'+i,(_,c,w)=>{c.rows[i][0]=w.rows[i][0]=i;});
  }
  for (const [index,row] of [[8,['STOP_OK',4,0,66]],[8,['STOP_OK',4,1,1]],
    [8,['STOP_OK',3,0,1]],[8,['STOP_OK',5,0,0]],[8,['STOP_OK',4294967296,0,1]],
    [8,['STOP_OK',5,0,1,1]],[8,['STOP_OK','5',0,1]],[8,['STOP_PENDING']],
    [11,['PROCESS_RETURN',1223]],[12,['CLOSE_RETURN',7007]],
    [13,['SEALED',2,1,1]],[13,['SEALED',1,1,0]],[10,['EVENT_OUT',2,'T_E1','RETAINED']],
    [6,['BUFFER_OUT',1,'T_B1','CANCEL']],[10,['EVENT_OUT',2,'T_E2','DROPPED']]]) {
    const rows=clone(good);rows[index]=row;check(rows,false,JSON.stringify(row));
  }
  check(good,false,'expired',p=>{p.expires=good.length;});
  check(good,false,'alias',(_,c,w)=>{w.rows=c.rows;});
  check(good,false,'FILE',(p,c,w)=>{p.bind.lane=c.bind.lane=w.bind.lane='Q03_FILE';});
  check(good,false,'clock',(_,c,w)=>{c.rows[9][1]=w.rows[9][1]=7;});
  check([...good,['OPEN']],false,'trailing');
  for(const op of [['CLOSE_RETURN',0],['STOP_ENTER'],['STOP_OK',5,0,1],['CANCEL']])
    check([...good.slice(0,9),op,...good.slice(9)],false,'extra '+op[0]);
  check([...prefix,order.s,order.t,order.r,end[0],['SEALED',1,1,0]],true,'empty tail',undefined,0);
  check(good,false,'extra plan key',p=>{p.extra=true;});
  check(good,false,'same role',(_,c,w)=>{w.role=c.role;});
  check(good,false,'other boot',(_,c,w)=>{w.bind.boot=c.bind.boot='T_CHANGED';});
  return tally;
}
module.exports={replay,run};
if (require.main===module) console.log(JSON.stringify(run()));
