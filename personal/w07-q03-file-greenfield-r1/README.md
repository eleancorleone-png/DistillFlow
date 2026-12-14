# W07 Q03 FILE clean-line R1
This branch adds a new FILE implementation root without reusing the prior executor, its permissions, runtime state, or ETL. The inherited history remains a reference, not an input to a new trial. Old pending work retains its exact historical disposition. Branch creation does not authorize capture.

The first implementable unit is the offline intake core, replayable via `node test-evidence-intake.cjs`. Its verifier is an explicit boundary; no production verifier is configured. A fixture can exercise logic but never grant dispatch, release a lease, or accept a trial.

Practical lessons carried forward:
- Before START, the future controller must have a proven single project lease and actual same-run authorizer, custody and separate observer. After START, failure stays with the same attempt and only the original controller may STOP an owned session; recovery reconciles, never blindly replays.
- Separate runtime STOP, protected readback and positive FILE loss. The original STOP and corroborating header share one scope. Do not reinterpret kernel metadata or 4663 as writer authority; no blanket masking of controller mode flags. Same-host is not itself proof of independent roles or protected recovery.
- Use a single native clock, exact object identity, native errors by stage and an inert rehearsal before granting live admission. Keep private identifiers and originals out of public files.
- Any eventual live implementation needs one authenticated start authority for Q02/FILE/RT, same-generation readback, and the frozen E1/E2 evidence path. This branch does not create a second production slot and does not remove or reclassify historical artifacts.

Update: [native E2 read-only verifier and test report](./native-e2-receipt.json), [future start and same-handle stop boundary](./START-BOUNDARY.md). The metadata evaluator requires literal synchronous true and immutable inputs; it cannot substitute for native E2 bytes.

Controller update: [native fail-closed controller tests](./controller-receipt.json) and [exact reuse/authority gaps](./CONTROLLER-PORTS.md). No production port bound.

[Bounded closeout](./bounded-closeout.json) · [Real endpoint commissioning boundary](./COMMISSIONING-BOUNDARY.md). No rerun or simulated substitution for unavailable endpoints.
