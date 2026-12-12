'use strict';
// Pure synthetic regression. Does not authenticate or authorize a native operation.
function run(h1,f2,interlock,drain) {
 const clone=x=>JSON.parse(JSON.stringify(x));
 const [p,r,empty]=h1.fixture('Q03_RT'),s=p.scope;
 const binding=Object.fromEntries('host boot lane generation lease'.split(' ').map(k=>[k,s[k]]));
 const slot=interlock.apply(empty,{kind:'prepare',binding,history:p.history,intent:'scoped_metadata_only'}).state;
 const pin={controller:'T_CTRL',collector:'T_COL',provider:'T_PROV',challenge:'T_NONCE',process:'T_PROC',context:'T_CTX',issued:0,expires:100};
 const acks=[[pin.collector,'COLLECTOR_ARMED'],[s.observer,'OBSERVER_READBACK'],[pin.controller,'FRESH_RECHECK']].map(([actor,kind],tick)=>({actor,kind,scope:s,pin,tick,effects:0,route:[256,'REAL_TIME','EVENT_RECORD','BUFFER_CONTINUE',null]}));
 const shift=(v,n=Infinity)=>({...clone(v),rows:v.rows.map(([i,t,...tail],j)=>[i,t+(j<n?3:0),...tail])});
 const role=(actor,stream)=>({actor,scope:s,pin,stream:{...stream,rows:stream.rows.slice(0,7)},handle:'T_HANDLE',marker:[pin.provider,pin.process,pin.context,pin.challenge,'T_M1',64]});
 const reports=(a,b)=>({collector:role(pin.collector,a),observer:role(s.observer,b)});
 const {consumer,observer}=r.result;
 const a=shift(consumer),b=shift(observer),badA=shift(consumer,7),badB=shift(observer,7);
 const replay=(x,y,u=pin)=>drain.replay({bind:x.bind,issued:u.issued,expires:u.expires},x,y);
 const matches=(short,long)=>short.rows.length===7&&short.rows.every((row,i)=>JSON.stringify(row)===JSON.stringify(long.rows[i]));
 const noFile=x=>Object.hasOwn(x,'LogFileNameOffset')&&x.LogFileNameOffset===0&&Object.hasOwn(x,'fileTarget')&&x.fileTarget===null;
 const noFilePair=(request,readback)=>noFile(request)&&noFile(readback);
 const f=f2.prefix(p,pin,slot,acks,reports(a,b));
 const good={LogFileNameOffset:0,fileTarget:null};
 const results={prior_h1_shape:h1.assess(p,r,empty,interlock,drain).reason==='RT_SHAPE_ONLY',
  prior_f2_shape:f.reason==='CALLBACK_PREFIX_ONLY'&&f.start===false,
  h1_rejects_reserved:h1.assess(p,r,slot,interlock,drain).reason==='BUSY_OR_UNCERTAIN',
  f2_rejects_empty:f2.pre(p,pin,empty,acks).reason==='LEASE',
  legacy_timestamps_conflict:badA.rows[6][1]>=badA.rows[7][1],
  legacy_seam_replay_rejects:replay(badA,badB).fixtureMatch===false,
  coherent_full_window_replays:replay(a,b).fixtureMatch===true,
  coherent_prefix_matches:matches(reports(a,b).collector.stream,a)&&matches(reports(a,b).observer.stream,b),
  old_window_not_same_prefix:!matches(reports(a,b).collector.stream,consumer),
  expires_before_terminal_rejects:replay(a,b,{...pin,expires:a.rows.at(-1)[1]}).fixtureMatch===false,
  no_file_both_shapes:noFilePair(good,good),
  no_file_offset_required:!noFilePair({},good),
  no_file_readback_required:!noFilePair(good,{}),
  offset_and_path_conflict:!noFilePair(good,{LogFileNameOffset:32,fileTarget:null}),
  false_offset_rejected:!noFilePair({LogFileNameOffset:false,fileTarget:null},good),
  no_target_required:!noFilePair(good,{LogFileNameOffset:0,fileTarget:'synthetic-file.etl'})};
 if(Object.values(results).some(v=>v!==true))throw Error(JSON.stringify(results));
 return {results,total:Object.keys(results).length,authorized:false,dispatch:false,native:'not_run',qualified:false,decision:'HOLD'};
}
module.exports={run};
