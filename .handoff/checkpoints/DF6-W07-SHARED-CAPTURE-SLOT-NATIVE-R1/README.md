# W07 native cooperative capture-slot primitive R1

No ETW, audit changes or production provisioning. This is a native Windows file-sharing and durable reservation implementation, not a new acceptance gate. It preserves the frozen slot semantics instead of using the prior JavaScript/SQLite fixture to authorize capture.

- All three co-operating callers must open one previously provisioned local anchor with the same identity. The OS-held exclusive share spans the attempt. Append and flush HELD before calling any capture API. If the owner disappears or the terminal state is unknown, the durable HELD record remains, even under a different boot binding. A valid same-attempt terminal verifier is a required caller dependency: the broker does not invent one.
- The passed terminal verifier is trusted caller code. A command-line flag is not a release verifier. The test's pure predicate is intentionally synthetic. The local journal is not resistant to an administrator replacing the anchor while it is unlocked, a rollback of the whole file, or a caller that bypasses the broker. The 1 MiB limit is a fail-closed cap, not permission to rotate/reset an unresolved journal.
- The actual Windows test starts three ordinary software contenders for Q02 / Q03 FILE / Q03 RT and calls no ETW APIs; run `Test-SharedCaptureSlot.ps1` from a suitable PowerShell environment if repeating against changed inputs. Test files are left in their uniquely named workspace. There was no account or system security change.

## Actual entry boundaries at the pinned input
| Lane | Current boundary | Still required before actual dispatch |
|---|---|---|
| Q02 | [Native route hold](../W07-Q02-native-routes-hold-20261211.md), [D3 link review](../W07-Q02-d3-native-linked-1bf1b708.json); genuine admitted producer/terminal not established | Connect the actual approved producer/supervisor, retain the same lease through terminal, and require original STOP and protected readback. Do not substitute null ABI or cloud fixtures. |
| Q03 FILE | [R3 runner](../DF6-W07-Q03-FILE-WRITER-DIAGNOSTIC-R3/Invoke-WriterR3.ps1) has a hard refusal | Bind an approved shared anchor identity and trusted runtime owner, retain the reservation through exit and audit restoration; only a verified terminal or an independently proven no-dispatch path may release for real use. |
| Q03 RT | [Original product boundary](../DF6-W07-CONTROLLED-PROGRESS-008/engineering-receipt.json) and [composed receipt](../W07-Q03-RT-Composed-R1-20261212/receipt.json) | Connect qualified same-generation Controller and Observer, require natural drain and original terminal readback before release. Do not reuse hosted trace entry or passive callbacks as live controller. |

Production anchor and all real endpoint bindings remain unconfigured/unverified. Keep the current R3 hard stop. Do not run real capture pending scope and separate approval.
