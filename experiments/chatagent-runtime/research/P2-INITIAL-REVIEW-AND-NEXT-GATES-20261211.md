# CAR P2 — initial research independent review and next gates

Result: **bounded initial research pass**. The independent reviewer read both pinned memos in full and compared them with the SHA-256-verified frozen R2 research charter. This supports a small CAR-owned local authority core, fixed synthetic runner and replaceable adapters as a research recommendation. It does not close P2, select a dependency for production, qualify live tracks, freeze PRD, or start P3.

## Verified corrections and decision checks

- **R04 licensing.** At the reviewed archived AutoGen commit, [root text](https://github.com/microsoft/autogen/blob/8390985108cb1e3881f5f7297765758d8ad2540c/LICENSE) is CC BY 4.0, and [LICENSE-CODE](https://github.com/microsoft/autogen/blob/8390985108cb1e3881f5f7297765758d8ad2540c/LICENSE-CODE) is MIT. Do not propagate either label to unverified dependencies; reference only. No framework is an initial implementation dependency.
- **R05 SQLite admission.** SQLite documents its [WAL-reset fix](https://www.sqlite.org/wal.html#the_wal_reset_bug) in 3.51.3 and named backports 3.44.6 and 3.50.7. Before approving CAR WAL, bind the *actual* library build and confirm the fix or a verified vendor backport; use local storage. If the build is unknown, do not select WAL on assumption. Use a consistent [SQLite backup snapshot](https://www.sqlite.org/backup.html), not a loose copy of the DB file; validate intent commit, possibly dispatched/lost response, independent readback, and raw-artifact commit separately. None of this was executed on Windows.
- **R02 / R03 capability.** [Exact A/B probe draft](./P2-CAPABILITY-PROBES-DRAFT-20261211.md) gives bounded future inputs and stop conditions. For B, SIWC [recovery guidance](https://developers.openai.com/siwc/token-sharing-open-source/errors-and-recovery) says no disconnect notification is sent to the app. A cached sign-in is not proof of current authority. Require independently current exact account/workspace/client/host grant and owner approval, included usage availability and no credits fallback before any inference. If these cannot be proven, no probe; errors are not an excuse to spend or reroute. No credentials, live capabilities, experimental inference or account settings were accessed.
- **R01 provenance.** Original W02 remains insufficient evidence, no reuse. This does not automatically block independently conceived synthetic infrastructure.

## R06 practical design matrix (not an execution procedure)

| Gate | Required evidence at later authorized step | Denial / unknown result |
| --- | --- | --- |
| Windows role boundaries | Non-admin worker and distinct controller authority model; worker cannot use or inherit controller secrets, handles or evidence writes | No worker launch for untrusted work |
| File object binding | Trusted approved object recorded and reliably bound through native open/use; reject reparse/identity drift and path aliases | No use of unmatched or unverifiable object |
| Network and children | Exact default deny tested for the worker and descendants; scoped destinations separately approved; enforce and verify subtree ownership, cancellation and exit | No work outside proven isolated scope, no inferred stop |
| Result and cleanup | Independently obtained raw receipt plus controller-side terminal/cleanup evidence; protected contents excluded from public logs | Preserve unknown without rerun or permission resurrection |

## R07–R08 evidence and baseline sheet

Per attempt: immutable project/scope/task/revision and authorized role; raw-vs-derived record, byte length+SHA, source/parent and completeness; separately recorded queue, dispatch, verified model-start (or unknown), terminal result and review verdict. Report *attempted* denominators and pilot failures/unknown outcomes; never compare only successes. Compare matched tasks with the same oracle and time window, report interventions/rework and queue/real runner latency separately; separate subscription allowance, purchased credits and standard API charges. Do not set thresholds from undocumented or missing measurements. CAR prototype, native P2 qualifications, W11 isolation and P7 release evidence remain separate.

**Next bounded work:** derive the exact intended A host capability matrix, and decide if B pre-dispatch authority plus no-credit proof is actually obtainable. Only present an authorization request for a safe, exact future live probe if its entry and budget guards are demonstrably satisfied. No additional P1 review or automatic phase transition.
