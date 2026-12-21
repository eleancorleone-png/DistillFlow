# AMCIA-E03-R1 — Bayesian learning of exploration and solving capacity
2026-12-22. Synthetic computation; real engineering and independent review NOT_RUN.
Re-read vault 028 CPE,030 CUR,032 PCS,035 CNIA,042 ACPN,048 NCP/ACI. Combine capability hypotheses, external verification and reusable decision assets. No claim of model self-awareness or parameter improvement.
Model: latent p~Beta(a,b), r~Beta(c,d), independent; conditional iid attempts, known q after discovery, equal costs, terminal success. After i solve failures and j discovery failures, predictive p=a/(a+b+i), r=c/(c+d+j). F(n,i,j)=min((1-p)F(n-1,i+1,j),r(1-q)^(n-1)+(1-r)F(n-1,i,j+1)); F(0,i,j)=1. Discovery commits to new route; q may be below old latent p, so this is a restricted policy model, not unrestricted optimality. Complexity O(N^2) reachable states from root. Compare frozen prior-mean policy evaluated under same Bayesian predictive distribution, and solve-only. Optimal weak dominance follows by Bellman induction; not empirical intelligence improvement.
Actual executed results:
```json
{
  "cases": 972,
  "violations": 0,
  "improved": 511,
  "meanGain": 0.008345358304294028,
  "maxGain": 0.10198826205327172,
  "example": {
    "optimal": 0.8869487905892203,
    "fixed": 0.8497194548455989,
    "base": 0.7894736842105263,
    "first": "explore",
    "states": 55
  }
}
```
Reproduce using Node:
```js
function experiment(a,b,c,d,q,N){
 const memo=new Map();
 function F(n,i,j){if(!n)return 1;let key=[n,i,j].join(",");if(memo.has(key))return memo.get(key).v;let p=a/(a+b+i),r=c/(c+d+j),s=(1-p)*F(n-1,i+1,j),e=r*(1-q)**(n-1)+(1-r)*F(n-1,i,j+1);let v=Math.min(s,e);memo.set(key,{v,action:e<s?"explore":"solve"});return v}
 const fixed=[1],act=["stop"];let p=a/(a+b),r=c/(c+d);for(let n=1;n<=N;n++){let s=(1-p)*fixed[n-1],e=r*(1-q)**(n-1)+(1-r)*fixed[n-1];fixed.push(Math.min(s,e));act.push(e<s?"explore":"solve")}
 function evalPolicy(n,i,j){if(!n)return 1;let p=a/(a+b+i),r=c/(c+d+j);return act[n]==="solve"?(1-p)*evalPolicy(n-1,i+1,j):r*(1-q)**(n-1)+(1-r)*evalPolicy(n-1,i,j+1)}
 let base=1;for(let i=0;i<N;i++)base*=1-a/(a+b+i);
 return {optimal:1-F(N,0,0),fixed:1-evalPolicy(N,0,0),base:1-base,first:memo.get([N,0,0].join(",")).action,states:memo.size}
}
let rows=[];for(let a of [1,2,5])for(let b of [1,4,9])for(let c of [1,2,5])for(let d of [1,4,9])for(let q of [.5,.8,.95])for(let N of [3,5,10,20])rows.push(experiment(a,b,c,d,q,N));
console.log({cases:rows.length,violations:rows.filter(x=>x.optimal+1e-12<Math.max(x.fixed,x.base)).length,improved:rows.filter(x=>x.optimal>x.fixed+1e-12).length,meanGain:rows.reduce((s,x)=>s+x.optimal-x.fixed,0)/rows.length,maxGain:Math.max(...rows.map(x=>x.optimal-x.fixed)),example:experiment(2,8,1,2,.8,10)});
```
Grid is deterministic, not representative sample; no external model calls. Floating point tolerance 1e-12; no exact arithmetic or independent implementation. Unknown probabilities are not unknown candidate structures; next investigate discovery yielding multiple candidate methods, learning across tasks, calibrated priors, nonstationarity, E01 evidence constraints. No product changes or spending.