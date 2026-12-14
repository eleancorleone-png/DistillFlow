# FILE native reader identity gate

This observer-side component checks that the authenticated enrollment pin, admitted lease observer SID and local process token identify the same Windows principal, with a distinct controller SID. It rejects thread impersonation and token query failures; it does not replace the existing ordinary-role check. It does not authenticate the lease, prove freshness, or establish independent control. Do not call it in the broker on behalf of the observer.

Next integration point: after authenticating the lease and matching its scope, invoke on the actual reader thread before using the retained reader, with the original observer preflight and same-object checks kept in place. Keep phase authority checks at borrow, before read and after read. Do not reopen by path or treat the opaque ETW session handle as an ETL handle.

Native isolated test used only the process's own token, no deployed identities. It covers match, mismatch, shared role, missing/malformed input, and both matching and swapped lease observer IDs. No SCM installation, provider binding or acquisition occurred.

Baseline references: [Windows token information](https://learn.microsoft.com/en-us/windows/win32/api/securitybaseapi/nf-securitybaseapi-gettokeninformation) and [thread token checks](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-openthreadtoken).
