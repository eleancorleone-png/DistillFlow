# W07 Q04 — SQLite receipt transaction core R2

Date: 2026-12-09. Scope: detached transaction-core implementation and targeted static review; not native qualification.

- An immediate SQLite transaction commits the unique spend and first evidence row together. A definite precommit duplicate is a conflict. Once a commit has been attempted, exceptions from identity verification, connection close or acknowledgment become unknown; quarantine the writer and reconcile read-only, never redispatch.
- The author passed 9/9 tests with real on-disk SQLite, including committed data with a simulated identity-check failure, an exception at first commit, and a definite precommit duplicate. Independent review verified source hash and exact change, and inspected the test definitions without rerunning them.
- A missing row is **not** authority to retry. This module does not issue grants or dispatch. A protected independent one-use claim, exact authenticated receipt readback, original-file and journal custody, and separately enrolled signing/observation identities remain required.

Source SHA-256: `8d01bb3d04a08290532b55a07c5cfdf1956788ad08e20db5926c600268621009`.

No Windows deployment or native capture. Formal acceptance: **not passed**. No phase transition.
