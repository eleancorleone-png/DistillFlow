"use strict";
/* F1b-J1 lexical smoke, not a compiler, parser, security check or execution grant.
 * Header candidate 5e0daa065bc71e5b42b2390eee18b4cead8750ef / blob a3660d9fefe640ad79cb4e74554fdf8c0ea377bf.
 * In-memory V8 first pass 9/10; broad OpenProcess* matched OpenProcessToken.
 * Corrected exact OpenProcess check: 10/10. No candidate change.
 * Windows build, actual run and independent validation not_run; qualified=false.
 * node inspect.cjs reads the adjacent header only. Exit 79=HOLD, 64=shape drift.
 */
function inspect(h) {
 const source=h.replace(/\/\*[\s\S]*?\*\//g,"");
 return {
   no_launcher:!/\b(?:CreateProcess\w*|ShellExecute\w*|WinExec|TerminateJobObject|AssignProcessToJobObject|DuplicateHandle|OpenProcess)\s*\(/.test(source),
   one_create:(source.match(/CreateJobObjectW\(/g)||[]).length===1,
   one_query_open:(source.match(/OpenJobObjectW\(/g)||[]).length===1&&source.includes('OpenJobObjectW(JOB_OBJECT_QUERY,FALSE,name)'),
   reject_before_mutation:source.indexOf('err==ERROR_ALREADY_EXISTS')>0&&source.indexOf('err==ERROR_ALREADY_EXISTS')<source.indexOf('SetInformationJobObject('),
   one_ace:(source.match(/AddAccessAllowedAce\(/g)||[]).length===1&&source.includes('AddAccessAllowedAce(acl,ACL_REVISION,JOB_OBJECT_QUERY,obs)'),
   same_object:source.includes("CompareObjectHandles(h,independentQueryAnchor) && j1_empty(h,&cut)"),
   no_null_fallback:source.includes("if (!job || job==INVALID_HANDLE_VALUE"),
   all_hold:[...source.matchAll(/\bJ1_[A-Z_]+/g)].every(m=>m[0].endsWith("_HOLD")),
   distinct:source.includes("EqualSid(expected,other)"),
   no_retry:!/\b(?:while|goto)\b/.test(source)
 };
}
const result=inspect(require("fs").readFileSync(require("path").join(__dirname,"empty_job.h"),"utf8"));
console.log(JSON.stringify({result,native:"not_run",qualified:false}));
process.exitCode=Object.values(result).every(Boolean)?79:64;
