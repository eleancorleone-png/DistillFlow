# W07 personal cloud verification

These are bounded synthetic or read-only checks, not personal-edition qualification. The owner's physical PC, production Candidates, mainline and original contracts were not changed.

| Lane | Latest verified evidence | Remaining gate |
|---|---|---|
| Q01 | [Windows](q01-joined-r3/windows-receipt.json): one loopback write with two ordinary Windows identities, claim before connect, exact ACK and both EOFs, four denied ledger opens, fresh-process duplicate rejections and cleanup. | Candidate still requires the commissioned backend, original authority registration and same-attempt terminal custody. The R3 fixture ledger is not that authority. |
| Q02 | [Read-only gate](q02-readonly-gate-r1/receipt.json): independently rechecks both pinned workflow source hashes, 43 event ID/version pairs for 25 unique IDs, and the held ETL path observations. 22 offline rejection controls. | No source-level kernel capture scope or decoder handle identity proven; keep `HOLD_SOURCE_SCOPE`. No raw ETL acquired by this recheck. |
| Q03 | [Offline](q03-rt-notices-r1/receipt.json) and [Windows ABI](q03-rt-notices-r1/windows-abi-receipt.json): 21 offline and 6 Windows SDK synthetic record checks. Diagnostic notifications cannot establish positive native STOP counters. | No native positive loss evidence; this workflow did not start ETW. |
| Q04 | [Windows](q04-ekw-r1/windows-receipt.json): new single-attempt E→K→W fixture, 33 exact pipe bytes plus Win32 EOF, just one emitter launch, three matching digests, same held file identity and scoped access denials. [Separate live role probe](q04-ekw-r1/dual-live-windows-receipt.json): actual held process and primary token bindings for two ordinary roles, with 4 matches, 2 swapped rejections and 2 post-exit classifications. Do not combine attempts. | Hosted runner shares the admin domain. Live registration and lease/revocation ports, emitter token attestation, production Candidate and durable custody were not verified. |

Earlier experiment receipts remain in this directory, with the [earlier handoff](https://github.com/eleancorleone-png/DistillFlow/tree/734cecfc9c6afb19182db85d9bf79d916351d578/personal/w07-cloud-q01-q04-r1) preserved.
