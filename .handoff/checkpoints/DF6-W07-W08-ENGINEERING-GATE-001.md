# DF6-W07-W08-ENGINEERING-GATE-001 — Engineering Quality Governance Engine (EQGE)

Decision date: 2026-12-14 (UTC+08:00)
Status: owner-approved strategic requirement; implementation deferred; not yet designed, implemented, reviewed or accepted.
Placement: mandatory transition after W07 completion and before W08 initiation. Not an R5 item. Do not expand or interrupt current W07 closure. No W08 implementation until the transition gate is independently reviewed and accepted by Owner. The W07 completion scope must be explicitly recorded; this decision cannot silently convert personal acceptance into formal acceptance or waive existing formal gates.

## Objective and scope
Optimize lifecycle engineering time, unexpected rework, correctness, evidence quality and predictability, not merely speed or audit count. All project development after W07 closure shall use risk-adaptive engineering governance (DistillFlow, CAR, AEM, model/tool registry, financial research, MITA and future projects). High-risk work uses a strict process; low-risk work uses a proportional simplified process. No blanket claim of zero defects or zero rework. EQGE itself follows the same standard, bootstrapped by an independently reviewed, frozen manual policy until the engine is qualified; it cannot certify itself.

## Mandatory capabilities (EQ-01..15)
EQ-01 requirements and executable acceptance contracts; EQ-02 early native validation of architecture/environment assumptions; EQ-03 formal models and appropriate proof/model checking for critical state, concurrency and invariants; EQ-04 independent architectural counterexample review before implementation; EQ-05 early real vertical slice; EQ-06 property/state-machine testing; EQ-07 independent reference implementation/differential testing for critical components where feasible (document any limitation, do not silently waive); EQ-08 continuous native validation; EQ-09 automated fault injection in authorized isolated environments; EQ-10 historical counterexample regression; EQ-11 deterministic evidence checks; EQ-12 architecture change impact and revalidation; EQ-13 independent cold review with technical correctness, evidence authenticity and reviewer independence separately assessed; EQ-14 AEM evidence tracking/readback; EQ-15 stage gates enforced through approved interfaces, no automatic release on incomplete prerequisites.

## Provisional scoring policy (design/calibration required)
Score each dimension 0..5 from traceable facts; score = sum(weight * dimension / 5). Initial weights: threat/security exposure 25; failure impact 20; implementation difficulty 15; external dependencies 10; change blast radius 10; irreversibility 10; evidence uncertainty 10. Use exact continuous intervals [0,20), [20,40), [40,60), [60,80), [80,100] for E1..E5. These weights and thresholds are proposals, not validated production rules. Unknown is explicit, never zero. Record rationale, evidence references and policy version for each input.

E1 minimal: basic validation and archive.
E2 low: requirement check, implementation, unit tests and archive.
E3 medium: design review, integration tests, independent review and evidence.
E4 high: full architecture/assumption validation, formal model as applicable, native experiments, vertical slice, property/fault testing, regression and independent review.
E5 critical: full applicable EQ-01..15 with independent reference/differential validation, explicit trust/authority assumptions, strong evidence and mandatory Owner release decision. Missing prerequisites remain HOLD. No formal proof is evidence of unmodeled environmental properties.

## Mandatory non-bypassable rules
H01 forced escalation: core authorization, critical trust boundaries or major irreversible/high-impact actions automatically E5 regardless of weighted average. Severity floors are not averaged away.
H02 risk propagation: assess dependency, interface, shared-state and end-to-end blast radius; a nominally low-risk component on a critical path must be re-evaluated and inherit the minimum grade required by its actual influence.
H03 dynamic reclassification: new facts, changed dependency, architecture, environment, threat or scope invalidate affected decisions/evidence; re-evaluate and re-run required gates before release.
H04 unknown conservatively handled: missing material evidence, unresolved critical assumptions, ambiguous scope or policy errors cause conservative escalation or HOLD; never infer low risk or pass. Record unresolved inputs explicitly.
H05 no unauthorized downgrade: AI cannot lower risk to save time, quotas or review effort. Any permitted downgrade needs new verified facts, documented rationale, independent review and appropriate Owner approval; hard floors cannot be waived by scoring or convenience. Preserve historical decisions and audit trail.
H06 authorization and evidence separation: classification, evidence validation and release authority are separate; AI proposals or AEM index entries are not acceptance evidence. Never grant new execution permissions, bypass user/platform approval, or claim independence from separate sessions alone. Existing project gates and scope limits remain intact.
H07 policy integrity: pin versioned policy, inputs, outputs and evidence; reject stale, malformed, contradictory or missing material inputs; enforce deterministic fail-closed decisions and preserve decision lineage. A changed policy requires separate review and requalification.

## Planned work packages (not authorized to execute now)
P0 inventory existing engineering rules, historical W07 counterexamples, workflow and acceptance prerequisites; freeze a bootstrap policy and define schemas.
P1 deterministic scoring/classification, forced floors, dependency-aware impact propagation and explainable decisions.
P2 versioned workflow templates, evidence contracts, gate state machine, reclassification and change control; read-only/dry-run integration first.
P3 programmatic validators, test adapters, formal-model adapter contracts, AEM evidence indexing/readback and tool registry integration where available; existing AEM does not itself decide acceptance.
P4 independently constructed fixtures and tests: score boundaries, unknown inputs, escalation, dependency cycles, policy changes, stale evidence, unauthorized downgrade, contradictory evidence, incomplete gates, safe low-risk simplified paths; replay selected historical cases without rewriting their verdicts.
P5 bounded pilot on representative low/medium/high/critical components; compare predicted versus observed rework, turnaround, verification cost and missed issues. Independently review policy and implementation; obtain Owner acceptance before W08. Missing or unqualified external integrations cannot be silently treated as operational.

## Minimum V1 acceptance contract (to be refined and independently approved)
Deterministic reproducible classification with reason codes, hard floors and explicit unknown handling; versioned machine-readable policy and grade-specific execution plans; no release without required evidence/approval; change invalidation and dependency handling; regression and independent cold review of the engine; bounded pilot with measurable overhead and evidence; AEM archival/readback and reproducible package. No requirement to build all future CAR/tool integrations or invent an independent trust domain before W08; if any is necessary for an actual gate, keep that gate HOLD rather than pretend it is satisfied. Establish exact test corpus, threshold calibration and acceptance criteria before implementation. Track total lifecycle time, unplanned rework hours, escaped defects and false escalation/downgrade rates; do not claim savings until measured.

## Scheduling and boundary
Owner decision: focus resources on EQGE only after W07 closure; W08 blocked until EQGE minimum operational V1 passes its own acceptance. Proposed estimate under available parallel agent resources and continuous access to needed environments: prototype 2–3 days; minimum independently accepted V1 7–12 days; mature generalized system 3–5 weeks. Estimates are provisional, not deadlines or measured durations; external integration/availability and findings can extend them. This archive records design intent only; no code execution, paid resource authorization, W07 changes, W08 launch, policy deployment or acceptance is implied.
