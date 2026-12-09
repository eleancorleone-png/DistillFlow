# W07 — native order and original-custody checkpoint

Date: 2026-12-09. Scoped source/compile reviews and synthetic builds; no acceptance upgrade.

- **Q02:** A durable database STOP does not revoke an in-flight signed acknowledgment. The original-order comparator treats late, overlapping, missing or uncalibrated evidence as unknown. Independent review verified the follow-up that requires both reads to share the same original held FILE_OBJECT generation and lifetime, and rejects cross-slot record collisions. Four strict compilation receipts and 62 compile-time checks were reviewed, not rerun. The authentic independent native evidence source remains unbound; no workload read or ETW was run.
- **Q03:** The older automatic Sandbox path is explicitly stopped before any dispatch; it did not prove control of a particular guest. RT31–RT33 prepare a separate original-host scope. The reviewed dry-only hook keeps genuine START metadata-only and requires distinct held original dry intent and head objects. It cannot establish external latestness, revocation, genuine one-use consumption, or a native controller-to-reader epoch. No collector started, and no qualifying ETW data was collected.
- **Q04:** The actual native SQLite candidate was independently checked, including direct decoding of the saved synthetic database: two exact original records and the final head matched. The candidate role-release path now freezes the first and independent-readback byte sequences separately before comparing and verifying them. The actual R3 signer, immutable original custodian, independent reader, revocation and semantic verification are not commissioned. No formal marker or service was started.

Reviewed artifact SHA-256:
- Q02 comparator held-object correction: `1f7a6efc4a589a98ab8130382721f5ca8fe219f50dfcf49cc3232b2acf1040f3`.
- Q03 dry-only original binding: `a6b2051b95e08577887656f8392186d2833566bb5d1025d604f7e67817f839b4`.
- Q04 native STORE03: `5b59d46603a649a6c4a2e633a198bd13153f10ce8d21118dfc088e5413e13b75`.
- Q04 release byte custody: `2b01e68fe6ebc4ff017d51e8a9e45ad0345db37cc6984e8c1ff579bcf4122fca`.

Formal acceptance: **not passed**. No phase transition.
