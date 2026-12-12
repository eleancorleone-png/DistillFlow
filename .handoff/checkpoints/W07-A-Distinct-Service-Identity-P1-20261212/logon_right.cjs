'use strict';
// A1 logon-right readiness interpreter; input must be an independently collected policy cut.
// No grants, accounts, elevated fallback, service starts or policy reads in this program.
const result=(status,required=[])=>({status,required,gate:79,authorize_start:false,mutate:false,retry:false});
function plan(x){
 if(!x||x.role!=='A_DISTINCT_LOCAL_SERVICE'||x.logon_identity_distinct!==true||
    x.scoped_test_only!==true||x.admin_fallback!==false)return result('IDENTITY_SCOPE_HOLD');
 if(x.prior_service_absent!==true||x.publication_absent!==true)return result('READBACK_HOLD');
 if(x.effective_deny===true)return result('EFFECTIVE_DENY_HOLD',['independent policy review; do not edit deny rule automatically']);
 if(x.policy_authoritative!==true||x.effective_deny!==false||typeof x.effective_allow!=='boolean')
  return result('NEED_EFFECTIVE_POLICY_READBACK',['effective local/group/service account allow and deny']);
 if(!x.effective_allow)return result('OWNER_SCOPED_RIGHT_REQUIRED',['exact dedicated SID only','time-bound service-logon right','verified rollback and independent observer']);
 if(x.owner_scoped_run!==true||x.verified_cleanup_route!==true)
  return result('OWNER_NATIVE_GATE',['one controlled identity-only trial and cleanup scope']);
 return result('READY_FOR_SEPARATE_REVIEW_ONLY');
}
function run(){
 const x={role:'A_DISTINCT_LOCAL_SERVICE',logon_identity_distinct:true,scoped_test_only:true,admin_fallback:false,
 prior_service_absent:true,publication_absent:true,effective_deny:false,effective_allow:true,policy_authoritative:true,
 owner_scoped_run:true,verified_cleanup_route:true};
 const scenarios=[
 [x,'READY_FOR_SEPARATE_REVIEW_ONLY'],[{...x,admin_fallback:true},'IDENTITY_SCOPE_HOLD'],
 [{...x,logon_identity_distinct:false},'IDENTITY_SCOPE_HOLD'],[{...x,prior_service_absent:false},'READBACK_HOLD'],
 [{...x,publication_absent:false},'READBACK_HOLD'],[{...x,effective_deny:true},'EFFECTIVE_DENY_HOLD'],
 [{...x,effective_deny:null},'NEED_EFFECTIVE_POLICY_READBACK'],[{...x,policy_authoritative:false},'NEED_EFFECTIVE_POLICY_READBACK'],
 [{...x,effective_allow:null},'NEED_EFFECTIVE_POLICY_READBACK'],[{...x,effective_allow:false},'OWNER_SCOPED_RIGHT_REQUIRED'],
 [{...x,owner_scoped_run:false},'OWNER_NATIVE_GATE'],[{...x,verified_cleanup_route:false},'OWNER_NATIVE_GATE']];
 for(const [i,expect] of scenarios){const g=plan(i);if(g.status!==expect||g.authorize_start||g.mutate||g.retry||g.gate!==79)throw Error(expect);}
 return {passed:scenarios.length,native:'not_run'};
}
module.exports={plan,run};
if(require.main===module){console.log(JSON.stringify(run()));process.exitCode=79;}
