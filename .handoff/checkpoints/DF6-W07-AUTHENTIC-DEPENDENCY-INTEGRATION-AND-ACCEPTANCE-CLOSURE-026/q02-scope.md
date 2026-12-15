# Q02.PERSONAL.APP-READ.0.2 / P06-P07-R26 (DRAFT_UNADOPTED)

Additive, not an adoption. Retain [R20 P01-P07](../DF6-W07-PERSONAL-INTEGRATION-AND-SHARED-INFRASTRUCTURE-020/Q02-PERSONAL-0.2-DRAFT.md), [R24 P07](../DF6-W07-CRITICAL-DEPENDENCY-CLOSURE-AND-PRODUCT-COMMISSIONING-024/scope.md)
and the R25 claim for original selected bytes, the exact command and one logical observation.
Use the existing [verified V1 PRD sections](../DF6-W07-REAL-ROLE-DEPLOYMENT-AND-PRODUCT-INTEGRATION-021/q02-v1-prd-and-product-coverage.md).
No new private-original evidence. Old Q02 remains HOLD_NOT_ARMABLE.

## Product boundary

The R26 read-only application API find_selected consumes real R25 attachment,
CAS and Meter records from the pinned W06 fixture schema. It runs only inside
the caller's project and active generation; it does not claim a shipping UI,
automatic workspace integration, qualification or independent enrollment.
A client must supply a separately retained catalog digest over the exact
ordered entries plus anchor water. Each version carries the R22 selection,
R25 pin, returned size and digest. The digest binds these logical associations;
it cannot itself authenticate any of them. Do not rebuild an expected catalog
from the store being checked. Up to eight labels and two ordered, distinct
revisions per label, one project, actor, account and ACL generation. This is
a query limit, not a PRD limit or global I/O budget.

| Need | What can now be queried | What stays unknown or unimplemented |
|---|---|---|
| DEV-01 files | Exact logical name within an explicit catalog; named lookup reads only its selected pair of attachment BLOBs. | No path proof, repository traversal or inventory completeness. A label is not a file ID. |
| DEV-01 symbols | UTF-8 selected prefixes starting at zero; direct module-level Python function, async function and class names with 1-based syntax line spans. | No nested/member or other-language indexing. Invalid, oversized-token or unsupported input marked unparsed. Absence in a selection is not absence in source. |
| DEV-01 dependencies | Exact module text in top-level import/from syntax of the selected revision. | No import or code execution. Relative targets, aliases, runtime resolution, conditional/transitive dependencies, relevance, prefetch and supplemental reads are not proven. |
| DEV-01 version changes | Single minimal contiguous replacement interval per retained pair, raw bytes with exclusive ends. Order is W06 commit order, not Git ancestry. | No repository status, external changes, deleted/unselected files or whole-file assertion. |
| FR-05 original and recovery | Reconcile exact R25 original CAS/Meter evidence, then verify the whole retained BLOB via [State.read_artifact](https://github.com/eleancorleone-png/DistillFlow/blob/963685eecf5599109d6c8837c550fdc153bff5fc/distillflow/state.py#L416-L424) and external count/digest. No source reread or observation reissue; metadata results only. | Preserving the full selected BLOB is not preserving all source, proving EOF, obtaining a file backup, ranking or establishing lossless recovery of other context. |

Only the original ReadFile request has the inherited 8192-byte limit. Parsing,
database reads including integrity checks, journal and terminal reads, other
processes, caches, physical I/O, token savings, clocks and settlement are not
measured by the new API. The index is computed in memory without a second
durable index or discovery service. No claim of zero unobserved activity.

## Recovery and adoption

A stale catalog water, changed grant, account ambiguity, inconsistent selection
or damaged selected BLOB refuses the query without partial output. For a named
lookup, unselected records are not certified. Reopening with the same live
fixture authority and original terminal records works; the query is not an
authority for another attempt. A loss between commits remains UNKNOWN.

[W06 backup_project](https://github.com/eleancorleone-png/DistillFlow/blob/963685eecf5599109d6c8837c550fdc153bff5fc/distillflow/state.py#L475-L487)
with configured w04_state still refuses even with the backup grant. Do not drop
the Meter row, copy partial tables or fall back to an older snapshot. Whole
database and host rollback, lost or co-rolled pins, boot continuity and power
loss are not solved. A supported backup path requires an independently retained,
authenticated high-water/intent head covering all affected ledger, Meter,
attachment and ACL state; fence prior attempts and refuse ambiguous recovery
before a new generation can act. A current qualified holder, protected terminal
and independent confirmation are external dependencies, not generated here.

Adoption still needs the full supported reader inventory and caller wiring,
proof of covered returns and failures, durable prevention of re-issue across
recovery, real protected sources, independent product and risk review and a
recorded scope/version/evidence/effective-date decision. No P01-P07 waiver,
adoption, qualification, registration or acceptance. Do not reuse as old ETL.

Reproduce in the existing R25 flattened Windows Q02 stage plus both R26
Python files: python -B -I -S test_selected_index_r26.py <W06-root>.
Pinned W06 963685eecf5599109d6c8837c550fdc153bff5fc, Python 3.11 stdlib.
Synthetic local files and W06 fixture only.
