# Q03 FILE: same-run handoff candidates

Base: `dev-handoff@fee2d2f21ad84c70611f7e8720092669347074db`.
Additive candidates; BR001–004, P008, and the passed BR004 synthetic kit remain unchanged.

| Surface | Reuse and code added | Check and limit |
|---|---|---|
| Held ETL | `q03_file_held_handoff_r2.h` wraps the BR001 keeper and P008 carrier. A dedicated, serialized keeper pins the admitted handle before STOP and checks its volume/FileId and attempt/generation at borrowing and both confirmations. Exports a local result only after a consistent read and confirmed close. | AMD64 MSVC 14.44.35207, SDK 10.0.22621.0, /W4 /WX /c succeeded; no link or run. Linux C++17 shim tests passed. This does not authenticate STOP or replace E2. |
| Receipt writer | `owned_writer_handoff.py` composes BR004 WriterPort and BR003 durable INTENT, closes one transferred exclusive writer handle before yielding a local handoff record. | Seven unit tests use real SQLite but synthetic native operations; no production invocation. A local close record is not a remote authorization. |
| Current authorization | The strictly additive BR003 patch records a terminal refusal on verifier exception, preventing another verifier call on the same reserved challenge. | Actual SQLite DELETE-journal regression. No current endpoint, trust root, or fresh independent cut/time configured; a signed observation is still not a grant. |
| Protected receipt readback | `readback_handoff_r1.py` uses BR004 ReadbackPort, verifies a detached signature via pinned libsodium against an externally admitted reader key, then calls BR003 to correlate an exact prior intent. | Six tests with real Linux libsodium and SQLite. Windows protected-loader and actual independently admitted reader not exercised. Receipt object ID is not ETL ID; the signature does not prove writer closure or independent control. |

The original FILE observer ABI header is a pinned existing P006 build input
(SHA-256 `ed9b149326e0ba6d79fc1e6e0e4371ab495d5eb03694bf8d923932eaa7180301`),
not a header recreated for this candidate. The Win32 shim under `fixtures/`
is strictly test-only; do not put it on a native build include path.

For local reproduction, take exact BR003 `file_workflow_r1.py` into a new
staging directory and apply `file_workflow_r1-verifier-terminal.patch` with
`patch --fuzz=0 -p1` there. Put the candidate directory, that staging
directory, and the exact BR004 port directory on the test import path.
Use the original and patched source paths for `test_verifier_error_no_retry.py`.
Compile the shim-only C++ self-test with the exact BR001, P008 and pinned P006
observer headers. For the original Windows object-only check, compile a unit
that instantiates both methods with the real SDK, not the test shim.

Deployment still requires three actual, separately admitted sources: the
same-run ETL holder/independent custody, live current-authorization with the
exact role and phase, and an independently governed protected reader with a
current admitted key. No new authority is created by this code. A receipt
file's ID or digest cannot stand in for the retained original ETL. Actual
ETW sharing compatibility across STOP is unverified: preserving the ID
does not itself establish exclusive post-STOP access. No new capture,
credential or ACL changes, real dependency binding, or frozen gate closure.
