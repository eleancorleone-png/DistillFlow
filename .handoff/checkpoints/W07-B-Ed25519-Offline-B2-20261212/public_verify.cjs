'use strict';
// W07 B2 | Synthetic public-only known-answer chain. No signing API,
// authentication, trigger, consumption, trusted registry, or B1 wire adapter.
// node public_verify.cjs  (offline; no external modules)
// RFC 8032 section 7.1 TEST 1; https://www.rfc-editor.org/rfc/rfc8032#section-7.1
// https://nodejs.org/api/crypto.html#cryptoverifyalgorithm-data-key-signature-callback
const {verify,createPublicKey,createHash} = require('node:crypto');
const fixtures = {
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
// Frozen TEST_ONLY key slots: registration, warrant, revocation.
// Two readbacks use the same revoker but DIFFERENT challenges.
// The private half of the nine ephemeral fixture keys was never exported.
const lanes=Object.keys(fixtures);
const hash=s=>createHash('sha256').update(s).digest('hex');
const fingerprint=raw=>hash(Buffer.from(raw,'hex'));
const keyIndex=[0,1,2,2];
const hex=(s,n)=>typeof s==='string' && s.length===n && /^[a-f0-9]+$/.test(s);
function ed(raw,body,sig){
  if(!hex(raw,64)||!hex(sig,128)||typeof body!=='string'||body.length>4096||
     /[^\x20-\x7E]/.test(body)) return false;
  const key=createPublicKey({format:'jwk',key:{kty:'OKP',crv:'Ed25519',
    x:Buffer.from(raw,'hex').toString('base64url')}});
  return verify(null,Buffer.from(body,'ascii'),key,Buffer.from(sig,'hex'));
}
// Payload is an exact positional JSON tuple with no insignificant whitespace:
// test domain, lane, stage index, pinned key digest, host, boot, manifest,
// object, generation, nonce, attempt, stage challenge, inclusive start,
// exclusive deadline, use limit, revocation ordinal, head, synthetic tick,
// state, consumed, previous envelope digest (stage 0: enrollment reference).
// Hash references are synthetic labels, NOT hashes of real host objects.
// Previous envelope = canonical JSON [exact-body-string, lowercase-signature].
function known(lane){
  const {keys,signatures}=fixtures[lane];
  const messages=[];
  keyIndex.forEach((slot,n)=>{
    const body=JSON.stringify(['DF6/W07/B2/TEST_ONLY/v1',lane,n,fingerprint(keys[slot]),
      hash(lane+' host'),hash(lane+' boot'),hash(lane+' manifest'),hash(lane+' object'),
      hash(lane+' generation'),hash(lane+' nonce'),hash(lane+' attempt'),hash(lane+' challenge '+n),
      10,30,1,5,hash(lane+' head'),10+n,'current',false,
      n===0 ? hash(lane+' enrollment') : hash(JSON.stringify(messages[n-1]))]);
    messages.push([body,signatures[n]]);
  });
  return messages;
}
const stop=(reason,checked=0)=>Object.freeze({reason,checked,authenticated:false,
  authorized:false,consume:false,effect:false,retry:false,qualified:false});
function check(lane,wire,now){
  if(!lanes.includes(lane)) return stop('LANE');
  if(typeof wire!=='string' || wire.length>16384 || /[^\x20-\x7e]/.test(wire)) return stop('WIRE');
  let records;
  try{records=JSON.parse(wire);}catch{return stop('WIRE');}
  if(!Array.isArray(records)||records.length!==4||!records.every(r=>Array.isArray(r)&&r.length===2&&
      typeof r[0]==='string'&&r[0].length<=4096&&hex(r[1],128))||JSON.stringify(records)!==wire)
    return stop('WIRE');
  try{
    const expected=known(lane);
    for(let i=0;i<records.length;i++){
      const [body,sig]=records[i];
      let row;
      try{row=JSON.parse(body);}catch{return stop('BODY',i);}
      if(!Array.isArray(row)||row.length!==21||row[0]!=='DF6/W07/B2/TEST_ONLY/v1'||
          row[1]!==lane||row[2]!==i) return stop('DOMAIN',i);
      // Neither key material nor algorithm selection comes from the message.
      const raw=fixtures[lane].keys[keyIndex[i]];
      if(row[3]!==fingerprint(raw))return stop('UNKNOWN_PIN',i);
      if(!ed(raw,body,sig))return stop('BAD_SIGNATURE',i);
      if(i && row[20]!==hash(JSON.stringify(records[i-1])))return stop('CHAIN',i+1);
      // Deliberately reject any NOT precisely known content, even if signed.
      if(body!==expected[i][0])return stop('CONTENT_NOT_PINNED',i+1);
    }
  }catch{return stop('CRYPTO_UNAVAILABLE');}
  // This known answer covers one read tick only; not a freshness service.
  if(!Number.isSafeInteger(now)||now!==13)return stop('CLOCK',4);
  return stop('FOUR_TEST_SIGNATURES_VERIFIED_HOLD',4);
}
function run(){
  const rfcPublic='d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a';
  const rfcSig='e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e065224901555fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b';
  if(!ed(rfcPublic,'',rfcSig)||ed(rfcPublic,'X',rfcSig))throw Error('RFC 8032 TEST 1');
  if(new Set(lanes.flatMap(l=>fixtures[l].keys)).size!==9)throw Error('fixture key separation');
  const counts={};
  for(const lane of lanes){
    let n=0;
    const vector=known(lane);
    function expect(reason,records=vector,checked=0,now=13){
      const v=check(lane,typeof records==='string'?records:JSON.stringify(records),now);
      if(v.reason!==reason||v.checked!==checked||
          ['authenticated','authorized','consume','effect','retry','qualified'].some(k=>v[k]!==false))
        throw Error(lane+' case '+n+':'+JSON.stringify(v));
      n++;
    }
    expect('FOUR_TEST_SIGNATURES_VERIFIED_HOLD',vector,4);
    expect('CLOCK',vector,4,30);
    expect('CLOCK',vector,4,12);
    expect('WIRE',JSON.stringify(vector)+'\n');
    expect('WIRE',vector.slice(0,-1));
    expect('DOMAIN',known(lanes[(lanes.indexOf(lane)+1)%3]));
    for(let i=0;i<4;i++){
      const [body,sig]=vector[i];
      const mutate=(b=body,s=sig)=>vector.map((r,j)=>i===j?[b,s]:r);
      const field=(k,v)=>{const row=JSON.parse(body);row[k]=v;return mutate(JSON.stringify(row));};
      expect('DOMAIN',field(1,'Q02'),i);
      expect('DOMAIN',field(2,(i+1)%4),i);
      expect('UNKNOWN_PIN',field(3,'0'.repeat(64)),i);
      expect('WIRE',mutate(body,sig.slice(1)));
      expect('BAD_SIGNATURE',mutate(' '+body),i);
      expect('BAD_SIGNATURE',mutate(body,(sig[0]==='0'?'1':'0')+sig.slice(1)),i);
      expect('BAD_SIGNATURE',mutate(body,vector[(i+1)%4][1]),i);
      for(let k=4;k<=20;k++)expect('BAD_SIGNATURE',field(k,null),i);
    }
    counts[lane]=n;
  }
  return {rfcChecks:2,keySeparation:1,counts,total:3+Object.values(counts).reduce((a,b)=>a+b,0),
    signedFixtureRecords:12,authorized:false,qualified:false};
}
module.exports={check,run};
if(require.main===module)console.log(JSON.stringify(run()));
