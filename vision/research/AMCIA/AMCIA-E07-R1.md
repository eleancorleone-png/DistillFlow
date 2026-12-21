# AMCIA-E07-R1 — Typed cognitive building blocks and open composition
Owner inspiration: childhood LEGO free construction versus instructions. Re-read vault 004,032,042,048. S01 follow-up preliminary synthetic experiment, not full planned matched test.
Represent primitives as types, rules as directed prerequisite hyperedges, closure C(S)=least fixed point of S union enabled valid outputs. Goal-driven backward chaining vs open forward construction. Novel reachable types relative to base do not imply novel knowledge or real intelligence. Unique producer per output and acyclic graph make dependency closure necessary and sufficient under additive execution cost; shared prerequisites counted once. No general optimality for multiple producers.
500 seeded graphs, 8 primitives, 12 rules, 9 cost units. Actual results {"stats":[{"pass":75,"cost":181,"falseAccept":0},{"pass":154,"cost":3466,"falseAccept":0},{"pass":278,"cost":1299,"falseAccept":0},{"pass":278,"cost":1299,"falseAccept":0}],"novel":203,"random":2022,"open":2494}. Modes 0 direct only, 1 ready cheapest with target priority, 2 dependency planner, 3 duplicate planner (not independent oracle). Planner and open validity-first have privileged validity labels; other policies do not use them. Thus comparison is confounded, not matched-information evidence; no independent oracle, negative coordination interactions, held-out composition or measured planning cost. falseAccept field initialized but not independently measured; do not claim verification accuracy. Open construction counts reachable new types, not usefulness. Random baseline samples ready rules. Next R2 must hide validity equally, use independent exhaustive oracle, count discovery and validation, test transfer and negative interactions. No product changes or real model calls.
Reproduce Node:
```js
let seed=71222;function rnd(){seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296}
let stats=Array.from({length:4},()=>({pass:0,cost:0,falseAccept:0})),novel=0,open=0,random=0;
for(let t=0;t<500;t++){
 let rules=Array.from({length:12},(_,i)=>({out:8+i,req:[...new Set([Math.floor(rnd()*(8+i)),Math.floor(rnd()*(8+i))])],valid:rnd()>.15,cost:1+Math.floor(rnd()*3)}));
 let target=19,B=9,base=new Set(Array.from({length:8},(_,i)=>i));
 function plan(x,S,vis=new Set()){if(S.has(x))return [];let r=rules[x-8];if(!r||!r.valid||vis.has(x))return null;let T=new Set(S),P=[];for(let y of r.req){let q=plan(y,T,new Set([...vis,x]));if(q===null)return null;for(let z of q){if(!T.has(z.out)){P.push(z);T.add(z.out)}}}return [...P,r]}
 let oracle=plan(target,base),feasible=oracle!==null&&oracle.reduce((s,r)=>s+r.cost,0)<=B;novel+=Number(feasible&&oracle.length>1);
 for(let mode=0;mode<4;mode++){let S=new Set(base),cost=0,used=new Set();
 while(!S.has(target)){let ready=rules.filter(r=>!used.has(r.out)&&r.req.every(x=>S.has(x))&&cost+r.cost<=B);let r;
 if(mode===0)r=ready.find(r=>r.out===target);
 if(mode===1)r=ready.sort((a,b)=>Number(b.out===target)-Number(a.out===target)||a.cost-b.cost||a.out-b.out)[0];
 if(mode>=2){let p=plan(target,S);if(p&&p.reduce((s,r)=>s+r.cost,0)<=B-cost)r=p[0]}
 if(!r)break;used.add(r.out);cost+=r.cost;if(r.valid)S.add(r.out)}
 stats[mode].pass+=Number(S.has(target));stats[mode].cost+=cost;
 }
 for(let mode=0;mode<2;mode++){let S=new Set(base),cost=0,used=new Set();while(true){let ready=rules.filter(r=>!used.has(r.out)&&r.req.every(x=>S.has(x))&&cost+r.cost<=B);if(!ready.length)break;let r=mode===0?ready[Math.floor(rnd()*ready.length)]:ready.sort((a,b)=>Number(b.valid)-Number(a.valid)||a.cost-b.cost||a.out-b.out)[0];used.add(r.out);cost+=r.cost;if(r.valid)S.add(r.out)}if(mode===0)random+=S.size-8;else open+=S.size-8}
}
console.log({stats,novel,random,open});
```