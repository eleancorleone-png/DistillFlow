# CAR-L2-OFFLINE-SLICES-001

Current evidence: [CLOSEOUT.json](CLOSEOUT.json). The earlier [checkpoint](CHECKPOINT.json) records the initial bounded recovery, A, Windows, and CSM counterexamples. It is historical, not a current blocker list.

- [Recovery R2](recovery-r2/README.md): 16 Linux synthetic cross-process fixtures independently replayed byte-identically. Compare from recovery-r2/ with python3 -I car_recovery_oracle.py.
- [Track A](track-a/intake.py): 16 independently replayed structural fixtures, plus a foreign challenge rejection. Use python3 -B -m unittest -q test_intake in track-a/.
- [CSM R2](csm/card.cjs): 25 fixture checks independently replayed byte-identically; Node entrypoint csm/card.test.cjs. Only synthetic frozen-grant/card matching; no real permission or dispatch.
- [Windows](windows/READINESS.md): desk-reviewed static contract, no host session, no execution authority.

PRD remains HOLD. Formal L2, Windows, production permissions and phase change were not run. The next offline slice joins the same attempt across card, structured evidence and recovery before looking for a permissible live test route.
