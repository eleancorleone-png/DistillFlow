# Q01 registration binding — offline fixture R1

Run `python -B test_enrollment.py` with Python 3.12 and cryptography (tested 50.0.0).
All private keys are ephemeral, generated in the test process only. No key, raw
signature or real evidence is published; the receipt contains case verdicts.
The verifier consumes inputs only, has no signing API, cannot link or dispatch,
and returns HOLD_NO_LINK even on a successful match.

Pinned upstream: DistillFlow dev-handoff 44d42bdb4715061fc2e6781b1be38fd371aca6a0,
under .handoff/checkpoints/ (three SHA256s in receipt.json):

- Q01-Commissioned-D1-20261212/commissioned_d1.inc: stamp, validity and role separation.
- Q01-Commissioned-D2-20261212/read_window.inc: open generation, held binding, prior
  anchor, monotone dual clock cuts and consumed_here state.
- Q01-Commissioned-D2-20261212/independent-evidence-field-map.json: field inventory,
  single-use scope and missing commissioned prerequisites.

This is a new diagnostic projection, NOT a native struct encoding, production
wire schema, live read_current, or implementation of all D1/D2 requirements.
Registration and current-state signatures cover the same fixed-width projection
and ordered public keys. The latter additionally covers a test challenge and
prior/before/after samples. Signature algorithm and field representation are
fixture choices only. Byte digests of the two opaque test records are recomputed.
The 28-byte SID slot is opaque; a valid curve point is not proof of identity.
Clock inputs are supplied, not measured. One projection is checked, not three
live held-object samples. No authorization or authority can be inferred.

No real registrar or observer, protected handle checks, per-record semantic
decoder, enforced challenge freshness, revocation service, atomic reservation,
rollback protection, identity independence, Windows run or qualification.
An unchanged signed tuple can match again; matching never consumes or permits
anything. External custody, actual held-object bindings and same-attempt
reconciliation remain necessary.
