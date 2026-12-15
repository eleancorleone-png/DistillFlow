# FILE positive delivery R24 (Windows x64, opt-in E2 committer)

Entry: `file_delivery_r24.deliver_positive_once`. No process activation, signer,
collector, service, broker settlement, grant, or fallback. This is a software
handoff, not a commissioning or acceptance decision. Do not run fixture keys,
test loaders or fixture roles in a deployed process.

## Versioned inputs

Use the full pinned R23 FILE snapshot (eea2a294b13fe58408961512c99c6a9ccff0d460)
plus these additions, retaining the BR003, BR004, same-run handoff, E2 custody
and greenfield module directories on a separately protected import path. Use a
fresh CPython x64 process with stdlib sqlite3 per committer invocation. The
separate verifier must also start clean; never co-load its libsodium with the
committer or BR004 current role. No Python package install is needed. Support
tested with Windows x64 CPython 3.11, Visual Studio 2022 Build Tools and Node
Ed25519 for the test fixture only.

* Use the existing B23 C++20 build with /W4 /WX /MT and
  DF_FILE_B_SCOPE_BYTES=32, DF_FILE_B_NS=file_b_r23. Link both R22 core
  and B23 export adapter to df_file_e2_b23.dll with bcrypt.lib.
  Provision the approved installation and actual SHA-256 out of band.
  Rebuilds need their own approved digest. B16 is not ABI compatible.
* Reuse the existing BR004 libsodium.dll x64 v143 pin
  cf020c31eb50f0979b040e2711adc59a50ac1a4873ab6bbae44e3f0a1869c5e9.
  The isolated replay reads the already available matching binary. No signing
  keys or production binaries are distributed with this source.
* On a new, separately admitted committer store only, provision_delivery
  exclusively creates a canonical absolute-path DELETE-journal SQLite DB
  with a separately assigned 32-byte nonzero journal ID. The committer
  needs local write rights here, not write rights on the effect or custody
  ledgers. Never place it in the immutable binary directory or reset, clone,
  migrate or recreate it for an existing attempt.

## Role and call contract

Supply Admission from a protected launcher using independently authenticated
current enrollment, role/key, receipt object and payload, holder return, original
binding, DLL and journal pins. The holder and receipts cannot provision their
own pins. Effective role separation, journal continuity, protected paths,
trusted scope, dedicated read-only stream ownership and temporally ordered
admission remain EXTERNAL prerequisites.

Use the actual positive handoff from PositiveTransfer.take_positive_once and a
separately admitted owned FileIO. Pass the already authorized dedicated
ordered_authority capability: B23 calls it on borrow, before read and after
read with the exact 160-byte plan and run context. It must verify current
authorization and serialize revocation against the effect. A local signature,
a nominal role, a SQLite ordinal, a snapshot alone or this local reservation
does NOT supply effect-order authority. Do not infer revocation safety from
the synthetic callback. This adapter intentionally has no default authority.

The committer consumes the original transfer, verifies real E2 signatures
before B23 reads it, and closes it. Send the resulting FileAssembly and
positive carrier to the separately admitted verifier via an authenticated
transport. Use existing AuthoritySnapshot, HeldCustody and R16 confirmation;
never rebuild a trusted mapping from this message. The R24 fixture verifies
the E2 signatures and R1 terminal/readback path in separate processes with
synthetic Node keys, fixture current heads and an ordinary file. It does not
exercise a deployed positive writer, BR004 installer/issuer, R16 production
confirmation, real ETW or the broker.

## Failure and restart

One durable SPENT row per E2 attempt commits before assembly. Any failure from
then on, including rejection or interruption at the final callback, is held.
A fresh process cannot respend that attempt on this intact journal. Read
inspect_delivery independently and read-only: UNKNOWN_NO_RETRY preserves an
unresolved reservation, ASSEMBLED_LOCAL retains bundle and carrier digest,
UNOBSERVED_NOT_AUTHORITY reports absence only. None authorizes rerunning the
attempt. An inaccessible, ambiguous or changed store requires independent
reconciliation. A pre-reservation error also grants no retry. Rollback means
withdrawing the software while **preserving** ledgers and all claims. This is
not rollback resistance against a compromised host or a replacement journal.

Isolated test from the pinned greenfield directory:

    python -B -I -S test_file_delivery_r24.py ABSOLUTE_STAGED_DLL_DIRECTORY B23_SHA256

The test stages neither a production account nor a service. Test success is
not a role qualification, old header recovery, release or acceptance.
