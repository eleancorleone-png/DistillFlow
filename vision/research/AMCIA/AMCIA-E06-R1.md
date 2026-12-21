# AMCIA-E06-R1 — Cognitive portfolio and ecological complementarity
2026-12-22. Owner inspiration finance and biology. Re-read vault 038 IDR,042 ACPN,048 CI/CNE. Synthetic only, no real model evaluation or independent review.
For a task distribution w_j and conditional independent success probabilities p_ij, coalition value V(S)=sum_j w_j[1-product_i in S(1-p_ij)]. Marginal contribution Delta_i(S)=sum_j w_j p_ij product_k in S(1-p_kj). Nonnegative and decreasing with S inclusion, hence monotone submodular. Greedy equal-cost k selection has standard 1-(1-1/k)^k approximation to optimum by residual-gap induction. More generally V(S)=Pr(union success events) is submodular even with correlated outcomes, but product estimator invalid; joint failure observations required. Synergistic sequential collaboration requiring both agents may violate submodularity: V(A)=V(B)=0,V(AB)=1. Verification errors, costs and coordination excluded. Portfolio analogy not financial advice; ecological analogy not biological proof.
Actual 500 seeded synthetic populations, 12 agents, 8 task types, 3 selected; specialization imposed, conditional independence, exact profiles known, 120 sampled task types for selection and 120 fresh task types for evaluation (same distribution, not novel types). Compare top three individual scores, marginal greedy, exhaustive 220 triples. Expected probabilities computed, not sampled actual successes. Results {"train":[0.7193127753382736,0.7431301154142751,0.7438051350974066],"test":[0.7102019577435651,0.736547869110405,0.737275484016884],"gains":322}. No claim of actual model gain. Next: correlated failure and complementary prerequisite coalitions, compare coverage vs synergy and communication costs. No product change.
Reproduce Node:
```js
let seed=622;function rnd(){seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296}
let sum=[0,0,0],hold=[0,0,0],gains=0;
for(let t=0;t<500;t++){
 const n=12,m=8,profiles=Array.from({length:n},(_,i)=>Array.from({length:m},(_,j)=>.05+.8*rnd()*(i%3===j%3?1:.35)));
 const train=Array.from({length:120},()=>Math.floor(rnd()*m)),test=Array.from({length:120},()=>Math.floor(rnd()*m));
 const score=(S,D)=>D.reduce((a,j)=>a+1-S.reduce((b,i)=>b*(1-profiles[i][j]),1),0)/D.length;
 const rank=Array.from({length:n},(_,i)=>i).sort((a,b)=>score([b],train)-score([a],train)||a-b);
 const top=rank.slice(0,3),greedy=[];for(let k=0;k<3;k++)greedy.push(rank.filter(i=>!greedy.includes(i)).sort((a,b)=>score([...greedy,b],train)-score([...greedy,a],train)||a-b)[0]);
 let opt=[],best=-1;for(let i=0;i<n;i++)for(let j=i+1;j<n;j++)for(let k=j+1;k<n;k++){let s=score([i,j,k],train);if(s>best){best=s;opt=[i,j,k]}}
 [top,greedy,opt].forEach((S,i)=>{sum[i]+=score(S,train);hold[i]+=score(S,test)});gains+=Number(score(greedy,test)>score(top,test)+1e-12);
}
console.log({train:sum.map(x=>x/500),test:hold.map(x=>x/500),gains});
```