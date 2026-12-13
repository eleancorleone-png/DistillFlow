# NC05 Windows execution entry: route decision R1

- Base: `1773f871e9cd81ce4ad97151f47f7412ed2bdf8f` on `dev-handoff`.
- Profile: `personal_local_test`; frozen NC05 and original W07 acceptance contract unchanged.
- Disposition: select a candidate route for implementation, **HOLD_NO_EFFECT** for native enrollment or test. The entry is not yet built, enrolled or qualified.

| Route | Disposition for NC05 | Reason |
|---|---|---|
| Job membership alone, a compiler working directory or an inherited directory ACL | Not sufficient; do not use as a substitute | Job lifecycle control and directory metadata do not enforce the process tree's exact writable scope. The NTFS and actual token policy must be verified separately. |
| Task Scheduler with only the “least privilege” setting | Not sufficient; retain as an unqualified reusable template | The setting is not honored for specified built-in identities or when UAC is disabled. It is neither proof of the actual token nor a directory-write policy. |
| SCM restricted service SID as if it were NC05's exact restricting SID | Not equivalent; retain as an unqualified reusable template | Microsoft specifies other restricting SIDs in the service token; its own management ACL and actual runtime access still need independent evidence. No service registration/start is part of this decision. |
| Windows Sandbox / AppContainer as equivalent to the frozen medium-integrity ordinary-account contract | Not equivalent; retain earlier feasibility results only | The previous contract already distinguishes guest or low-integrity feasibility from the stipulated original-host scope. |
| Dedicated ordinary Windows identity and fixed no-argument controller | Preferred candidate, not yet verified | No generic commands, shell, elevated fallback or alternative activation. Approval, enrollment and independent observations must refer to this exact release and attempt. Verify the actual runtime identity and write boundary, not just the account label. |

## Actual verification already archived

- [PR #5](https://github.com/eleancorleone-png/DistillFlow/pull/5): Windows held-directory identity only.
- [PR #7](https://github.com/eleancorleone-png/DistillFlow/pull/7): independently replayed offline candidate manifest checks only.
- [PR #8](https://github.com/eleancorleone-png/DistillFlow/pull/8): native Windows SDK syntax-only check of the passive observer; no executable or runtime record.
- The historical [NC05 C1 decision](Q04-NC05-C1-design-review-20261212.md) and failed or inconclusive evidence remain unchanged.

## Next gates in order

1. Freeze the fixed controller candidate with version, file digests, source/review identity and the no-compiler NC05 profile. Produce a separate enrollment/acceptance packet, not an executable instruction.
2. Verify a supported, authorized enrollment with the intended local execution identity, independently pre-armed observer/custodian, actual scoped access, stable owned fixture objects, time limit and cleanup scope. Preserve original readiness receipts; do not rebind past attempts.
3. Only when admitted, run the new bounded no-compiler NC05 fixture once. Require the frozen three generations and twelve slots, proven confinement for the fixture scope, independent original terminal readback and cleanup. Missing or inconclusive outcome remains HOLD without replay.
4. A qualified fixture does not authorize or qualify the frozen compiler commands, actual Candidate or formal W07. Each keeps its original admission and evidence requirements.

Microsoft: [restricted tokens](https://learn.microsoft.com/en-us/windows/win32/secauthz/restricted-tokens), [Job Objects](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects), [task security contexts](https://learn.microsoft.com/en-us/windows/win32/taskschd/security-contexts-for-running-tasks), [service SID semantics](https://learn.microsoft.com/en-us/windows/win32/api/winsvc/ns-winsvc-service_sid_info).
