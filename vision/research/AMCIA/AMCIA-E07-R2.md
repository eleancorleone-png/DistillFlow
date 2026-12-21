# AMCIA-E07-R2 — Matched hidden validity and cognitive primitives
2026-12-22. Owner inspirations microscopic world, quantum mechanics, cells, minimal units. Re-read vault 032,044,048. Analogy only, no quantum or biological mechanism claim.
500 seeded DAGs, six initial types, ten unique producer rules, budget 10, each attempt cost 2–4 including abstract verification unit. All three policies see same prerequisite graph and costs; validity revealed only upon execution. Direct only, cheapest ready target priority, target ancestor restricted cheapest ready. Independent algorithmic oracle enumerates all 1024 subsets in topological order with true validity, not independent reviewer. Actual {"totals":[76,123,211],"oracle":211,"violations":0,"chain":135}. No planning overhead, alternative producers, held-out compositions or negative coordination effects; thus partial R2, not full S01. Different graph parameters from R1, not direct replication. For unique producers, target ancestor closure is necessary; if valid and affordable, any topological execution succeeds. This explains oracle equality if observed, not general intelligence gain.
New hypothesis: cognitive primitive is relative to interface, verifier and cost, not universal smallest unit. Hierarchical composition can hide internal complexity only while contracts hold. Example same A,B,C primitives and two rules: A+B->D,D+C->T versus A+B->D,A+C->E; target T reachable only first, despite equal counts. Study granularity tradeoff between reuse, interface overhead, verification and discovery; preserve open-ended generation separately. Next real bounded task pilot or alternative producer/negative interaction test, no product change or spend.
Reproduce Node:
```js
let seed=81222;function rnd(){seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296}
let totals=[0,0,0],oracle=0,violations=0,chain=0;
for(let t=0;t<500;t++){
 let R=Array.from({length:10},(_,i)=>({out:6+i,req:[...new Set([Math.floor(rnd()*(6+i)),Math.floor(rnd()*(6+i))])],cost:2+Math.floor(rnd()*3),valid:rnd()>.2}));
 let B=10,target=15,base=new Set([0,1,2,3,4,5]);
 function run(mode){let S=new Set(base),used=new Set(),b=B;while(!S.has(target)){let ready=R.filter(r=>!used.has(r.out)&&r.cost<=b&&r.req.every(x=>S.has(x)));let need=new Set();function visit(x){if(S.has(x)||need.has(x))return;need.add(x);let r=R[x-6];if(r)r.req.forEach(visit)}visit(target);if(mode===0)ready=ready.filter(r=>r.out===target);if(mode===2)ready=ready.filter(r=>need.has(r.out));ready.sort((a,b)=>Number(b.out===target)-Number(a.out===target)||a.cost-b.cost||a.out-b.out);if(!ready.length)break;let r=ready[0];used.add(r.out);b-=r.cost;if(r.valid)S.add(r.out)}return S.has(target)}
 let possible=false;for(let mask=0;mask<1024;mask++){let S=new Set(base),cost=0;for(let i=0;i<10;i++)if(mask>>i&1){let r=R[i];cost+=r.cost;if(r.valid&&r.req.every(x=>S.has(x)))S.add(r.out)}if(cost<=B&&S.has(target)){possible=true;break}}
 oracle+=Number(possible);let results=[0,1,2].map(run);results.forEach((v,i)=>{totals[i]+=Number(v);if(v&&!possible)violations++});chain+=Number(results[2]&&!results[0]);
}
console.log({totals,oracle,violations,chain});
```