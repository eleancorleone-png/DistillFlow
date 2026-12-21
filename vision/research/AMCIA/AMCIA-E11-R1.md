# AMCIA-E11-R1 — Residual-driven method extension
2026-12-22. Return from X01. New controlled regime-change family, not replay of E10 original failures. Quadratic recurrence residual becomes constant k after index 8. Researcher supplied third difference and constant residual hypothesis; program detects nonzero stable residual in 20 training cases (k=1..3), enables parameterized extension, tests 200 fresh sequences (100 unchanged,100 k=4..8), same 12 observations for both fixed quadratic and expanded predictor, 12 held-out terms. Actual {"learned":true,"base":100,"expanded":200,"wrong":0}. This is bounded parameter transfer, not autonomous invention. Adversarial counterexample: change k again at index 12, identical prefix but prediction fails; no universal applicability. E10 original ramp residual not tested; future test higher differences and competing hypotheses. No independent review, real model comparison, full cost measurement, or product changes. No extra spend.
Reproduce:
```js
let seed=11222;function rnd(){seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296}
function seq(k){let a=[1+Math.floor(rnd()*9),1+Math.floor(rnd()*9),1+Math.floor(rnd()*9)];for(let i=3;i<24;i++)a.push(3*a[i-1]-3*a[i-2]+a[i-3]+(i>=8?k:0));return a}
function fit(a){let d=a.slice();for(let j=0;j<3;j++)d=d.slice(1).map((v,i)=>v-d[i]);return d.slice(-4).every(v=>v===d.at(-1))?d.at(-1):null}
let learned=false;for(let i=0;i<20;i++){let a=seq(1+i%3);if(fit(a.slice(0,12))!==null&&fit(a.slice(0,12))!==0)learned=true}
let base=0,expanded=0,wrong=0;for(let i=0;i<200;i++){let a=seq(i%2?4+Math.floor(rnd()*5):0),prefix=a.slice(0,12);for(let mode=0;mode<2;mode++){let b=prefix.slice(),k=mode&&learned?fit(b):0;if(k===null)continue;while(b.length<24)b.push(3*b.at(-1)-3*b.at(-2)+b.at(-3)+k);let ok=b.every((v,j)=>v===a[j]);if(mode){expanded+=Number(ok);wrong+=Number(!ok)}else base+=Number(ok)}}
console.log({learned,base,expanded,wrong})
```