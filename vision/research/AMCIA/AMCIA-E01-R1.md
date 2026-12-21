# AMCIA-E01 — 最小调查成本求解：R1研究与复现归档

日期：2026-12-22；Owner批准固定归档。关联 DF-IDEA-20261222-001、031–038、042–048。状态：合成计算复现通过；真实工程验证 NOT_RUN；独立第三方复现 NOT_RUN。

## 研究思想与长期归档规则
现实意图→数学表示→约束与求解→现实验证→参数化方法资产→自举。模型发现新变量、程序求解已知空间；数学化可能同时降低任务智能需求及激发模型能力，均待对照验证。保留原始灵感、数学假设、代码、参数、结果、失败、适用域及后续方向；不覆盖历史，不将理论或合成结果当作真实验收。vision-archive 独立研究线，不修改产品主线。

## 179启发案例
据Owner转述，原机远程连接只读、Codex登录未确认，本轮未调用模型。原机Codex仅候选解。以模型、环境、接口、授权、数据版本、验证为变量，使用三值证据、约束传播及信息价值选择调查；开放空间由模型发现新变量。此处未重新核实179最新状态，未执行真实接入。普通张量表示不等于算术张量几何；后者迁移尚无严格映射。

## E01模型
G=(ABC)∨(ADE)∨(DF)∨(EG)。七个独立Bernoulli条件，调查无误、成本固定，候选封闭。状态未知/真/假。V(s)=min_i[c_i+p_i V(s_i^+)+(1-p_i)V(s_i^-)]；任一路线全真或所有路线均被否定时终止，成本0。有限状态动态规划（已知数学方法，不宣称原创）。同分按变量索引排序，基线共享优先仅统计仍存活路线。

## 实际复现结果
本次通过JavaScript执行环境穷举128种世界，按概率加权；四策略均128/128正确。下列数值为本次执行结果（四舍五入）。

|策略|预期成本|预期次数|
|---|---:|---:|
|逐路线|6.672925|3.871375|
|低成本优先|7.180925|4.454375|
|存活路线共享条件优先|7.107975|4.116525|
|动态规划|5.672700|3.226350|

根节点选择D；缓存1045个非终止状态（含策略模拟期间查询）。概率质量约1。最优成本比逐路线降低14.9893%左右，调查次数降低16.6614%左右。先前聊天声称Python已执行、1816状态、共享策略7.124375/4.4261，缺执行证据且本次未复现，保留为历史未核验陈述，不作为实测。此处是重新实现而非原Python复现；未做独立第三方审查。

## 可复现代码
将以下代码保存为 e01.js，使用 node e01.js 运行，无第三方依赖。

```js
const R=[[0,1,2],[0,3,4],[3,5],[4,6]],p=[.65,.55,.7,.6,.5,.7,.55],c=[2,1,2,1,2,3,2];
const memo=new Map();
function live(s){return R.filter(r=>r.every(i=>s[i]!==0))}
function terminal(s){const l=live(s);return l.some(r=>r.every(i=>s[i]===1))?1:!l.length?0:-1}
function opt(s){if(terminal(s)!==-1)return [0,-1];let k=s.join(",");if(memo.has(k))return memo.get(k);let best=[Infinity,-1];for(const i of [...new Set(live(s).flat())].sort((a,b)=>a-b)){if(s[i]!==-1)continue;let a=s.slice(),b=s.slice();a[i]=1;b[i]=0;let v=c[i]+p[i]*opt(a)[0]+(1-p[i])*opt(b)[0];if(v<best[0]-1e-12)best=[v,i]}memo.set(k,best);return best}
const initial=Array(7).fill(-1);let root=opt(initial);let results=[];
for(let mode=0;mode<4;mode++){let cost=0,count=0,correct=0,mass=0;for(let mask=0;mask<128;mask++){let x=p.map((_,i)=>(mask>>i)&1),w=x.reduce((a,b,i)=>a*(b?p[i]:1-p[i]),1),s=initial.slice(),n=0,k=0;while(terminal(s)===-1){let l=live(s),u=[...new Set(l.flat())].filter(i=>s[i]===-1);let i=mode===0?l[0].find(i=>s[i]===-1):mode===1?u.sort((a,b)=>c[a]-c[b]||a-b)[0]:mode===2?u.sort((a,b)=>l.filter(r=>r.includes(b)).length-l.filter(r=>r.includes(a)).length||a-b)[0]:opt(s)[1];s[i]=x[i];n++;k+=c[i]}cost+=w*k;count+=w*n;mass+=w;correct+=Number(terminal(s)===Number(R.some(r=>r.every(i=>x[i]))))}results.push({mode,cost,count,correct,mass})}
console.log(JSON.stringify({root,states:memo.size,results},null,2));
```

## 边界及下一步
真实调查可能不可靠、概率相关或未知、候选空间开放、成本动态变化；指数状态增长，最优性仅限模型假设。后续研究概率校准、相关条件、UNKNOWN调查结果、开放空间探索与求解联合优化；再以历史回放及未见任务对照，计入建模维护验证成本。算术张量几何单独研究，不设V1.5硬门。无实施、付费、真实模型试验或正式验收授权。
