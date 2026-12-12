# Q04 original Windows logon-rights diagnostic readback

Following original-launch HOLD `55c56ae882b03d0ba1daa8d39b22e69a43fe703c`, owner requested parallel executor and custody advancement.

`actual_run`: approved original-host `secedit /export /mergedpolicy /areas USER_RIGHTS` exit 0. None of the eight selected interactive, batch, service and remote interactive allow/deny rights appeared in the sampled export. Missing is **unverified**, not an empty effective assignment, a denial or proof of entitlement. Only selected field-presence and known group labels were retained; both diagnostic files were removed from their unique in-scope names, the administrative control directory was empty afterward.

`actual_run`: Builtin Users enumeration confirmed the well-known Interactive and Authenticated Users entries. The two dedicated roles are not direct members, both remain disabled. No group/rights mutation, no startup retry. A separate bounded search found no AccessChk in the inspected command path / two standard locations; not proof of global absence. Existing Windows Secondary Logon was running (Manual). Causal status of original Windows exception remains unverified; that run did not capture NativeErrorCode.

`next`: if a reviewed, separately authorized exact read-only probe is available, query only SeInteractiveLogonRight and SeDenyInteractiveLogonRight via documented LSA. Distinguish unknown, no direct assignment and actual access. Direct role/group comparisons do not prove an effective logon token or parent/window rights. No global logon or desktop changes; no invented 1385; previous failure preserved. Native NC05 and both acceptances remain `not_run`. No compiler, Q04 services, keys or Candidate on Windows. Non-project lanes stay paused.

[Microsoft secedit export](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/secedit-export) · [Microsoft LSA direct account enumeration](https://learn.microsoft.com/en-us/windows/win32/api/ntsecapi/nf-ntsecapi-lsaenumerateaccountswithuserright).
