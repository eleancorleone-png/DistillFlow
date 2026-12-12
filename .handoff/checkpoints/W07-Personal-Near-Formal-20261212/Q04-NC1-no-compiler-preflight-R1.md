# Q04 NC1: separate no-compiler confinement preflight

Proposed preflight, not approved deployment. Existing formal and personal criteria unchanged. Reuse native Windows mechanisms; never substitute an Administrator execution or a guest result for the original host. No starting service, registering role, changing an ACL, creating a key, running compiler, or broadening executor access.

Before seeking approval, freeze exact program hashes, a fixed parent/child/grandchild test workload, dependency list, a fresh dedicated empty output object and an existing authorized harmless out-of-scope fixture. Bind host/boot, separately enrolled ordinary login, write-restriction SID, output object identity, deadline and independent local custodian. A separate provisioning capability must be supported and specifically approved before doing any necessary host changes.

Verify actual Medium/nonadministrator/non-AppContainer tokens, relevant privileges, the allowlist of inherited handles, and same non-breakaway job membership across the fixed process tree before workload starts. Positive check: each fixture process can create its unique sentinel only in the scoped leaf, and the independent custodian reads original identity and result. Negative check: the fixture process cannot acquire a write handle for the agreed existing out-of-scope canary; do not truncate or change it. Halt on an unexpected allow or uncertain result, do not retry, and clean only exact owned objects after terminal readback. The proposed bounded runtime is at most 30 seconds pending review. Pass only qualifies this exact fixed test tree, not the compiler or universal directory containment. Tree-external execution helpers, opened objects and dependencies must be separately accounted for; otherwise HOLD.

- [CreateRestrictedToken](https://learn.microsoft.com/en-us/windows/win32/api/securitybaseapi/nf-securitybaseapi-createrestrictedtoken)
- [Restricted tokens](https://learn.microsoft.com/en-us/windows/win32/secauthz/restricted-tokens)
- [CreateProcessAsUserW](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-createprocessasuserw)
- [Process attributes and inherited handle list](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-updateprocthreadattribute)
- [Job Objects](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects)

Actual operation: none. State: HOLD.
