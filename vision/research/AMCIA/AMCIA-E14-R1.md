# AMCIA-E14-R1 — Indexed invariant activation
2026-12-22. Owner red/green bean analogy. Fresh fixed seeded 600 affine targets before library construction, depth 1..7. Three arms primitive BFS, expanded BFS with post-composition divisibility pruning, expanded BFS grouped by slope and preselecting compatible groups. Exact BigInt coefficient equality, 500 abstract work units per task; each attempted composition and each group lookup charged one unit. Actual {"results":[[503,89351],[497,92009],[472,104655]],"groups":9,"library":23} (pairs success,total work). Index changes candidate ordering; not isolated speed comparison. All nonzero integer slopes, divisibility necessary; grouping loses no compatible operation, no fallback needed in this restricted domain. Index construction, modulo costs, primitive execution and memory not measured; no real model or AEM integration, independent review, or product change. No extra spend. Not direct E13 replication (new targets, immediate goal check, depth). No general semantic routing claim.
Reproduce Node:
```js
let seed=141222;function rnd(){seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296}
const ops=[[1n,1n],[2n,0n],[3n,0n],[1n,-1n],[-1n,0n]],key=p=>p.join(","),compose=(p,q)=>[q[0]*p[0],q[0]*p[1]+q[1]];
let targets=[];for(let t=0;t<600;t++){let p=[1n,0n];for(let j=0;j<1+t%7;j++)p=compose(p,ops[Math.floor(rnd()*5)]);targets.push(p)}
let lib=[...new Map([...ops,...ops.flatMap(a=>ops.map(b=>compose(a,b)))].map(p=>[key(p),p])).values()];
let index=new Map();for(let a of lib){let k=a[0].toString();if(!index.has(k))index.set(k,[]);index.get(k).push(a)}
function run(t,mode){let q=[[1n,0n,0]],seen=new Set(["1,0"]),cost=0;for(let i=0;i<q.length;i++){let [a,b,d]=q[i];if(a===t[0]&&b===t[1])return [1,cost];if(d===7)continue;let l=mode===0?ops:lib;if(mode===2){l=[];for(let [k,v] of index){if(cost===500)return [0,cost];cost++;if(t[0]%(a*BigInt(k))===0n)l.push(...v)}}for(let op of l){if(cost===500)return [0,cost];cost++;let z=compose([a,b],op);if(mode!==0&&t[0]%z[0]!==0n)continue;if(key(z)===key(t))return [1,cost];if(!seen.has(key(z))){seen.add(key(z));q.push([...z,d+1])}}}return [0,cost]}
let results=[0,1,2].map(m=>targets.reduce((s,t)=>{let [ok,c]=run(t,m);return [s[0]+ok,s[1]+c]},[0,0]));
console.log({results,groups:index.size,library:lib.length})
```