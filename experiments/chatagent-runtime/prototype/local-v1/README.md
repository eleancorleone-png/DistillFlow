# CAR local-v1: bounded offline candidate

Run `python -B -m unittest -v` in this directory. Python standard library only.

One owner, one registered synthetic fixed-sum action, durable SQLite transitions, single-claim lease, atomic single receipt, exact retry receipt readback, and a separate read-only verification connection. No provider API, network, shell actions, background execution, historical store recovery, or live plugin connection. Supplied caller identity is trusted input from a future host adapter, not authentication. The test ledger is not protected against an owner with direct file write access, and the wall-clock lease is not evidence of clock/rollback resistance. Do not deploy or use for real actions.

Author-run cloud Linux result: 13/13 with Python 3.12.16 and SQLite 3.53.1. Source SHA-256 `2fd9d1917cfce611d010ebb58919ebb713fcb20aa8680db328077955263b56a5`; tests SHA-256 `baf18ee5c74782684b3e4eacdc8056f23fcf691dd5faaa2fc76cbc77ceb759a2`.

Next: independent review, then a mock plugin adapter that authenticates owner server-side, exchanges opaque run handles rather than forwarding privileged identities, returns a verifiable receipt, and stops on an unknown outcome. Real plugin enablement and privileged action are outside this candidate. Android and web synthetic launch proofs remain separate; Windows client remains untested.
