'use strict';
// DF6 W07 J3: finite offline public known answers only. node j3.cjs => HOLD 79.
// IR1 @ca3a65ec20 projection pins, J2 @00fc4ce80d schema, C3 @1fa03791a8
// chains and B2 @de1e061881 archived public data; crypto via node:crypto.
// No facility for enrollment, signing, authority, durable state or native access.
const {verify, createPublicKey, createHash} = require('node:crypto');
const assert = require('node:assert/strict');
const pack = JSON.stringify;
const sha = x => createHash('sha256').update(x).digest('hex');
const hex = (v,n) => typeof v==='string' && v.length===n && /^[0-9a-f]+$/.test(v);
const fp = k => sha(Buffer.from(k,'hex'));
const B = {
  "Q01": {
    "keys": [
      "5b3166a45bd08aa5d0af038d259df72ea6c688106dd452feaa3b02a119edc65c",
      "31459795c0fcb5c4a454ab7bc76c681e54bba7a684e678c60df261c903819692",
      "3368699c0ffea591d6bafd9e6e28a9c082fbd49caef92ae9ca4990ae39b0f7a3"
    ],
    "signatures": [
      "de77cdbf2af590e0ba9a79ed93bf5216d3c65ce1952da70e438123d1421b3acbbf86b38f41c96cc6fd8bd8cfebf3d6ec152e64ffd6cb4c91f85fc8b2c8b2f00c",
      "1b4086363ecd648257824853805244c24ed9d9f2ea93d379717dde3931604edffa43dcb0aed90b1bdcabcdebd359bab16f17d5e400ec7d38b754df6f642c3504",
      "72bc5d3504a3c5b579eb2f21a19db4b3455148c5cc13a15768ffa48062a5f48824068cb2ec311a38ebb21fe5d73482eca23251b90cad7940083f2118cc8c6705",
      "f19ef838ab2f478be0855fd01fcbda0dac738549f21b2372eb7effe129267d3ad07c7fe9ebb0cd1598d15b9742b883fe97ce355214d085f3ca55f2033bb88d05"
    ]
  },
  "Q03_FILE": {
    "keys": [
      "d0127348e7f76855a45234ebf609695e6cfc7b9b9e642c6e7009aae686dc1d82",
      "22784c38c11f3896621fa125a917d1dd82386371f78f183156865c9386bab9a1",
      "2e4d47dbd594eaa9832c923c5e793a6a3e5a8337880fede1dd784164780bdf3d"
    ],
    "signatures": [
      "f04b7a63e189ae4fc498fff61db4d0528e10cf16149f9587786b8c3272e936ac356da4ac41d8fd5ebfc560252da3d35e601a1c6963493daec388ba4673da8a0a",
      "0ead1747e5df16de576ff1c57ff4a3871e7869cf50c606ff5e84dce8deaa024e1c3455336d990ea37811048171fe0401dfef0e67575e01badda1c62e855fba02",
      "2a0e91731b7cb6254d0e2fdb1d22cbe7ec790563f15a322ff396aa42fc57a2f79f22fde8aa345988ec8169695d83059c796ba43cfa5b6300c5b350496e33b702",
      "77719d1c010e04b3a18ab11065b12dc948beaf137deaec31f6b0b43b9e28c342ac94800c449d5af7805da1885a75759087dcd88e8ea9e70fc7fbc3a51183e205"
    ]
  },
  "Q03_RT": {
    "keys": [
      "6a2a92c82c0ec2e848a0493d9a9e9c9e6d748bdadc34445b373a5def34c1d9ac",
      "1c826ef5fa0d6a7844bc7018d62af3f0ce9fdf4891a7c47dc879a56e0f7482ae",
      "ebc72b92024d4011d93a4542e584d432db2c64e0769a321f1567e62ef988adad"
    ],
    "signatures": [
      "1f5a41eac2e0496c07e0c902f7ef5eb88f6ce90e4b4999bd763daaf9144642cbb8cede19a8a58c8115dedb2a765130ff96f1591a98ddb4e36381affc1007cd0c",
      "8fe2c0c85ffa9ac4a02c472981b0ed93850c816e1d5daef808c9e411986e80438fc5a3dc0ba201020e907cf0fce123ccb43299ca4fb0eeb5ae8c1bbd11912e0c",
      "c5daf86d683d4aa34cd6fe1cae507108b0041e9154e25a3e1a8f59f63a4782eaf945cec28d23c501db92bb46ec7732f39fb11d025aba0ce771c086a08e162509",
      "c5bc20be7adf99e0c0506b38b097ecd0c16f6ba853ee41c3d38a09212afdc09a5e2d298a661ec9e53cbe674da4eca2b4c7d4f3ddfd5ea3849fa736fd4b661705"
    ]
  }
};
const IR = [
  {
    "lane": "Q01",
    "wire_sha256": "10c791c0a79daf75a9076dfa4d368d4068a3d378388105c89760ea017d17896d",
    "generation": "122452ce8a86302e7769d25f87a2a315469a1eb303e072c19c636ecfdec24346",
    "projection_sha256": "9c61637ed77f8c6629c8fac4b164ce748a2914cc49ac43d989ac0d2c7da6521f"
  },
  {
    "lane": "Q03_FILE",
    "wire_sha256": "cce23398b0aa15e287ce1c87f608259de1ddf91fd469c8e00c8a1d2ec4a10a9e",
    "generation": "3341fcbe747b2a59ae9fe863bd55b8c3d1002847955afa98c33a6b3746e51164",
    "projection_sha256": "93a7561b6730917bb5842135e3d73564c86096109044018f314b04bb603ec293"
  },
  {
    "lane": "Q03_RT",
    "wire_sha256": "fcee65552a5cea1abd7316d852197b31426246e8ec0e4946a4e84c50614ecc2d",
    "generation": "54bee7612593a3a0d32cde70b1be68665fbba6c578b2c03085d6b5d82d9484c4",
    "projection_sha256": "afd50af76f3262ce657aad07565e85b045823d7bb0732809e3e868b7aaf94391"
  }
];
const lanes = IR.map(x=>x.lane);
const domain = 'DF6/W07/J3/TEST_ONLY/v1';
const states = ['SUCCESSFUL','FAILED','UNKNOWN'];
const stop = (reason,historical=null) => Object.freeze({
  reason,historical,gate:79,status:'HOLD_UNKNOWN',prior_effect:'UNKNOWN',
  authorized:false,consume:false,dispatch:false,qualified:false,formal:false,retry:false
});
function ed(k,body,sig){
  if(!hex(k,64)||!hex(sig,128)) return false;
  const key=createPublicKey({format:'jwk',key:{kty:'OKP',crv:'Ed25519',
    x:Buffer.from(k,'hex').toString('base64url')}});
  return verify(null,Buffer.from(body),key,Buffer.from(sig,'hex'));
}
function request(pin){
  const l=pin.lane, f=B[l], label=x=>sha(l+' '+x), events=[];
  for(const slot of [0,1,2,2]){
    const i=events.length;
    const body=pack(['DF6/W07/B2/TEST_ONLY/v1',l,i,fp(f.keys[slot]),
      ...['host','boot','manifest','object','generation','nonce','attempt'].map(label),
      label('challenge '+i),10,30,1,5,label('head'),10+i,'current',false,
      i ? sha(pack(events[i-1])) : label('enrollment')]);
    assert(ed(f.keys[slot],body,f.signatures[i]));
    events.push([body,f.signatures[i]]);
  }
  const binding=[l,label('boot'),label('object'),label('generation'),label('attempt'),
    sha(pack(events)),'DF6/W07/J2/SYNTHETIC/v1'];
  assert.equal(binding[5],pin.wire_sha256);
  assert.equal(binding[3],pin.generation);
  assert.equal(sha(pack(binding)),pin.projection_sha256);
  return binding;
}
const bindings=IR.map(request);
const ids=b=>['original','witness'].map(role=>sha(pack([domain,role,b])));
// C3 prefix reconstruction, without reading a DB. UNKNOWN has only PENDING;
// a successful TEST observation includes RECORDED but is NOT inferred from it.
function chain(b,state){
  const d=(...a)=>sha(pack(['W07-C3-SYNTHETIC',...a]));
  let h=d('intent',b), w=d('witness',b);
  const items=['PENDING'];
  if(state!=='UNKNOWN') items.push(state==='SUCCESSFUL'?'RECORDED':'FAILED');
  items.forEach((item,i)=>{
    const action=i?'TERMINAL':'INTENT', n=i+1;
    h=d('history',h,n,action,pack([b,item,n]));
    w=d('witness',w,n,action,h);
  });
  return [items.length,items.at(-1),h,w];
}
// seq is the test checkpoint sequence, not the C3 event count.
function observation(b,k,state,seq,previous,objects=ids(b)){
  const row=[domain,'OBSERVER',fp(k),b,objects,seq,previous,state,chain(b,state)];
  return [...row,sha(pack(row))];
}
const ref=(b,key,seq,head)=>[domain,'REFERENCE',fp(key),b,ids(b),seq,head];
// Public test roles only. Pins stand in for a separately supplied checkpoint.
// Synthetic checkpoint 41 is the predecessor. 42 is the sole expected successor.
// This test does NOT advance durable state. Re-read is idempotent, never a spend.
const fixtures=[
  {
    "observer": "baab7f6effe807547524756a88c6bc0973c738f9e8498943b6c8ac7df12455fe",
    "anchor": "b38641305eab42777b04f6d23588ff9d88bc6e055a5341d8c0ddae521f3831f2",
    "prev": "0354de178b6e46643d85daa6e56df4313750143668667b6c1399eeb73764efa0",
    "expected": "cec6489b40374bb7af8532b47ea080f0b1a73a52351eb816e2275aab4ad5bbda",
    "normal": "3303ef2fa1da93038952d0b768e24314ef81b1b7291e871519299fded2c4ea7702d27899229c3090f8b617a8455bed0a8c6ba6c7a72ce65b164c9cf35713a507",
    "alternate": "17de857741377bfcc4455999158a2029c6a8d5e2c91f4ad963a1713060e9a8b738138df7dc078df963cb966d5211113a10937177e19a0888f31f99b5f827a109",
    "stale": "14436dc54c94808981f4b5ad3109cf4a8716ed7164d1c9aa11b6e9dab6460274cef1506e95751194de3aea3104babb3107e3a2d7768e3d41e8d8c934a04ec701",
    "gap": "3694ec397d14b8b354408c02c0205190f90f830cf71212b273b6ef99073780a9fa0bf9e20d1db6fac6e3b87aaab8e86a03b742b5f24ab5587674a7d67100f505",
    "swapped": "04503610344606679ee58a0bb20dbbaa58e7356647e0548f822d50e7d61d7827af301c8dfbeed3a707530b8b16d4b125b703e197dcb61c5ac0eb6a3f9f294600",
    "reference": "cbb61d8b8857dfd19e2afe080d31e6503f20f95402fe1c4fd3485ca100c7e5f71c421676f9981d0d55da6b5c012f4e89ee58794c59366772130d3475599b1203",
    "divergent": "d4f5651e0456c6a807d741204113eba4b510aff9fa917f744d89df52fce128654aa7f632310041eaeb20e602cf9fe52932edb2a19e3dfc42baa1fefdef393e09",
    "old": "72025da6cf5619c60904578cb843a0f316056f711f9b5e5648b5a941706d59424c45436e6064353d25796b8ca90cad98123b06a458c06c2a3c8bf1028d861804"
  },
  {
    "observer": "2fecbdb13a2b439e0aeffdb1d409e202dbd3941adfb55a06ca14e65f1f5a0ed2",
    "anchor": "4abef3898e002f8f9770302eb313c011120f5587357545f35c027fedb19d28cc",
    "prev": "20407dea3342c37859dbb1f12fac8b3461c28ab3724792ef18f90d71a4b3c48e",
    "expected": "0532345e568b6c51bde4f94f99f1bad3f266d7303918cac832c8866b0a7f1b92",
    "normal": "9d5f8a28eead511487b54913892473bb12cd1b67bfa4c69eb460ce61d61a79d25604482364456f5011728b2951f2562022e8cd1650dc42b798653eac090b600e",
    "alternate": "a28d8b769bce9017de9fa83cfd1b663b40f6608baa73a6c5c976a4d61ea0a35474fd6459849bb33b5db0fc04883b2b7da175dfc5846e644110c1cd5ac639bb0e",
    "stale": "925ee7d70b103d2f602e3bb32e8fd67b915a3f682914ff70a6899129026de07ad130404060be140a33d1a9bdac6d02d91bbee20f0feecf0f60c6d684e969df04",
    "gap": "0306f09cfa6783da7a4f4fbf97c04f2755817bdae5a73ab6d7c743c4a2570b1dfd9b19e59429bb98d6af7171038d15f4ed7457cda9f245da242c8c35def6b303",
    "swapped": "3bc73a116e534a1a67ac2d43fc30d4901aa519ed73b93b963b0124ddeef3424d0d62fe782d4c72c4a43b6a33e4a137bd07b18f9b16074bb1b15208d8c1027106",
    "reference": "e79d1712b1dc28a528467c822fbe1071b4ffe2ebbf9927d05f2db40c6f212cfcd34c03364cc29604603e38a1db1ed8027d3bc67289662da7c83cad8bbf5e380c",
    "divergent": "1e50e09d47e4f49aa73dc6168f4168185cd055e74ee32d0b231c621118b028387b8fa4be8c4a436a9836a4afa9139a2c66ba55791d53d215076856e245fcb907",
    "old": "ca4704faa711e0171fd920302d7465c64d0b233d8d83529aac386ec95e99df32fbd3ac30c3bd2010edbca0686b700a3323cd0acea787e38e73bf103747922809"
  },
  {
    "observer": "6cdc412ab2ebf561a66494aba4c00daab276175fc4b3e79a7a7d9ad57b35bc9e",
    "anchor": "574ed12286bf884cba0a99a20f6d5cd05c98ddb6511e45b1054162cf370c7274",
    "prev": "85eb8bec59db7c3efa987a44037b56f9e0f14e3feb338a873745f04eec82097b",
    "expected": "3b0a7afeb45f092fcd718c01add02a34e75acf55d84172be24f5df6d72f858d2",
    "normal": "090a86219b22495251088e0b762fe3212e05b45207db10801d986681cd1780c08f2dc502fc485f8f89af313308721b289e9496d8d240eef111f15809941cb701",
    "alternate": "fdbe5b53aa7db817f44ce15ec6cbb939d8f6a3a8dfa9a92a49d7b9ff931eb73d390abba2ef970ee6b6c5d2fd8fb659294577086ae374854ec7bdab433c9aa602",
    "stale": "72c430f26aa907a1bb138750ed91b6e7b3e51b26fe6ea49b624059cf69f76572e1e53972c4ffc96fe218475ec4a46f92aede09de45211f45b4749a4bb8543405",
    "gap": "0acf18eb34d27d0511a13982834f226187c2c9ac4d59c8669c778e73249bdbce920b694f471df9df7718acafa0dd600924a20536c2f4cf33f5ebe700d2775506",
    "swapped": "d8d54976f2b1a22da4794142bb9bb593584edbf72ed8389875eb42b934fc4dad34430a1ad8170f878af11b6303477ffdc5872612f23e2964bfc2c61cc7efc60b",
    "reference": "4873955dfe686a1599e85893b7096dc36d885ecea8aeda7a128d3f2fc4a1151bc033a0227e042baddb29cf7fd92d2f582efc3388cc11a91031229b0aac7a150c",
    "divergent": "c7b8d17f8c6788cd143907baa99dd25b5134272c592f56b3a9f42c29f1fea05aa7ebe3eafcb932cd6fb4e0466031f25be90493743e8a2195e44b7ea5c935a106",
    "old": "85423d76d4ba6c966dad4c47b011a34b529915b33ccaf8364ee04e196e55c3d0f5d1966f61181faeb50bc0ebfe4f18c82355f7176a3e7c5848886ca27cd29f02"
  }
];
const keys=[...lanes.flatMap(l=>B[l].keys),...fixtures.flatMap(f=>[f.observer,f.anchor])];
assert.equal(new Set(keys).size,15);
function decode(s){
  if(typeof s!=='string'||s.length>4096||/[^\x20-\x7e]/.test(s)) return null;
  const v=JSON.parse(s);
  if(!Array.isArray(v)||v.length!==2||!Array.isArray(v[0])||!hex(v[1],128)||pack(v)!==s)return null;
  return v;
}
function check(lane,wire,checkpoint){
  try{
    const i=lanes.indexOf(lane);
    if(i<0)return stop('LANE');
    const b=bindings[i], f=fixtures[i];
    const v=decode(wire), a=decode(checkpoint);
    if(!a||!v)return stop('WIRE');
    const [x,s]=v,[y,t]=a;
    if(!ed(f.observer,pack(x),s))return stop('OBSERVER_SIGNATURE');
    if(!ed(f.anchor,pack(y),t))return stop('REFERENCE_SIGNATURE');
    if(x.length!==10||x[0]!==domain||x[1]!=='OBSERVER'||x[2]!==fp(f.observer)||
       pack(x[3])!==pack(b)||pack(x[4])!==pack(ids(b)))return stop('BINDING');
    if(!states.includes(x[7]))return stop('STATE');
    if(x[5]!==42||x[6]!==f.prev)return stop('CONTINUITY');
    if(pack(x)!==pack(observation(b,f.observer,x[7],42,f.prev)))return stop('CHAIN');
    if(sha(pack(y))!==f.expected)return stop('REFERENCE_PIN');
    if(pack(y)!==pack(ref(b,f.anchor,x[5],x[9])))return stop('HEAD');
    return stop('HISTORICAL_TEST_ONLY',x[7]);
  }catch{return stop('UNAVAILABLE');}
}
function run(){
  const cases={}; let total=0;
  const good=bindings.map((b,i)=>{
    const f=fixtures[i], x=observation(b,f.observer,states[i],42,f.prev);
    return [pack([x,f.normal]),pack([ref(b,f.anchor,42,x[9]),f.reference])];
  });
  for(const [i,b] of bindings.entries()){
    const l=b[0], f=fixtures[i], [w,r]=good[i], [other,otherRef]=good[(i+1)%3];
    const tests=cases[l]={};
    function test(name,verdict,v=w,a=r,historical=null,lane=l){
      const result=check(lane,v,a);
      assert.deepEqual(result,stop(verdict,historical),l+' '+name);
      assert.equal(result.gate,79); assert.equal(result.prior_effect,'UNKNOWN');
      assert(!result.authorized&&!result.dispatch&&!result.retry&&!result.qualified);
      tests[name]=result.historical||result.reason; total++;
    }
    test('normal','HISTORICAL_TEST_ONLY',w,r,states[i]);
    test('read_again','HISTORICAL_TEST_ONLY',w,r,states[i]);
    test('unknown_lane','LANE',w,r,null,'Q02');
    test('other_lane','OBSERVER_SIGNATURE',other,otherRef);
    test('other_reference','REFERENCE_SIGNATURE',w,otherRef);
    test('missing_reference','WIRE',w,null);
    test('noncanonical','WIRE',w+' ');
    test('extra_field','WIRE',w.slice(0,-1)+',0]');
    test('wrong_role','OBSERVER_SIGNATURE',r,w);
    test('unsigned_head','REFERENCE_SIGNATURE',w,pack([JSON.parse(r)[0],f.normal]));
    const obs=(state,seq=42,objects)=>observation(b,f.observer,state,seq,f.prev,objects);
    const fork=obs(states[(i+1)%3]), old=obs(states[i],41);
    const alternate=pack([fork,f.alternate]);
    test('signed_fork','HEAD',alternate);
    test('signed_fork_and_matching_signed_reference','REFERENCE_PIN',alternate,
      pack([ref(b,f.anchor,42,fork[9]),f.divergent]));
    test('signed_rollback','CONTINUITY',pack([old,f.stale]));
    test('old_signed_reference','REFERENCE_PIN',w,pack([ref(b,f.anchor,41,old[9]),f.old]));
    test('signed_gap','CONTINUITY',pack([obs(states[i],43),f.gap]));
    test('signed_swapped_ids','BINDING',pack([obs(states[i],42,ids(b).reverse()),f.swapped]));
    const mutate=(field,fn)=>{
      const envelope=JSON.parse(w);fn(envelope[0]);
      test('tamper_'+field,'OBSERVER_SIGNATURE',pack(envelope));
    };
    ['lane','boot','object','generation','attempt','request','domain'].forEach((name,n)=>
      mutate(name,x=>{x[3][n]=null;}));
    for(const k of [0,1,2,4,5,6,7,8,9])mutate('slot'+k,x=>{x[k]=null;});
  }
  return {...stop('OFFLINE_CASES_MATCHED'),platform:process.platform,node:process.version,
    openssl:process.versions.openssl,native:'not_run',external_provider:'absent',
    b2_signatures:12,projection_pins:3,distinct_public_keys:15,total,cases};
}
module.exports={check,run};
if(require.main===module || (module.id==='[stdin]' && process.argv[1]==='-')){
  if(process.argv.length>2)throw Error('fixture only; no CLI inputs');
  console.log(JSON.stringify(run()));process.exitCode=79;
}
