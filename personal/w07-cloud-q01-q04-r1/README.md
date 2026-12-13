# W07 personal cloud verification

**Return-to-host starting point:** [W07 personal preflight pack](w07-personal-preflight-r1/README.md). It verifies 14 frozen archive inputs and reports five separate HOLD rows, with no original host probing, launch or acceptance. Q02 [hosted fixed-capability checklist](q02-readiness-r1/windows-receipt.json) is not source authorization.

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

## Latest hosted and offline results

- [Q01 fixed verifier](q01-enrollment-check-r2/receipt.json): 61 original and 24 follow-on checks. The same fully re-signed, substituted-key input that matched the unpinned fixture is denied by a previously pinned verifier. This does not commission the sealed backend or establish authoritative key registration or anti-replay.
- [Q02 completion gate](q02-completion-gate-r1/receipt.json): 16 checks. Natural file traversal and an explicit buffer-stream stop are different. Two completed buffers are not proof of natural stream EOF, a protected decoder handle this run, or a kernel source.
- [Q03 raw native trace](q03-rt-order-cloud-r1/windows-receipt.json): one owned provider/event, callback exit markers, raw QUERY and STOP mode `0x00400100`, returned offset 2170 with empty slot. ProcessTrace returned during STOP. Zero native loss; strict original join remains HOLD and no independent witness or cross-generation provenance is proven.
- [Q04 same-attempt R2](q04-ekw-r1/same-attempt-identity-r2-windows-receipt.json): a new held emitter's ordinary primary token matched before its one resume; 33 exact pipe bytes and Win32 EOF, same-file digest and observer readback match; temporary accounts and workdir absent. No older attempt was replayed. Candidate, live grant and revocation, independently durable custody and full process/handle provenance are not established.

## Terminal object and one-use lease follow-on

- [Q01 Linux terminal store](q01-terminal-store-r1/receipt.json) independently passed 30 checks, including child interruption and no-overwrite publication. [Windows hardlink companion](q01-terminal-store-r1/windows-receipt.json) checked 116 exact synthetic terminal bytes, held IDs, EOF and rejection of a same-digest different object. Neither result commissions the real protected backend or proves independent custody.
- [Q02 installed schema](q02-kernel-schema-r1/windows-receipt.json) validated names, input types and order for 18 fields across three pinned descriptors. It captured no events and leaves source scope unqualified.
- [Q03 FILE fixture](q03-file-held-cloud-r1/windows-receipt.json) records QUERY before the event, STOP and five exact post-STOP file reads. All native loss deltas were zero; first custody is after STOP, decoder is path-based and no independent observer is verified.
- [Q04 test-marker lease](q04-test-lease-r1/windows-receipt.json) passed 17 checks on Windows as on Linux. No execution callback: the only effect is an inert SQLite marker. A caller who restores both journal and current head can conceal consumption, so this is not an independent authority or production lease.

- [Q04 worker exit and readback](q04-worker-restart-r1/windows-receipt.json) independently verified on Linux and hosted Windows: original worker exited with no ACK, parent held the raw synthetic object and sent its bytes to a fresh reader; a single write, zero replay and eight HOLD cases. Reader did not open the file itself; the latest head remained volatile under the same controller.

## Combined checks and holder restart

- [Q01 combined fixture](q01-fixture-join-r1/receipt.json): 41 cases verify registration, consumed-state assertion, attempt/generation, same held object, terminal and opaque test ACK together. Real authorization, sender provenance and independently commissioned storage are not verified.
- [Q02 synthetic decoder](q02-synthetic-decoder-r1/receipt.json): 386 checks, including exact version selection across two equal-sized Read layouts and malformed inputs. No live source, file-identity linkage or native collection claimed.
- [Q03 split input gate](q03-split-input-r1/receipt.json): separate immutable FILE and RT evidence, 24/24, both counters 0→0, no cross-run join or admission. Real positive-loss/independent witness requirements are unchanged.
- [Q04 holder restart](q04-holder-restart-r1/windows-receipt.json): 12 matching expected verdicts in Linux and hosted Windows. Fresh readers recover sealed files while a caller retains the current pin; a stale target copy is rejected. Simultaneously replacing the target and the trust pin is a demonstrated counterexample, not a protected external provider.

- [Q02 native SDK parity](q02-synthetic-decoder-r1/windows-sdk-parity-receipt.json) matched three synthetic records and 18 decoded fields, without TDH, ETL or real event collection.
- [Q03 FILE across STOP](q03-file-across-stop-cloud-r2/windows-receipt.json): after one first-party marker and one documented flush, a held handle survived STOP; ReOpenFile checked the same volume/file ID, two exact 32,768-byte reads and EOF. The decoder still opens a path, custody was the same controller, and all loss deltas were 0. The first attempt remains a [file-not-found HOLD](q03-file-across-stop-cloud-r1/windows-hold-receipt.json); changing both path naming and flush timing does not isolate its root cause.

## Latest targeted continuity and role tests

- [Q01 restart readback](q01-restart-check-r1/receipt.json): after two writer exits, fresh verifier processes compare the 116-byte synthetic terminal and opaque ACK with a prior same-UID parent pin. 21 checks, no actual dispatch or independent continuity.
- [Q02 range adapter](q02-range-adapter-r1/receipt.json): pinned short read covers only [3072,4096), 1,024 bytes; 7,168 of the requested bytes were not returned. No archived raw ETL or authentic source binding, qualified bytes remain null.
- [Q03 terminal observer](q03-rt-terminal-observer-cloud-r1/windows-receipt.json): separate process has scoped handles, observes real controller process and consumer thread exit after a one-event RT test. A handshake is not independent callback return evidence. Zero loss and the unmodified strict gate remain HOLD.
- [Q04 scoped ACL](q04-held-acl-win-r1/windows-receipt.json): two ordinary identities, 22 requested mutation/administrative/file access rights denied by Win32 while holders allowed sharing, plus own scratch write/rename/delete positive control. No destructive operations on protected objects, cross-admin resistance or real custody/issuance.
