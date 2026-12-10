# ChatAgent Bridge — Independent experiment / Dot handoff
ID: DF-EXP-CHAT-AGENT-BRIDGE-001
Revision: R0 | Date: 2026-12-11
Status: proposed; implementation and platform qualification not yet performed.

## 1. Objective and boundary
Build a standalone Windows runtime that enables ordinary ChatGPT Chat to participate in agent workflows: planning, tool requests, execution feedback, delegation, independent review, bounded remediation, checkpointing and recovery. Prefer existing ChatGPT subscription entitlements; no runtime dependency on DistillFlow V1, Work, Codex or Dots. Dot may coordinate implementation. This is an isolated research branch, not a change to V1 PRD, acceptance criteria, W07 dependencies or release baseline. No claim of native Chat spawning or unattended Plus access until demonstrated through supported interfaces.

## 2. Architecture
User -> coordinator Chat -> model adapter -> local runtime -> task scheduler / policy gate / tool registry / persistent state -> isolated worker/reviewer sessions and execution tools -> evidence -> coordinator.
The model proposes actions; runtime validates and executes; deterministic state machine owns progress. A task record is not proof of a started model session. Parallel task scheduling is not proof of concurrent model execution.
Adapters:
- Manual bridge: user explicitly copies structured requests/results between ordinary Chat and local runtime; first viable baseline.
- Supported MCP/plugin integration: investigate actual account eligibility, tool availability, supported connectivity and whether result delivery / subsequent turns / new conversation creation are supported. MCP tool access alone does not establish autonomous Chat invocation.
- Optional official API: only on explicit approval of separate billing and limits; never silently substitute for subscription-backed Chat.
- Do not reverse engineer private endpoints, extract cookies/tokens, automate scraping of ChatGPT output, evade rate limits or platform restrictions. Verify current official terms and documentation before selecting any adapter. No assumed access based on plan name.
Official starting references (verify current availability):
- https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt
- https://developers.openai.com/plugins/build/app-quickstart
- https://openai.com/policies/terms-of-use/
- https://openai.github.io/openai-agents-python/

## 3. Proposed stack
Python 3.12, SQLite WAL, Pydantic, asyncio, pytest; FastAPI and official MCP SDK only as needed; optional PySide6 after core qualification. Windows non-admin execution, subprocess/PowerShell and Job Objects for process lifecycle (not a security sandbox by themselves); restricted working directories and appropriate OS isolation. JSONL audit events plus durable database; artifacts identified by SHA-256.
Suggested layout: adapters/{manual_chat,mcp_server,api_adapter}.py; runtime/{scheduler,agent_manager,state_machine,task_queue,recovery}.py; tools/{filesystem,terminal,git,testing}.py; security/{permissions,sandbox,approvals}.py; storage/{database,memory,artifacts}.py; tests/; ui/ (later).
Keep implementation self-contained under experiments/chat-agent-bridge/ on this branch. Do not modify existing DistillFlow components.

## 4. Contracts
Structured request: schema_version, request_id, run_id, task_id, actor_id, action, arguments, expected_state_version, idempotency_key, approval_ref (if required). Runtime derives identity and authorization from trusted session state, not self-asserted model fields.
Structured receipt: request_id, task_id, outcome, execution_status, result/error, evidence_refs, state_version, timestamps, model_backend_requested, model_backend_verified, cost_status. Separate proposed/queued/dispatched/model_started/tool_executed/model_result_received/reviewed/accepted. Unknowns remain unknown.
Tools: task.create/checkpoint/resume; agent.spawn/delegate/status/collect/review; fs.read/write; terminal.run; git.diff; test.run; memory.search; approval.request; report.progress. Start with minimal read/test tools; mutation requires scope-specific policy.
State: proposed -> authorized -> queued -> dispatched -> running -> result_received -> review_pending -> accepted or remediation_pending; blocked/failed/cancelled are explicit. Manual bridge includes awaiting_user_relay. Distinguish runtime execution from actual model invocation. Persist state transitions atomically; after crash reconcile uncertain side effects, never blindly replay. Leases, bounded retries, unique request IDs, stale-state rejection and cancellation. Limit task count, wall-clock, concurrency, resource consumption, remediation rounds, and API budget (default zero).
Agent roles: coordinator, worker, independent reviewer. Reviewer gets frozen candidate and source evidence, not merely worker assertions. Separate context and credentials where applicable; record actual independence evidence. Missing inputs block corresponding claims. Rejected output returns to bounded remediation; stop on repeated nonconvergence.

