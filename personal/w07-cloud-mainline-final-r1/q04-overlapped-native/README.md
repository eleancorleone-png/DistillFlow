# Frozen Q04 EOF adapter, native component proof

This fixture links the exact PR #44 C / H blobs
[e87f605b](https://github.com/eleancorleone-png/DistillFlow/blob/44d42bdb4715061fc2e6781b1be38fd371aca6a0/.handoff/model-tools/q04-personal-overlapped-observer-r1/q04_overlapped_eof_r1.c)
and c80919151fc9efcc6e574c8e217fb4a2bba756a6 from the R2 tree. The fixture
claim symbol is not a live authority. The test uses a private first-instance
local byte pipe and finite test data, no existing process or account.

The pending case retains the I/O request memory until confirmed complete.
[CancelIoEx](https://learn.microsoft.com/windows/win32/api/ioapiset/nf-ioapiset-cancelioex)
does not itself prove completion. No deployment or privilege escalation.

All five production bindings remain HOLD:
- df_q04_k_verify_capture_origin_r1: approved original release, primary E and same-attempt capture origin.
- df_q04_k_claim_capture_once_r1: current independent authority with revocation and one-use claim at use.
- df_q04_k_read_raw_eof_once_r1: authentic same-stream transport, all-writer closure and safe native request lifetime.
- df_q04_read33_acquire_verified_lease_r1: pre-enrolled W, protected original and actual read-only access.
- df_q04_read33_confirm_verified_lease_r1: point-of-use role, scope, revocation and same-held independent custody.
Existing R1 durable authority and W status R2 are separately scoped fixtures.
They do not prove an authorization fence at the actual effect or same-run E/K/W.
