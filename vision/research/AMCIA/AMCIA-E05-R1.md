# AMCIA-E05-R1 — Certified active boundary search
2026-12-22. Owner inspirations topology, game theory, Nash equilibrium. Re-read vault 004,028,042,044,047. Synthetic experiment only.
Finite metric space, deterministic exact observations, known Lipschitz constant L. U(x)=min_j(f(x_j)+L d(x,x_j)), lower incumbent B=max_j f(x_j). U bounds all compatible functions; prune U<B, certify optimum value if max U<=B (ties may remain). U itself is L-Lipschitz and matches observations, hence pointwise tight worst-case upper envelope. Search highest U is optimistic heuristic, not proven optimal query policy. Superlevel set {U>B} can have disconnected components; retain all until evidence excludes. This is metric geometry and elementary connectivity, not a new topology theorem. Worst-case envelope resembles robust optimization, not Nash equilibrium.
500 seeded synthetic 60-point line landscapes, max of three cones with slope 3, 12 observations maximum including point 0. Compare nearest-unobserved (tie index, effectively left-to-right), farthest-first coverage, upper-envelope search. Actual results {"meanRegret":[29.9,3.844,0],"exact":[108,115,500],"bad":0}. Baselines not comprehensive; known L and noiseless observations favorable, no real intelligence measurement. If L underestimated pruning unsafe; without structural assumptions unobserved point can hide arbitrary peak. Future: graph metric with disconnected components, uncertain L, noisy observations, multiple objectives, cooperative games for multi-agent complementary skills. No product change, external calls or independent review.
Reproduce Node:
```js
let seed=51222;function rnd(){seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296}
let sums=[0,0,0],counts=[0,0,0],bad=0;const N=60,L=3;
for(let t=0;t<500;t++){
 const peaks=Array.from({length:3},()=>[Math.floor(rnd()*N),30+Math.floor(rnd()*71)]);
 const f=Array.from({length:N},(_,i)=>Math.max(0,...peaks.map(([x,h])=>h-L*Math.abs(i-x))));
 const optimum=Math.max(...f);
 for(let mode=0;mode<3;mode++){
  let seen=new Map([[0,f[0]]]);
  while(seen.size<12){
   let best=Math.max(...seen.values()),u=f.map((_,i)=>Math.min(...Array.from(seen,([j,v])=>v+L*Math.abs(i-j))));
   if(u.some((v,i)=>v<f[i]))bad++;
   let cand=Array.from({length:N},(_,i)=>i).filter(i=>!seen.has(i));
   if(mode===0)cand.sort((a,b)=>Math.min(...Array.from(seen.keys(),j=>Math.abs(a-j)))-Math.min(...Array.from(seen.keys(),j=>Math.abs(b-j)))||a-b);
   if(mode===1)cand.sort((a,b)=>Math.min(...Array.from(seen.keys(),j=>Math.abs(b-j)))-Math.min(...Array.from(seen.keys(),j=>Math.abs(a-j)))||a-b);
   if(mode===2){cand.sort((a,b)=>u[b]-u[a]||a-b);if(u[cand[0]]<=best)break}
   seen.set(cand[0],f[cand[0]]);
  }
  let regret=optimum-Math.max(...seen.values());sums[mode]+=regret;counts[mode]+=Number(regret===0);
 }
}
console.log({meanRegret:sums.map(x=>x/500),exact:counts,bad});
```