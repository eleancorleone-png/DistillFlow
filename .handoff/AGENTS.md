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

## Standing archive authorization and task completion gate (Owner approved 2026-12-06)

- Owner approved historical archive recovery, standing limited GitHub archive authorization, and archive-protocol remediation. This is explicit continuing authorization, revocable by the Owner, for public-safe task artifacts, evidence receipts, review verdicts, explicit owner decisions, and reconciled handoff metadata on `dev-handoff` only. Use Chat + GitHub connector by default; no additional approval for this scope.
- Separate execution authority from archive authority. A read-only task or `github_mutation: false` prohibits mutations during task execution and review; after its result is finalized, a separate archive-only transaction may use this standing authorization, unless the Owner explicitly prohibits archival itself. Never use archival authority to modify product code, import candidate branches, expose private material, execute formal experiments, authorize acceptance, start Work/Codex, or transition phases. Preserve stronger task-specific restrictions and all formal gates.
- At every task start, read this file, STATE.json, NEXT_TASK.json and necessary evidence from the actual remote branch. If stale or conflicted, reconcile with actual source evidence and owner instructions before relying on it. Retrieve available library/conversation sources before requesting manual transfer. Do not rerun completed work to replace missing evidence.
- At every task result, review result, and owner decision, create a separate archive-only transaction: collect complete public-safe artifacts and receipts, bind their source/version/digest and exact owner scope, update STATE.json and NEXT_TASK.json consistently, commit atomically using expected parent/ref with no force update, then read back remote ref, commit, paths, bytes/blob hashes and bindings. Do not duplicate identical artifacts. Keep originals distinct from extracted copies and summaries; never promote unverified data to authoritative evidence.
- Track execution_status independently of archive_status. Task closure requires remote archive verification. If archive cannot finish, mark archive_pending (or archive_blocked with reason), retain completed execution/review verdict, and record a recoverable locator, missing items and next action; never claim archival complete. Do not authorize the next task automatically. A subsequent task must reconcile relevant pending archive/dependency gaps, without rerunning verified work or inventing approvals.
- Public-safe only: do not publish restricted holdouts, personal information, credentials, private conversation logs, binary packages without explicit publication permission, or content whose safety is not established. For restricted material keep a minimal safe index with verified locators/digests where permissible; never claim the original is publicly archived.
- This policy is not a background service. The agent must actually invoke the connector and verify the remote result before closure; if the connector is unavailable, report archive_pending and do not assert success.

## Standing governance clause E (Owner approved, v1.2, 2026-12-16, UTC+08:00)

- Read [clause E: independent professional judgment, constructive dissent and contract correction](./governance/contract-challenge-and-constraint-deadlock-policy.md) together with clauses C and D for subsequent engineering and handoffs.
- Two effective non-convergent rounds trigger contract-reasonableness review; demonstrated contradictions can trigger it immediately. Challenging a contract is not execution failure. This clarifies the existing two-attempt remediation rule: obtain an Owner decision only when a material change or continued work exceeds current authorization; otherwise proceed within explicitly granted scope.
- The existing requirement not to weaken requirements merely to obtain a pass remains in force. Explicitly Owner-authorized, versioned contract redesign is permitted with truthful risk disclosure, independent review where required, and no retroactive promotion of evidence or acceptance.
- All participating models, including Chat, Dot, sub-agents and independent reviewers, must proactively raise evidence-based material concerns about Owner judgments, strategic proposals, product goals, contracts, architecture, resource allocation and execution choices; do not wait for failed remediation. Offer practical alternatives, tradeoffs and an independent recommendation, clearly distinguish facts from inference, and continue authorized unaffected work. Do not create routine approval or reporting layers. Owner retains final decision authority within applicable safety boundaries; dissent does not itself change authorization or acceptance status.

## Standing core design philosophy (Owner approved 2026-12-16, UTC+08:00)

- Every incoming model or agent must read [DF-PHILOSOPHY-001: high autonomy, high trustworthiness, high completion](./governance/core-design-philosophy.md) alongside the applicable governance rules. Convey the relevant principles and boundaries to delegated contributors without adding routine reporting or approval gates.
- DistillFlow's product design and engineering governance share these principles: release model capabilities through bounded autonomy, establish trust through real evidence and verification, and measure value through actual usable delivery. Models are professional contributors expected to exercise independent judgment and constructive dissent, not merely mechanical executors. This philosophy does not expand authorization, override safety boundaries, change acceptance state, or supersede formal contracts.
