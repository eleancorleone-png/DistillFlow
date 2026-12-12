# DF-RESEARCH-001 — Living research manuscript

Date opened: 2026-12-10. Public working draft, not an accepted or submitted paper.

- [Manuscript](MANUSCRIPT.md)
- [Evidence register and publication gates](EVIDENCE.md)
- [Related work](RELATED_WORK.md)

## Update protocol

This branch is independent of main, dev-handoff and vision-archive. Engineering acceptance is authoritative in the engineering records; paper text cannot authorize deployment, change PRD, weaken acceptance, or substitute for independent review.

For each material new W07 breakthrough, verified failure, changed design or relevant prior-art discovery:
1. Read current manuscript, evidence register, and new original GitHub receipt/checkpoint at a pinned commit; check its scope, provenance, limitations and independent review status.
2. Record exact source links, dates, artifact and commit/blob identity, observation vs author claim vs independently reviewed result; deduplicate by immutable evidence identity.
3. Update affected manuscript sections, evidence ledger and related work if applicable. Preserve prior claims/versions in Git history; explicitly retract superseded claims and record negative findings.
4. Increment manuscript revision and append a dated changelog entry here only for a material update. Never promote a static/synthetic/preflight result to real runtime, formal acceptance or product-wide outcome.
5. Read back changed files, report links and commit SHA, and stop on conflicts or missing evidence rather than reconstructing it.

Only write documentation within research-papers/research/DF-RESEARCH-001. No modifications to engineering/vision branches, no code implementation, no new paid runs, no Work/Codex/external-model calls, no formal experiments, no new private data publication, no venue submission without explicit authorization. Periodic monitoring is separate from this documented workflow and depends on available permissions and task scheduling. A GitHub commit does not establish novelty or peer review.

## Change log

- R0 / 2026-12-10: initial English working manuscript, evidence register, preliminary related-work register, publication gates. Engineering W07 full qualification not established. Author identity and submission pending.

- R1 / 2026-12-12: selected pinned evidence E09–E16 on reference token binding, native dry short read, identity-alias counterexample, synthetic loss reconciliation, and suspended Job diagnostic. Formal gates remain HOLD. Remaining changed artifacts not yet substantively reviewed; R0 baseline remains the lower bound for future intake, deduplicate E09–E16 by blob identity. Related work unchanged.
