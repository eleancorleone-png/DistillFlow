# W07 formal commissioning intake — new prospective draft R2

Status: **unissued, no authority, no deployment, no acceptance**. This new document is neither the missing expanded Q04 signing original nor a historical receipt. It does not replace the recovered measurement contract, change the formal acceptance bar, or allocate powers.

## Baseline and inherited gates

- [W07 measurement R3](https://github.com/eleancorleone-png/DistillFlow/blob/e29002cfcfd4358c3afabd60fd78b95216b789a1/.handoff/evidence/recovered/DF6-W07-MEASUREMENT-DESIGN-REMEDIATION-R3.yaml#L1472-L1481): independent registration and observation, evidence custody/integrity, prevention or detection of candidate tampering, independently sealed inventory, independent measurement resolution and independent adjudication. The Candidate must also be unable to modify authoritative evidence; detecting a change alone does not satisfy custody.
- [Q04 D2 intake review](https://github.com/eleancorleone-png/DistillFlow/blob/e29002cfcfd4358c3afabd60fd78b95216b789a1/.handoff/checkpoints/W07-Q04-same-PC-intake-D2-static-review-20261210.json): preserves 15 original-asset slots, including seven signer assets, and seven mandatory ordered signing phases. These are checklist counts, not an identity count or permission grant.
- Earlier records mention eight distinct roles/public keys and Ed25519. Maintain that as a provisional non-waiver hold: the expanded original must resolve its exact normative mapping before any signature or enrollment decision. Do not invent missing role IDs, original bytes, or past signatures.
- [Q04 governance v2](https://github.com/eleancorleone-png/DistillFlow/blob/e29002cfcfd4358c3afabd60fd78b95216b789a1/.handoff/checkpoints/W07-Q04-governance-intake-v2-static-review.json): issued authority is separate from a draft; a separate issued record must bind the exact decision, action, subject and version; originals, current head and active withdrawal status require independent authenticated, contemporaneous readback and half-open validity [start,end). Stale, contradictory, or unknown inputs deny; genesis requires authenticated absence and independently pinned root/custody; successors require authenticated predecessor and sequence.

## Explicit run and disposition conditions

Required together: distinct enrollment, contiguous observation, same-window negative controls and independently resolved totals. Preserve unresolved attribution as unknown instead of filling it from Candidate claims. Candidate claims are optional and only reconciled against authoritative observations; they may not define or modify the measured inventory and totals. Review authorized source/ACL and revision, exact observation and clock boundaries, original artifacts and the independent physical ledger before any adjudication. A denied or not-yet-complete precheck cannot release an effect.

## What to provide prospectively (opaque references only in the GitHub copy)

| Packet | Authoritative source to identify before effects | Independent comparison |
|---|---|---|
| Contract | Full original expanded Q04 contract version with immutable digest and provenance | Check against the recovered scoped R3 design and separately verified subsequent approval decisions; R3 alone is not evidence of acceptance. Any replacement contract needs a distinct Owner decision and review, never a silent substitution. |
| Trust and withdrawal | Registrar delegation, trust root/channel, exact scope, fingerprints, scope of revocation and withdrawal readback | Independently establish provenance, freshness and effective administrative/control rights. Do not collect private keys. |
| Custody and history | Original-object binding, independent custody read access, externally retained freshest reference relative to candidate/shared restore domain | Verify actual history or authenticated first-enrollment absence. Unknown outcomes remain read-only. |
| Isolation and measurement | Admitted candidate revision, protected collection and ledger roles, no candidate-controlled authority, complete collection/closure protocol | Review administration, write, recovery and restore control paths; do not infer from separate names/accounts or host topology. |
| Candidate run and disposition | Prospective exact run caps and separate approved scope, signed record provenance, observed event span, cleanup and abort disposition | Before testing, authorization checks apply. Only after a real run can originals, terminal record, independent adjudication and Owner acceptance exist. |

Common lanes Q01, Q03-FILE and Q03-RT can reuse the packet *shape*, but not role grants, commitments, originals or history. Q02 is a separate acquisition and intake lane; a calibration does not verify FileIO qualification. A split on one machine is acceptable only to the extent actual control separation is independently demonstrated. Same-machine administrative or restore overlap is not evidence of independence.

No account activation, signing, secrets, contact, trust installation, ETW, registration, production commit/dispatch or automatic retry is part of this handoff. Reconcile existing unknown attempts via their original authorized record, never infer absence from a scoped search.

Revision lineage: R1 `f1c6c09a401d61772bcc5be62043a2b620394f43`; R2 incorporates an independent source review of R1. The exact expanded native signing original remains unresolved. This R2 is still a new draft, not that original and not an issued authorization.
