// W07 offline fixture. Closed alphabet; exact JSON transcript, not cryptography.
function checkW07(){
 const J=JSON.stringify, copy=x=>JSON.parse(J(x)), ids=["A","W"];
 const V=J(["genesis","W07","rule0","key0"]), G=JSON.parse(V);
 const rev=h=>J(h.filter(r=>r[0]==="revoke"));
 const pin=h=>[J(h),rev(h)];
 const root=h=>h.filter(r=>["genesis","rotate"].includes(r[0])).pop().slice(-2);
 const H=[G], D=ids.map(id=>({id,g:V,p:pin(H),live:true}));
 const vote=(id,h,row,gate=root(h))=>({id,body:J([V,gate,pin(h),row,pin(h.concat([row]))]),auth:true});
 const pair=(h,row,gate)=>ids.map(id=>vote(id,h,row,gate));
 function step(h,row,old,next=[],rv=rev(h)){
   if(J(h[0])!==V||D.some(d=>d.g!==V))return "genesis";
   if(D.some(d=>d.live!==true))return "offline";
   if(D.some((d,i)=>d.id!==ids[i]||d.p?.[0]!==J(h)))return "head";
   if(rv!==rev(h)||D.some(d=>d.p[1]!==rv))return "rev";
   const [op,x,y]=row;
   if(J(old)!==J(pair(h,row)))return "old-votes";
   const has=k=>h.some(r=>r[0]===k&&r[1]===x);
   if(op==="rotate"){
     if(h.some(r=>["genesis","rotate"].includes(r[0])&&(r.at(-2)===x||r.at(-1)===y)))return "reuse";
     if(J(next)!==J(pair(h,row,[x,y])))return "new-votes";
   }else if(op==="issue"){if(has(op))return "reissue"}
   else if(["consume","revoke","correct"].includes(op)){
     if(!has("issue"))return "missing";
     if(op==="consume"){
       if(has("revoke"))return "revoked";
       if(has("consume"))return "spent";
       if(h.findLastIndex(r=>r[0]==="rotate")>h.findIndex(r=>r[0]==="issue"&&r[1]===x))return "obsolete";
     }
   }else return "unknown";
   // Abstract atomic transition; does not prove interleaving or durable writes.
   h.push(copy(row)); for(const d of D)d.p=pin(h); return "append";
 }
 const out=[];
 function test(name,want,h,r,...args){
   const before=J([h,D]),expected=J(h.concat([r]));
   const got=step(h,r,...args);
   const ok=got==="append"?J(h)===expected&&D.every(d=>J(d.p)===J(pin(h))):J([h,D])===before;
   if(!ok||got!==want)throw Error(name+" "+got+" expected "+want);
   out.push([name,got]);
 }
 const run=(name,want,r)=>test(name,want,H,r,pair(H,r));
 const R=["rotate","rule1","key1"], I=["issue","t"], U=["consume","t"];
 const O=pair(H,R),N=pair(H,R,R.slice(1));
 const rot=(name,want,o=O,n=N)=>test(name,want,H,R,o,n);
 const bad=[["genesis","W07","rule0","replacement"]];
 test("replacement genesis","genesis",bad,I,pair(bad,I));
 D[0].g="replaced";run("altered domain pin","genesis",I);D[0].g=V;
 rot("A alone","old-votes",[O[0]],[N[0]]);
 rot("W alone","old-votes",[O[1]],[N[1]]);
 rot("repeat A","old-votes",[O[0],O[0]]);
 rot("false auth","old-votes",[O[0],{...O[1],auth:false}]);
 rot("disagree","old-votes",[O[0],vote("W",H,["rotate","rule1","other"])]);
 rot("old only","new-votes",O,[]);
 rot("new only","old-votes",[],N);
 rot("old recycled","new-votes",O,O);
 const same=["rotate","rule0","key1"];
 test("same name","reuse",H,same,pair(H,same),pair(H,same,same.slice(1)));
 run("issue t","append",I);
 rot("votes on stale head","old-votes");
 const snap=copy(H),votes=pair(H,U),oldD=copy(D);
 D[1].live=false;run("witness unavailable","offline",U);D[1].live=true;
 D[1].p=null;run("unreadable","head",U);D[1].p=pin(H);
 D[0].p[0]="fork";run("split head","head",U);D[0].p=pin(H);
 run("first spend","append",U);
 test("owner rollback","head",snap,U,votes);
 const keep=copy(D[0]);D[0]=copy(oldD[0]);
 test("one domain rollback","head",snap,U,votes);D[0]=keep;
 run("second spend fresh approvals","spent",U);
 run("duplicate issue","reissue",I);
 run("issue v","append",["issue","v"]);
 const stale=rev(H),useV=["consume","v"],pre=copy(H);
 run("revoke","append",["revoke","v"]);
 test("pre-revocation restore","head",pre,useV,pair(pre,useV));
 test("stale revocation view","rev",H,useV,pair(H,useV),[],stale);
 D[1].p[1]=stale;run("stale witness rev","rev",useV);D[1].p=pin(H);
 run("revoked","revoked",useV);
 run("correction","append",["correct","v","note"]);
 run("correction cannot un-revoke","revoked",useV);
 const altered=copy(H);altered[1][1]="other";
 test("edit history","head",altered,useV,pair(altered,useV));
 const useW=["consume","w"];
 run("issue w","append",["issue","w"]);
 rot("verified successor","append",pair(H,R),pair(H,R,R.slice(1)));
 run("unused old epoch","obsolete",useW);
 run("new epoch issue","append",["issue","z"]);
 run("new epoch spend","append",["consume","z"]);
 D.splice(0,2,...copy(oldD));
 const control=step(copy(snap),U,votes);
 if(control!=="append")throw Error("common rollback boundary changed");
 return {cases:out.length,appends:out.filter(x=>x[1]==="append").length,results:out,
 common_rollback_outside_scope:control,formal:"HOLD"};
}
module.exports={checkW07};
