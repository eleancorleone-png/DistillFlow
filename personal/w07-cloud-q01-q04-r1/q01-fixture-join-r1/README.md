# Q01 signed fixture reconciliation

Linux, Python 3.12, cryptography 50.0.0 tested. Run:

    python3 -IB test_join.py ENROLLMENT_R1_DIR PINNED_R2_DIR STORE_R1_DIR TERMINAL_INTAKE_FILE

Supply, in order, directories containing enrollment.py, pinned.py, terminal_store.py,
then the path to .handoff/model-tools/q01-terminal-intake-r1/terminal_intake.py.
The test pins all four exact LF sources before import. It uses temporary roots and
in-memory test keys; no original attempt or live credentials.

Registration fixes the projection and project role keys. A separate ledger fixture
signature covers a **readback** challenge over that projection, nonce, terminal
and opaque ACK hashes, source object and root identity, envelope digest, exact clock
brackets, and five hypothetical control labels. The adapter then uses the pinned
store's held-root readback and original byte parser. No input can cause a publish
or send through the adapter. The test producer creates two new synthetic objects
with identical terminal and ACK bytes but different physical bindings.

This is after-the-fact fixture reconciliation, not pre-execution approval, proof
of prior consumption, current revocation, live origin or exclusive custody.
The fixed fixture labels must all differ; even distinct labels do not prove
control separation. All tests share one process and administrative domain.
No policy provenance, protection against whole-store/config replacement,
Windows proof, or replay protection is claimed. Every case returns HOLD_NO_LINK.
