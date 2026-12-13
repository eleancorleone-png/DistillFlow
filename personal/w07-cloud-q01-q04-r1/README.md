# W07 personal cloud verification

These are bounded synthetic or read-only checks, not personal-edition qualification. The owner's physical PC, production Candidates, mainline and original contracts were not changed.

| Lane | Latest verified evidence | Remaining gate |
|---|---|---|
| Q01 | [Windows](q01-joined-r3/windows-receipt.json): one loopback write with two ordinary Windows identities, claim before connect, exact ACK and both EOFs, four denied ledger opens, fresh-process duplicate rejections and cleanup. | Candidate still requires the commissioned backend, original authority registration and same-attempt terminal custody. The R3 fixture ledger is not that authority. |
| Q02 | [Read-only gate](q02-readonly-gate-r1/receipt.json): independently rechecks both pinned workflow source hashes, 43 event ID/version pairs for 25 unique IDs, and the held ETL path observations. 22 offline rejection controls. | No source-level kernel capture scope or decoder handle identity proven; keep `HOLD_SOURCE_SCOPE`. No raw ETL acquired by this recheck. |
| Q03 | [Offline](q03-rt-notices-r1/receipt.json) and [Windows ABI](q03-rt-notices-r1/windows-abi-receipt.json): 21 offline and 6 Windows SDK synthetic record checks. Diagnostic notifications cannot establish positive native STOP counters. | No native positive loss evidence; this workflow did not start ETW. |
| Q04 | [Windows](q04-ekw-r1/windows-receipt.json): new single-attempt E→K→W fixture, 33 exact pipe bytes plus Win32 EOF, just one emitter launch, three matching digests, same held file identity and scoped access denials. [Separate live role probe](q04-ekw-r1/dual-live-windows-receipt.json): actual held process and primary token bindings for two ordinary roles, with 4 matches, 2 swapped rejections and 2 post-exit classifications. Do not combine attempts. | Hosted runner shares the admin domain. Live registration and lease/revocation ports, emitter token attestation, production Candidate and durable custody were not verified. |

Earlier experiment receipts remain in this directory, with the [earlier handoff](https://github.com/eleancorleone-png/DistillFlow/tree/734cecfc9c6afb19182db85d9bf79d916351d578/personal/w07-cloud-q01-q04-r1) preserved.

## Follow-on gates

- [Q01 backend inventory](q01-joined-r3/backend-inventory.json): the frozen Windows object defines four policy functions but still leaves five sealed storage functions unresolved. The fixture journal does not replace the commissioned backend.
- [Q02 ordered callback transfer](q02-buffer-transfer-r1/windows-receipt.json): at SDK 10.0.26100.0 two copied Windows ETW callback buffers and the same one user event passed native handoff and completion checks. Destination stopped explicitly; neither kernel source isolation nor path decoder handle identity is proven.
- [Q03 raw mode discrepancy](q03-mode-r1/receipt.json): both early RT logs returned 0x00400100, not the original strict 0x100. No semantic projection was approved; nine offline controls, no new native positive loss. The returned file target and callback-exit order were not recorded.
- [Q04 combined identity/pipe attempt](q04-ekw-r1/same-attempt-identity-windows-failure.json): a credentialed auxiliary launch failed before final observer evidence. No joined pass or retry. The earlier two bounded successes retain their separate contexts.
