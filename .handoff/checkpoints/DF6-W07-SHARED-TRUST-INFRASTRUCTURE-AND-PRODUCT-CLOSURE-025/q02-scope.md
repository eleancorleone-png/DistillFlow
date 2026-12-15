# Q02.PERSONAL.APP-READ.0.2 / P06–P07-R25 (DRAFT_UNADOPTED)

R25 is an additive evidence rule under P07-R24, not a new measuring authority or
an effective contract. R21's [PRD excerpt crosswalk](https://github.com/eleancorleone-png/DistillFlow/blob/a259f8eee211/.handoff/checkpoints/DF6-W07-REAL-ROLE-DEPLOYMENT-AND-PRODUCT-INTEGRATION-021/q02-v1-prd-and-product-coverage.md)
is the inherited FR-05/DEV-01 reference, not a new audit of private originals.

* FR-05: preserve the actual selected fragment with digest, provenance, request
  extent and observed bytes. This is one input to context selection. It does NOT
  prove preservation of the whole source, filtering quality, prefetch/supplement
  policy, complete recovery or aggregate savings.
* DEV-01: one externally selected open object/range is in scope. File discovery,
  symbol/dependency/diff lookup, external processes and all other reads remain
  UNKNOWN. Do not replace [whole BLOB verification](https://github.com/eleancorleone-png/DistillFlow/blob/963685eecf5599109d6c8837c550fdc153bff5fc/distillflow/state.py#L416-L424)
  or backup with a bounded read. In fact, [W06 rejects project backup with w04_state](https://github.com/eleancorleone-png/DistillFlow/blob/963685eecf5599109d6c8837c550fdc153bff5fc/distillflow/state.py#L475-L487)
  (w04_backup_requires_qualified_continuity). A configured Meter uses that state.
  Reopen under one live fixture authority is not backup/restore continuity.

## Exact local claim

Before an externally admitted NEW ordinary-file loan, pin_coverage retains the
project, actor, generation, ACL, CAS revision, selection intent, account and W06
pre-image. attach_metered serializes this bounded-size synchronous loan under the
fixture authority's reentrant lock; this is not a hard time bound. It invokes R23
only once, checks the R24 commit, then uses R22 observe_selected to append one
W06 logical observation. Separate commits: a lost CAS reply or interruption
before Meter may leave a durable attachment but no measurement. That is UNKNOWN;
neither automatic backfill nor a new read is allowed.

With separately supplied expectations, reconcile_coverage compares the R24
terminal, exact CAS and selected bytes to the pinned pre-image, canonical
original Meter observation delta and present row. Account ambiguity, conflicts,
drift or missing evidence deny a match. Matching means historical consistency
of local records only, not proof of temporal order, caller identity in Meter,
a trusted clock, independent observation, fresh permission or settlement.
Only the request offset/size and actual returned application bytes and digest
are described. Journal/SQLite reads, metadata, caches, disk traffic, global
resource/time bounds, ETW and token charges are not measured. Do not count
a CAS and a Meter row as two source reads.

## Adoption gate

Still needed: a justified inventory of mandatory product readers and scope
exclusions, supported recovery or explicit safe refusal on affected operations,
protected externally retained pins/intents and current authority, independent
observation of coverage and terminal facts, rollback/restore non-reissue proof,
independent product-scope review, and a recorded decision binding exact version,
scope, evidence, effective date and transition. No adoption here. Old Q02 stays
HOLD_NOT_ARMABLE and no old or Personal acceptance claim follows.

Reproduce in the R24 flattened Q02 stage plus context_coverage_r25.py and
test_context_coverage_r25.py: python -B -I -S test_context_coverage_r25.py <W06-root>.
Use pinned W06 963685eecf5599109d6c8837c550fdc153bff5fc on Windows, local synthetic data only.
