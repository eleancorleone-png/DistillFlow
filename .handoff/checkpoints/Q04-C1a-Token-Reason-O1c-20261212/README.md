# Q04-C1a-TR01 · O1c diagnostic only · HOLD

Personal local test, W07 Q04. No approval, no automatic retry. Candidate [observe_c1a.c](./observe_c1a.c), commit `70fcde45475634252954a3e83ba367e50357c525`, blob `9739d4d3d9dfa4888fcb152d2e6ebfa77043688c`. No modification to the service or the prior observer. No user or host output collected for this change. Source review only, not independent acceptance.

## Finding and hard boundary

* The [corrected single trial](https://github.com/eleancorleone-png/DistillFlow/blob/a75407f388905c42bd288944cf7cc1f8cf80865f/.handoff/checkpoints/Q04-C1a-native-identity-partial-HOLD-20261212.md) ended bounded_readback_only, HeldExitStop true, ReadyGroup false; cleanup recorded. That authorization is spent. This is the earlier observed result, not an O1c run.
* [O1b](https://github.com/eleancorleone-png/DistillFlow/blob/79258dc4ddacf72a62c9362e676d4084c7e38da1/.handoff/checkpoints/Q04-C1a-Observer-O1b-20261212/observe_c1a.c#L46-L78) checks the pinned TokenUser, excludes the Administrators SID, and requires the restricted-list hit. It compresses ordinary matches to one enabled/non-deny boolean. On the clean terminal path false means **no qualifying ordinary hit**, not necessarily no ordinary hit. [C1a](https://github.com/eleancorleone-png/DistillFlow/blob/e1eb49dd544b0d1c7f1eec73b538b42f304b4523/.handoff/checkpoints/Q04-Witness-Service-C1a-20261212/witness_c1a.c#L47-L78) does not itself establish the ordinary hit. Its readiness and O1b's negative finding are compatible.
* [Virtual accounts](https://learn.microsoft.com/en-us/windows/security/identity-protection/access-control/service-accounts) supply a managed logon identity. [SERVICE_SID_INFO](https://learn.microsoft.com/en-us/windows/win32/api/winsvc/ns-winsvc-service_sid_info) describes the service SID configuration, including default-enabled and owner bits, plus a restricting list for restricted mode. It notes system-start timing; configuration readback is not runtime proof and this is **not** a diagnosis that reboot is needed. Neither reference establishes that the same SID when used for logon must appear a second time as an enabled ordinary group. Whether Windows omitted such a duplicate in this trial remains unknown.
* [Token classes](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ne-winnt-token_information_class) answer distinct questions. [Group masks](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-token_groups): 0x02 default and 0x08 owner do not imply 0x04 enabled; 0x10 deny-only is not a grant. [CheckTokenMembership](https://learn.microsoft.com/en-us/windows/win32/api/securitybaseapi/nf-securitybaseapi-checktokenmembership) considers user as well as groups; NULL tests the caller's effective context. Neither a membership shortcut nor a successful resource check proves this structural predicate.
* Root cause of **diagnostic ambiguity** is known: no match counts or masks in O1b. Root cause of the original OS representation is unknown. Do not infer privilege defects or enable any SID based on this record.

## Minimal delta

Reuse the single primary-token query handle. Bracket queries with [TokenStatistics](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-token_statistics) and reject observed TokenId/ModifiedId drift. This checks the held token over the sample only, not process token replacement, impersonation or lifetime custody. Only expose the expected SID's match counts and unique raw DWORD masks for ordinary and restricting lists on complete, clean, held terminal observation. Never include other groups, account names or LUIDs in the new fields. Existing PID and birth fields remain local only.

Controller requirements **before** any future attempt: explicitly pin O1c after separate review/build approval, require the complete typed O1c terminal schema and unchanged readiness pairing, check original service/config/image/observer pins, proof of cleanup, stop/exit pair and all previous constraints. No stale or malformed terminal, missing field, unknown result, duplicate or conflicting mask may pass. Recompute mask interpretation independently, not from the reason string. A zero in a mask field is a placeholder unless there is exactly one hit and the record is valid. Unknown invalidates all four diagnostic numbers. No schema fallback to O1b.

|Valid observation|Meaning and action|
|---|---|
|0 ordinary hits|Absent from this ordinary list only. Retain failure. Review proposed identity representation with Owner before any architectural change.|
|1 hit with deny bit|Deny-only; if enabled also set, inconsistent. Reject; preserve raw mask.|
|1 hit without deny or enabled|Disabled, including default-not-enabled (e.g. synthetic 0x0A). Reject.|
|1 enabled non-deny and exactly 1 restricted|Only the group subcheck is supported. No acceptance.|
|Any duplicate|Ambiguous; reject. Missing restricted hit or drift cannot establish readiness.|
|Incomplete sample / missing terminal|Unknown, not absent. No retry.|

All paths remain 79/HOLD, no C1 writing, no acceptance. An independent observer identity, authenticated output and protected retention remain separate requirements. No service relaunch, policy/ACL change, privilege adjustment or reboot authorized here.

## Verification receipt

actual_run: V8 static shape/format checks below, 9/9 true on source strings; pinned GitHub source reread equal. Test JSON is synthetic, never a Windows receipt. static_pass limited to these checks; compilation, host run, integrated controller, independent retest: not_run. Qualification false. Requested agent version/effort not independently verified.

Reproduce with strings s=O1c, orig=O1b; evaluate the function on those source texts (no execution of C):
```js
(s,orig)=>{
const term=s.slice(s.lastIndexOf('    printf(')).split('clean?reason')[0].match(/"(?:[^"\\]|\\.)*"/g).map(x=>JSON.parse(x)).join('');
const vals=['bounded_readback_only','true','false','true','5','00000001','00000002','absent','0','0','1','0'];
const event=JSON.parse(term.replace(/%08lX|%s|%lu/g,()=>vals.shift()));
const t={pin:orig.split('\n').filter(l=>l.startsWith('#define VIRTUAL_SID')||l.startsWith('#define SERVICE_NAME')||l.startsWith('#define EXPECTED_IMAGE')).every(l=>s.includes(l)),
  old_test:s.includes('if (EqualSid(r->Sid,pin) && (r->Attributes&SE_GROUP_ENABLED) &&\n            !(r->Attributes&SE_GROUP_USE_FOR_DENY_ONLY)) *found_enabled_group=TRUE;'),
  unchanged_ready:s.slice(s.indexOf('reason="readiness_io"'),s.indexOf('terminal_seen=TRUE;'))===orig.slice(orig.indexOf('reason="readiness_io"'),orig.indexOf('terminal_seen=TRUE;')),
  counts:s.includes('facts->ordinary_matches!=1 || facts->restricted_matches!=1'),
  bounded:s.includes('IsWellKnownSid(r->Sid,WinBuiltinAdministratorsSid)')&&s.includes('!EqualSid(t.user.User.Sid,pin)')&&s.includes('match=restricted;'),
  stats:s.includes('primary_stats(token,&start)')&&s.includes('primary_stats(token,&finish)')&&['ModifiedId','TokenId'].every(f=>['LowPart','HighPart'].every(x=>s.includes('start.'+f+'.'+x+'!=finish.'+f+'.'+x))),
  query_only:(s.match(/OpenProcessToken\(/g)||[]).length===1&&s.includes('OpenProcessToken(process,TOKEN_QUERY,&token)')&&!/CreateProcess|AdjustToken|WriteFile|CreateService|StartService|ControlService|SetTokenInformation|ChangeServiceConfig|CheckTokenMembership/.test(s),
  gate:s.endsWith('return 79;\n}\n')&&s.includes('observed=artifacts&&clean&&terminal_seen;')&&s.includes('observed?ordinary_reason(&facts):"unknown"'),
  format:vals.length===0&&event.gate===79&&event.formal_acceptance===false&&event.pin_diagnostic==='O1c'&&event.ordinary_reason==='absent'&&event.ordinary_matches===0&&event.restricted_matches===1&&event.service_sid_in_enabled_groups===false};
return t;}
```