## 5. Security
Default deny, non-admin, least privilege, path canonicalization / reparse-point checks, command and argument allowlists, timeout/output limits, restricted network and appropriate OS isolation. Do not expose unrestricted shell to untrusted model text. Treat tool/file/web contents as untrusted data and reject embedded instructions attempting to expand authority. Explicit approval for destructive operations, external writes, new network destinations, secrets, cost changes or privilege escalation. Never put credentials in repository/logs/prompts. Emergency stop must cancel dispatch and terminate controlled children. Preserve audit evidence and approval revocation. Use temporary synthetic fixtures initially.

## 6. Implementation gates
G0 — supported entry qualification FIRST: check current official docs and actual account capabilities. Record separate evidence for ordinary Chat tool request, result return, subsequent turn, new worker conversation initiation, automated dispatch, unattended continuation, entitlement/billing and concurrency. Classify each supported / unsupported / unverified. Manual relay allowed as explicitly labeled fallback; do not claim full automation. If no supported unattended interface exists, report blocker; do not attempt circumvention.
G1 — minimal single-agent closed loop: ordinary Chat produces structured request, local runtime validates and executes in test workspace, returns real receipt, model chooses next action based on receipt. Manual relay is acceptable if recorded. Demonstrate success, tool failure, invalid schema, unauthorized command/path, duplicate request, cancellation, process crash and restart without losing task state or duplicating side effects. Prove zero external API calls by configuration and evidence; no fabricated model dispatch.
G2 — coordinator/worker/reviewer: task DAG, independent inputs, dependency gates, parallel queue, bounded review/remediation, explicit awaiting relay where applicable. Test missing evidence, review rejection, stale receipt, concurrency conflicts and recovery. No claimed autonomous ordinary Chat spawning unless G0 proves it.
G3 — security/reliability qualification: revocation, path escape, injection, timeout, process cleanup, state recovery, idempotency and resource limits; independent review. No production privileges.
G4 — optional dashboard and broader tools only after previous gates. UI should expose pending tasks, real dispatch status, blocked reasons, approvals, evidence and emergency stop.
Acceptance at each gate requires reproducible commands, actual outputs, test results, source commit, artifact hashes, limits and residual blockers. Synthetic testing does not prove live platform eligibility.

## 7. Dot execution handoff
Owner request: archive the standalone concept and hand it to Dot for implementation. This document is a proposed design, not evidence of working integration.
Start with G0 and G1; do not spend time on complex UI or multi-agent orchestration before qualifying the input/output loop. Dot should choose appropriate implementation and independent-review agents under actual available permissions and report requested vs verified backend. Use isolated branch/worktree. Existing user subscription is preferred; no extra paid API, no bypass and no secret harvesting. Do not merge to dev-handoff or V1 baseline without owner approval. If actual platform access is missing, deliver tested manual adapter and explicit capability matrix; ask owner only for truly necessary account/action approvals.
Report progress at milestones and blockers. Archive implementation, tests and receipts on this experiment branch. Deliver a machine-readable gate receipt with experiment_id, gate, source_commit, adapter, requested/verified backend, manual_intervention_count, tool_results, tests, evidence_refs, cost_status, verdict, blockers and next_action. Independent reviewer must challenge all claimed capabilities against original evidence. Stop at G1 handoff for review before proceeding to G2; owner may approve further gates.
