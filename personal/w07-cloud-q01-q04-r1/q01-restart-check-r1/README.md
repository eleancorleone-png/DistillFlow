# Q01 bounded post-exit reconciliation, R1

Linux/offline synthetic data only. With the five exact dependency files in
receipt.json (including the existing terminal_intake.py), run:

    python3 -IB test_restart.py ENROLL_R1_DIR ENROLL_R2_DIR TERMINAL_STORE_DIR TERMINAL_INTAKE_PY JOIN_FIXTURE_DIR

Python 3.12.16 and cryptography 50.0.0 tested. Output is JSON on stdout.
Use a private temporary filesystem with hardlink, POSIX flock and fsync support.
The test uses disposable generated keys and newly randomized attempts. No network,
sender or W07 dispatch occurs. Each of two writers exits before verification.
A parent retains each test reference digest from the writer's stdout pipe, not
from the candidate-provided bundle. A fresh verifier checks exact reference and
packet bytes, prior policy, dual signatures, attempt, generation, object identity,
116-byte terminal and opaque ACK. A second verifier sees a removed publication.

Separate retention demonstrates cross-process binding, not independent enrollment.
The parent and test writers share one account. Replacing the separately retained
pin and the whole history together is not covered. Publication paths are reopened
for diagnostics: not continuous held-handle evidence. This implements neither
D1 sealed::terminal nor sealed::finish. No authentic live authority, revocation,
OS event, crash recovery guarantee, owner-independent custody, W07 release or
qualification follows. Even a match is HOLD_NO_LINK.

Input projections remain fixture-only; no new W07 field semantics. Dependency
enrollment.py carries the frozen D1, D2 and field-map hashes. The reference and
proof formats are strict fixed/length-delimited encodings for this test only.
The consumed_here marker and project are implicit constants of that encoding;
observed fields and signatures are independently rechecked by the prior join.
