# DistillFlow Repository Operating Rules

Generated for the intentionally empty replacement repository on 2026-12-04 from the owner's active DistillFlow instructions and verified Phase 6 handoff evidence. These are newly initialized control files, not recovered files from the deleted repository.

## Authority and scope

- Owner authority is controlling. Apply this precedence: owner authority, safety, formal requirements, evidence, convergence, efficiency.
- Execute only within explicit, current, task-specific authorization. Never infer authorization from a task name, a prepared handoff, repository rules, or a previous phase.
- The latest explicit owner instruction reclassifies stale execution state, but does not expand its own scope.
- Stop at the authorized boundary. No automatic phase transition, remediation, deployment, or acceptance.
- Work, Codex, paid model calls, dependency installation, formal experiments, and external mutations require explicit authorization. Default execution mode is independent Chat when the task authorizes it.

## Repository lifecycle

- Repository: `eleancorleone-png/DistillFlow` (ID `1483442645`), branch `dev-handoff`.
- The former repository was deleted. This repository is its intentionally empty replacement.
- Never restore the deleted repository, require its old HEAD or branch, or treat historical commit `bde61f2adfa578d73f6dd8b9f5ae4ea1f25a2fae` as a current baseline.
- Do not import legacy prototypes as the product baseline. Preserve only evidence explicitly bound by an authorized handoff.
- `.handoff/AGENTS.md` contains durable rules; `.handoff/STATE.json` is the verified current state; `.handoff/NEXT_TASK.json` is the single current execution entrypoint.

## Evidence discipline

- Retrieve progressively: begin with the current handoff and only open referenced evidence needed for the decision.
- Verify authority, version, SHA-256 hashes, and dependency bindings before relying on an artifact.
- Reuse verified evidence; do not repeat completed work without a specific reason.
- Distinguish source artifacts, target artifacts, derived artifacts, and historical artifacts. A missing target is created when authorized; a missing required source or a mismatch is a blocker.
- Never fabricate missing records, approximate authoritative content, or present an inference as verified evidence.
- A `verified` claim must be backed by an actual tool result or deterministic check. Model self-report is not verification.
- Preserve provenance and exact hashes for derived handoff files.

## Execution and GitHub

- GitHub is the primary archive. Use manual file transfer only as a documented fallback.
- Before mutation, verify repository identity, permissions, actual remote refs, and expected state.
- Use atomic, conflict-checked commits. Never force-update or overwrite unexpected remote state.
- After every remote commit/ref change, read back the branch, commit, paths, contents, hashes, and required bindings.
- If an operation result is ambiguous, inspect actual remote state before retrying. Never blindly repeat a mutation.
- Public repository content must be public-safe. Never commit secrets, credentials, private user data, or restricted holdout material.

## Review, testing, and phase control

- Critical acceptance requires independent review; implementation-side tests do not constitute independent acceptance.
- Fix root causes before symptoms. Regression is limited to the affected scope unless evidence requires expansion.
- After two non-convergent attempts, stop repeated remediation and perform bounded diagnosis; obtain an owner decision for further work.
- Preserve PRD V1.0 and formal acceptance criteria. Never weaken requirements to obtain a pass.
- Formal experiments remain `not_run` unless separately authorized. Runtime gates remain open until their required bindings are actually supplied and verified.
- W04 R2 independent rereview passed bounded offline synthetic validation and the owner accepted only `bounded_W04_synthetic_only`; this is not product/runtime acceptance. W04 implementation remains unauthorized, the candidate Git bundle remains pending separate archive, and W05 implementation remains unauthorized until a separate owner approval.

## Handoff and reporting

- Keep project evidence and machine-readable receipts in GitHub.
- Do not generate routine human-facing reports. Report only blockers and material deviations when owner action is required.
- Every next-task handoff must identify model, reasoning, mode, workspace, required inputs, executable instruction, constraints, and stop condition.
- Never claim a task, test, archive, or phase transition succeeded before actual verification.
