# Q03 FILE real-run admission (no new ETW run)

Input `a0c583a3f0003f472fb6b4b3fc7248e28ff1c6f4`. Verify continuity and
authorization separately. Nothing here authorizes starting an ETW session.

1. Verify authorized launch, one project capture slot, exact sequential FILE
   mode required by E2, and a unique attempt/generation. Enumerating session
   names does not acquire a slot.
2. Admit a continuous metadata handle before STOP on the exact original, not a
   pathname. Keep it live across authenticated successful controller STOP.
   Old same-numeric-handle test is not sufficient; retaining a metadata anchor
   then deriving a restrictive read handle is the tested sharing mechanism.
   Prove it binds the volume and full FileId and that no intervening untrusted
   writes invalidate the externally qualified terminal pin. Reject failures;
   no path reopen and no blind retry.
3. At borrow, before the read, and after it, bind a fresh phase challenge to
   the exact admitted lease, attempt, generation, held file, and observer.
   Use the enrolled independent authority, root, protected revocation state
   and clock, not the local journal or a test root. After a read, equivocal
   responses hold; do not reuse a phase or handle.
4. Keep authenticated controller/observer snapshots and separate archive
   receipt files bound to the exact attempt and original ETL. Verify
   full raw ETL bytes (with distinct receipt FileId), complete read and EOF,
   authenticated outside readback, and a successful writer close. Use actual
   STOP LogBuffersLost for FILE and compare the separate header observation
   per E2. Zero is not positive loss; unknown is not zero.

Evidence limits:

- Native original-host synthetic Windows API probe: restrictive reader
  denied while the synthetic writer is present (32), allowed after close from
  the retained original anchor (distinct HANDLE, equal volume/FileId), and
  denies a new writer (32); exact data and EOF observed. No ETW/STOP or
  admitted production roles.
- Historical [Actions run](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49155635471/job/151212396475)
  used a continuous attributes handle plus ReOpenFile; exact source
  `1f72b86b16c20f840f95fe2a936a7bac5a620061`. Its private/in-proc log mode and
  0-to-0 FILE losses are diagnostic only, not the exact E2 sequential profile
  or positive evidence. No promotion to personal acceptance.
- Fresh private Library restore of the prior ordinary FILE raw pair was matched
  to the public worker receipt; this verifies preservation only.
- Live authority, independent custody and protected readback remain
  NOT_CONFIGURED. No original deployment, credential change, capture slot
  acquisition, ETW activity or acceptance gate closure in this batch.
