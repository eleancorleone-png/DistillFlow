# AMCIA-E04-R1 — Algebraic-geometric compression of representation choices
2026-12-22. Owner inspiration: 数形结合. Re-read vault 024 CCDI,034 AIF,045 CID,046 ECUS,047 MFU. Synthetic experiment, no real model calls, no independent review or novelty check.
Represent each candidate representation/method by (cost c, verified expected value v). For lambda>=0 maximize v-lambda*c. Dominated points removable; upper concave hull vertices preserve maximum for all lambda>=0: linear functional at a convex combination cannot exceed max of endpoints. Collinear points can be removed if only optimum value matters. Hull edge slope gives switching price. This is standard convex geometry, not a new theorem or arithmetic tensor geometry. Hard budget c<=B instead requires Pareto frontier: e.g. (1,1),(2,2),(3,5), middle point below chord yet best at B=2. Do not remove it for hard budget. Uncertain value, multiple objectives, learning and switching costs not covered. Candidate scores synthetic, no measured intelligence or runtime gains.
Actual deterministic JS experiment: 200 sets of 100 points, 101 lambda values per set. Exact integer scores. Results {"total":20000,"front":852,"kept":688,"checks":20200,"bad":0}. Candidate compression is not total computational savings; sorting/build costs and validation matter.
Reproduction:
```js
let seed=20261222;function rnd(){seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296}
let total=0,kept=0,checks=0,bad=0,front=0;
for(let t=0;t<200;t++){
 let P=Array.from({length:100},(_,i)=>({c:1+Math.floor(rnd()*100),v:Math.floor(rnd()*101),i}));
 P.sort((a,b)=>a.c-b.c||b.v-a.v||a.i-b.i);
 let Q=[],best=-1;for(let p of P)if(p.v>best){Q.push(p);best=p.v}
 let H=[];for(let p of Q){while(H.length>=2){let a=H[H.length-2],b=H[H.length-1];if((b.c-a.c)*(p.v-b.v)<(b.v-a.v)*(p.c-b.c))break;H.pop()}H.push(p)}
 total+=P.length;front+=Q.length;kept+=H.length;
 for(let k=0;k<=100;k++){let score=p=>100*p.v-k*p.c;let a=Math.max(...P.map(score)),b=Math.max(...H.map(score));checks++;if(a!==b)bad++}
}
console.log({total,front,kept,checks,bad});
```
Next: combine E03 posterior uncertainty and geometry; use confidence regions and retain potentially optimal candidates, test active measurement under budget. Preserve original candidate records and ties when needed. No product change.