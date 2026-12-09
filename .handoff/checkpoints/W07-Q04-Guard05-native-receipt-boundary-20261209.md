# W07 Q04 — native receipt boundary and byte-exact storage review

Date: 2026-12-09. Offline scope only.

- The SQLite evidence store commits exact private receipt bytes and the associated hash-chain row together and verifies both in a read-only snapshot. The author passed 15 on-disk tests; independent static review verified the exact source change and inspected the tests, but did not rerun them. A stored row does not confer dispatch authority.
- The actual Guard05 recorder and setup flow, with a mocked system backend, produced 38 synthetic original-format rows. The format adapter preserves original bytes, validates type and scope, and refuses duplicate, out-of-order, mismatched, and non-schema data. Six author tests passed. Independent review verified the package and recomputed the bound digests for all 38 archived synthetic rows; it did not rerun the emitter.
- Implementation lesson: do not reserialize a receipt into a replacement original. Store the immutable original bytes and the validation projection together, check the existing predecessor in the same transaction, and obtain independent authenticated acknowledgment of the committed original. A matching digest alone does not prove signing identity, durable authority, or restart replay protection.
- The Guard05 producer is not yet connected to the reviewed SQLite backing in this checkpoint. No service or diagnostic ran.

Reviewed SHA-256:
- SQLite v3 source: `3fe6ef62080ba05310991f0d2d84cf3cfad560e173aea7e5cd5e3e7900863aff`.
- Guard05 format-boundary package: `2d11c3078a089235abc1a9b89461a2b4e209ae035b5b97319dad6b133abb3146`.

Formal acceptance: **not passed**. No phase transition.
