# Q04 native permission probe: one bounded round

- date_utc: 2026-12-12
- baseline: 3260e27fa6cc2bb7ac0881cf89688f598c09afd7 (single build-only probe)
- authority: Owner approved dedicated read/execute-only staging and one round, one launch per existing standard account; no retry, no application policy changes, services, keys, compiler workload, or Candidate integration.
- artifact: existing unsigned x64 acl.exe, 136192 B, SHA256 99bd8ae9f1dec72399e1808713c656a10ac75968c83647fc6132378cdddb2ba6.
- stage: a distinct protected lab leaf contains only the pinned probe. Administrators and SYSTEM hold full control; the two scoped ordinary test roles have read/execute only. Source and publish copies matched. Pre-/post-run directory/file identities and probe digest matched.
- policy_preflight: the effective AppLocker read/test returned AllowedByDefault for both roles; Windows user mode code-integrity status read 0. No policy was modified. This preflight is not a substitute for the actual launches.

## Native result
```text
Role=exec Started=True Exit=0
Role=exec OwnCreated=1 Denied=2 MarkersClean=True
Role=exec Disabled=True
Role=cust Started=True Exit=0
Role=cust OwnCreated=1 Denied=2 MarkersClean=True
Role=cust Disabled=True
ActualNativeOutcome=PASS_CREATE_NEW_ONLY
```

Under the pinned probe source, exit 0 requires a matching ordinary identity, successful CREATE_NEW in the role's own leaf, and exact Win32 access-denied (5) in both other predefined leaves. Parent readback verified the single expected zero-byte marker for each role and no marker in the denied leaves. Separate post-run readback: both accounts disabled, all three test leaves empty, publish leaf has only the digest-matching artifact. No retry.

Status: actual_run, scoped create-new access only. Not a test of payload writes, overwrite, deletion, inherited subprocess permissions, compiler tree, lifetime-wide isolation, independent custody or service, private-key protection, W07 Candidate, or formal acceptance. No formal or personal product acceptance claimed. Next: bounded executor tree proof and a separate service/retention gate for the custody system. Same-machine Administrator is not an external independent party.
