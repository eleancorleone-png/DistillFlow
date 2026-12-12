'use strict';
// A-lane distinct logon/SID contract, synthetic metadata only.
// The route never changes an account, grants logon rights, or starts a service.
const out=(reason)=>({gate:79,reason,actual_service_token:'unverified',dispatch:false,qualified:false});
const userSid=s=>typeof s==='string'&&/^S-1-5-21(?:-[1-9][0-9]{0,9}){4}$/.test(s);
const serviceSid=s=>typeof s==='string'&&/^S-1-5-80(?:-[0-9]{1,10}){5}$/.test(s);
const exact=(a,b)=>Array.isArray(a)&&a.length===b.length&&a.every((x,i)=>x===b[i]);
function route(x){
 if(!x||x.scope!=='synthetic_account_separation')return out('PROFILE_HOLD');
 if(!userSid(x.expected_logon)||!serviceSid(x.expected_service)||
    x.expected_logon===x.expected_service)return out('INDISTINCT_PRINCIPALS');
 if(x.actual_user!==x.expected_logon||x.scm_read_service_sid!==x.expected_service)
  return out('IDENTITY_MISMATCH');
 if(x.impersonated!==false||x.elevated!==false||x.admin_groups!==0||
    !exact(x.privileges,['SeChangeNotifyPrivilege']))return out('TOKEN_SCOPE_HOLD');
 if(!Number.isSafeInteger(x.ordinary_mask)||x.ordinary_mask<0||x.ordinary_mask>0xffffffff||
    x.ordinary_matches!==1||x.restricted_matches!==1||
    (x.ordinary_mask&4)===0||(x.ordinary_mask&16)!==0)return out('SERVICE_GROUP_HOLD');
 if(x.held_instance_match!==true||x.protected_image_match!==true)return out('CONTINUITY_HOLD');
 if(x.temporary_rights_approved!==true||x.scoped_cleanup_observed!==true)return out('OWNER_AND_CLEANUP_HOLD');
 return out('SYNTHETIC_SHAPE_ONLY');
}
function run(){
 const a='S-1-5-21-1-2-3-4',b='S-1-5-80-1-2-3-4-5';
 const original={scope:'synthetic_account_separation',expected_logon:a,expected_service:b,actual_user:a,scm_read_service_sid:b,
  impersonated:false,elevated:false,admin_groups:0,privileges:['SeChangeNotifyPrivilege'],
  ordinary_mask:4,ordinary_matches:1,restricted_matches:1,held_instance_match:true,protected_image_match:true,temporary_rights_approved:true,scoped_cleanup_observed:true};
 const cases=[
 [original,'SYNTHETIC_SHAPE_ONLY'],
 [{...original,scope:'native'},'PROFILE_HOLD'],
 [{...original,expected_logon:b},'INDISTINCT_PRINCIPALS'],
 [{...original,actual_user:b},'IDENTITY_MISMATCH'],
 [{...original,scm_read_service_sid:'S-1-5-80-5-4-3-2-1'},'IDENTITY_MISMATCH'],
 [{...original,ordinary_matches:0,ordinary_mask:0},'SERVICE_GROUP_HOLD'],
 [{...original,ordinary_mask:20},'SERVICE_GROUP_HOLD'],
 [{...original,ordinary_mask:2},'SERVICE_GROUP_HOLD'],
 [{...original,restricted_matches:0},'SERVICE_GROUP_HOLD'],
 [{...original,restricted_matches:2},'SERVICE_GROUP_HOLD'],
 [{...original,elevated:true},'TOKEN_SCOPE_HOLD'],
 [{...original,admin_groups:1},'TOKEN_SCOPE_HOLD'],
 [{...original,privileges:['SeRestorePrivilege']},'TOKEN_SCOPE_HOLD'],
 [{...original,held_instance_match:false},'CONTINUITY_HOLD'],
 [{...original,temporary_rights_approved:false},'OWNER_AND_CLEANUP_HOLD'],
 [{...original,scoped_cleanup_observed:false},'OWNER_AND_CLEANUP_HOLD']];
 for(const [x,w] of cases){const y=route(x);if(y.reason!==w||y.gate!==79||y.dispatch||y.qualified)throw Error(w);}
 return {passed:cases.length,native:'not_run',scope:'synthetic_distinct_identity_only'};
}
module.exports={route,run};
if(require.main===module){console.log(JSON.stringify(run()));process.exitCode=79;}
