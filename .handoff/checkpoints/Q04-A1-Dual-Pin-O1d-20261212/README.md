# W07 Q04 A1-O1d · two-pin diagnostic · source only · HOLD

- Inputs: O1c native record c859e6e073f2e345fd58c90300363feaf665ad5a (ordinary hits 0, restricting hits 1, no qualification); A contract 1208c5616adbdf029ab688ba2130867392f0582a. Derived from O1c 70fcde45475634252954a3e83ba367e50357c525 and C1a e1eb49dd544b0d1c7f1eec73b538b42f304b4523. No change to those candidates. This is a distinct identity profile, not a reinterpretation of the original result.
- Source snapshot 7671430f208b6e20dcf84b0313272caf854d8357. All three source texts fetched at this same commit, exact matches. Actual V8 source-shape checks: 14/14 true. C compilation, token observation, account and rights management, deployment, cleanup, native regression, independent review: **not_run** here. No authority, no acceptance.
- a1_token.h blob 41f50a39924fa8f12d80cebc1d2a98cdcb617c45
- witness_a1.c blob 4423bf4fab15111ab7d1627fb1440b8ce814f3b9
- observe_a1.c blob 7018822e359d1720b6f6b13b9296d2bd235fb1c5

## Inputs and boundaries

- Missing W07_A1_PRIVATE_MACHINE or W07_A1_PRIVATE_LOGON_SID prevents building. Required: protected wide-string constants for local NetBIOS machine name and canonical exact SID of a dedicated, preselected ordinary local account on that machine (DFW07A1Witness). No fallback, learn-on-first-use, remote name lookup or runtime pin arguments. **Never archive** private pins, private header, artifacts embedding pins, raw identifiers, build logs or credentials. Exact SAM provenance, eligible machine, account ownership, isolation, service logon rights and rollback require independent external checks; a SID shape or machine name cannot establish these facts.
- Service name/SID stay pinned to DFW07WitnessC1a. Do not run alongside or replace original C1a. New publication path is a candidate only. Service checks the local username and absence of impersonation on its own sampled thread before RUNNING. Both processes separately query a primary token and require the prebound login SID, not the service SID, as TokenUser. Service SID must occur exactly once enabled and non-deny in ordinary groups and exactly once in restricting SIDs. Non-elevated, no built-in Administrators entry, exactly one traversal privilege (additionally require enabled and not removed). Monitor TokenId and ModifiedId over the bounded read. Readback of the observer's own thread is not proof about every target thread. Shared validator code is not independent assurance.
- Require new controller parser for **a1_observed_ready**, terminal **A1-O1d**, **a1_bounded_readback_only** with 79, same held PID/birth, strict typed masks/counts, external trusted SCM and image pins, no stale records, separate stop/delete/reap and rights cleanup proof. On failed identity the service reports rc 12 before RUNNING; absence of an observer sample is unknown, not zero matches. Incomplete, mismatched, missing or ambiguous output rejects. All outcomes HOLD. No installer, service launch, deployment, rights change or attempt authorized here.
- References: [service SID configuration](https://learn.microsoft.com/en-us/windows/win32/api/winsvc/ns-winsvc-service_sid_info), [group masks](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-token_groups), [token statistics](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-token_statistics), [token queries](https://learn.microsoft.com/en-us/windows/win32/api/securitybaseapi/nf-securitybaseapi-gettokeninformation), [thread login name](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-getusernamew), [machine name](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-getcomputernamew).

## Actual static checks (arguments = header, service and observer source strings)

```js
(h,a,b)=>{
  const all=h+a+b;
  const contains=(s,...ss)=>ss.every(v=>s.includes(v));
  return {
    privatebuild:contains(h,'#if !defined(W07_A1_PRIVATE_MACHINE) || !defined(W07_A1_PRIVATE_LOGON_SID)','#error')&&!/S-1-5-21-\d/.test(all),
    host:contains(h,'GetComputerNameW(machine,&chars)','_wcsicmp(machine,machine_pin)','wcscmp(canonical,user_pin)'),
    localname:contains(h,'L"DFW07A1Witness"')&&contains(a,'GetUserNameW(user,&n)','_wcsicmp(user,A1_LOCAL_NAME)'),
    login:contains(h,'!EqualSid(logon,pin)','!EqualSid(t.user.User.Sid,logon)')&&!h.includes('EqualSid(t.user.User.Sid,pin)'),
    priv:contains(h,'PrivilegeCount!=1','SeChangeNotifyPrivilege','Luid.LowPart!=traverse.LowPart','Luid.HighPart!=traverse.HighPart','SE_PRIVILEGE_ENABLED','SE_PRIVILEGE_REMOVED'),
    deny:contains(h,'!no_thread_token()','ERROR_NO_TOKEN','elevation.TokenIsElevated','WinBuiltinAdministratorsSid'),
    group:contains(h,'EqualSid(r->Sid,pin) && (r->Attributes&SE_GROUP_ENABLED)','!(r->Attributes&SE_GROUP_USE_FOR_DENY_ONLY)','enabled && facts->ordinary_matches==1 && facts->restricted_matches==1'),
    restriction:contains(h,'TokenRestrictedSids','if (EqualSid(sid,pin))','++facts->restricted_matches;'),
    stability:contains(h,'primary_stats(token,&start)','primary_stats(token,&finish)','TokenPrimary')&&['ModifiedId','TokenId'].every(f=>['LowPart','HighPart'].every(x=>h.includes('start.'+f+'.'+x+'!=finish.'+f+'.'+x))),
    verifier:contains(b,'a1_readback(process,&facts)','a1_observed_ready','a1_bounded_readback_only','A1-O1d','observed=artifacts&&clean&&terminal_seen;'),
    fixture:contains(a,'a1_readback(GetCurrentProcess(),&facts)','if (!identity()) rc = 12;','i < 200','Sleep(50)'),
    held:contains(b,'after.dwProcessId!=before.dwProcessId','CompareFileTime(&birth,&birth2)','WaitForSingleObject(process,12000)','exit_code!=79','terminal.dwCurrentState!=SERVICE_STOPPED'),
    noDispatch:!/CreateService|CreateProcess|AdjustToken|WriteFile|StartServiceW|ControlService|SetTokenInformation|CreateFile|ChangeServiceConfig|LookupAccount|GetEnvironmentVariable|NetUser/.test(all),
    hold:a.includes('return 79;')&&b.includes('return 79;')&&b.includes('formal_acceptance\\":false')&&b.includes('cleanup_proven\\":false')
  };
}
```
