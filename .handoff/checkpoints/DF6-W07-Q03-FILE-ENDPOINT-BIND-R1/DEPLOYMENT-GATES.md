# Q03 FILE endpoint integration, candidate only

At base a1d46ddf, no approved live current issuer, protected custody root,
or independent reader enrollment is available. This patch composes R3's
existing keeper with local phase binding; it does not imply E1 readiness.

- Current: stable enrolled FILE scope for the existing head journal. Phase,
  original FileId and terminal pin, enrolled observer SID, exact lease,
  attempt/generation and independent cut go into a per-phase challenge, not
  a new scope. The approved issuer must independently validate enrollment
  and recompute the challenge; use real revocation and effect-order
  evidence, not a BR003 signed observation or a local clock. If a
  revocation can interleave without independent order proof, remain HOLD.
- Custody: the capture producer and controller are not automatically the
  same effective token. Show exact writer ACL and active handle boundary
  across STOP to restrictive reader acquisition. No untrusted writer,
  rename, replace or backup/recovery controller with effective custody
  override under the scoped threat. Do not map a synthetic ProgramData
  test directory or ordinary runner to an enrolled custody root.
- Reader: reuse BR004 read-only native code, pinned libsodium and BR003's
  readback correlation. Verify a separately enrolled protected reader of
  the **original ETL** and the **distinct archived receipt** as two
  different objects. Bind both to actual STOP/attempt/generation.
  MATCHED_READBACK is not proof of writer close. E2 still consumes
  independently authenticated controller/observer snapshots.
- Single-host eligibility is contingent on actual effective role, owner,
  inherited access and recovery independence under the frozen contract.
  A different SID, DACL, or process alone does not demonstrate protection
  from Administrator/SYSTEM or shared backup/recovery. Do not add local
  accounts or permissions as a substitute for commissioning.

No endpoint registry entries, keys or policies are created by this change.
