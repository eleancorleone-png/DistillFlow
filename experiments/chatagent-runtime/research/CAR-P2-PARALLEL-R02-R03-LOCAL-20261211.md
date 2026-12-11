# CAR P2 — parallel official interfaces and local fault baseline

Scope: read-only. Independent A, B and local foundation reviewers worked in separate no-parent-history native tasks. No user or runtime capability was tested, no execution or spend authorized.

## A: official route versus end-to-end automation

| Surface | Documented or bounded | CAR disposition |
| --- | --- | --- |
| Ordinary Chat web | Normal manual UI; prior pinned Bridge records only manually relayed failure then stop | A-manual positive **not run**; do not infer a plugin automatic path from Work web |
| Desktop Chat | [Pinned host spec](https://github.com/openai/mcp-extensions/blob/37f3e8b599ace3bca6bfcf6f7ee3d0df4154e794/docs/spec.md#platform-support) documents messaging options for a compatible Desktop host; exact Chat mode/account not tested | candidate only; A-auto HOLD |
| iOS and Android Chat | Platform spec labels current support conditional; new-thread and full loop not evidenced on either intended ordinary Chat surface | A-auto HOLD |
| Work web / eligible Work desktop / dots | [MCP Events](https://developers.openai.com/plugins/build/mcp-events) describes a separate surface, not a terminal event service for personal ordinary Chat | not Track A |

Versioned [MCP Apps message example](https://github.com/modelcontextprotocol/ext-apps/blob/main/specification/2026-01-26/apps.mdx#ui-message) responds with an empty success object. It is not a destination/message/run/terminal receipt. The extended request exposes active/new and send/draft, not an arbitrary existing destination identity plus independent readback. A [scheduled task](https://help.openai.com/en/articles/10291617-scheduled-tasks-in-chatgpt) is not an exact terminal-to-next-turn callback. Later if separately authorized, prefer one ordinary-browser **manual positive** with a fixed synthetic fixture, bounded turns, independent observation of matching input and actual result in the intended conversations, one manually relayed receipt and a verified terminal next turn. Stop on unknown delivery, no resend. This would never qualify A-auto, raw platform bits or measured cost by itself.

## B: pre-dispatch gate, not proven

| Candidate signal | Proof boundary |
| --- | --- |
| Exact app OAuth/client/account/workspace with fresh scopes | Permission input, not current model entitlement, quota or proof against credit use. [Official recovery](https://developers.openai.com/siwc/token-sharing-open-source/errors-and-recovery) says disconnect is not pushed to the app. |
| Supported models listing | Capability signal, not remaining included allowance, reservation, opt-in or charge control. |
| Authenticated exact-app/account current settings | Documented personal credit-use OFF is distinct from auto-purchase OFF. An exact app limit below 100% is another documented credit condition; neither a historical screenshot nor 100% proves current no-credit conditions. [Official plan controls](https://help.openai.com/en/articles/20001542-using-your-chatgpt-plan-in-other-apps-and-sites) |
| Supported execution jurisdiction | Verify actual execution location and applicable product policy first; don't infer from profile labels. No unsupported-region workaround. [Official support list](https://help.openai.com/en/articles/7947663-chatgpt-and-openai-api-supported-countries-and-territories) |
| Hard output cap | [SIWC preview restrictions](https://developers.openai.com/siwc/token-sharing-open-source/preview-limitations) list `max_output_tokens` as unsupported. If a qualification requires that exact enforceable server cap, stop unless a supported equivalent is actually evidenced. Prompt wording/client disconnect is not proof. |
| Final response, zero changed UI number or later charge report | Post-effect observation only, not pre-dispatch assurance. Preserve separate allowance, existing credits, newly purchased credits and standard API charges; unknown is not zero. |

No documented machine evidence was identified that proves the entire selected app/account/host/request pre-dispatch conjunction. **B remains HOLD / no inference**, not universal unsupported. Do not send a request just to make empty usage settings populate. The privacy, authorization, expiration/revocation, usage and budget controls remain external conditions. The [December usage migration](https://help.openai.com/en/articles/20001625-understanding-chatgpt-and-codex-usage-limits) is stated platform rollout, not measured account attribution.

## Local foundation: recommendation, not an ADR freeze

One controller, single connection and real local storage. Candidate startup profile `DELETE + synchronous=EXTRA`, with actual readback; no silent conversion of a wrong database. WAL only after a measurable need, exact fixed build or documented backport, and actual local WAL/durability/restore checks. [SQLite synchronous](https://sqlite.org/pragma.html#pragma_synchronous) · [WAL fix](https://sqlite.org/wal.html#the_wal_reset_bug) · [backup snapshots](https://sqlite.org/backup.html). Reserve immutable stable effect identity, request digest, approval version/clock, target and one attempted fence as a durable transaction. Restore does not revive old dispatch authority. Windows AppContainer/DACL constraints and Job lifetime/resource constraints are separate proofs. Keep the controlled worker unable to use secrets/ledger; prove actual object and scope, network/child denial, and terminal cleanup late.

For a future fixed synthetic experiment only: `CAR-P2-LOCAL-FAULT-ORACLE-001`, model target receives once, receipt lost, simulator restarts, independent exact readback unavailable. Expected `effect_count=1`, `retry_count=0`, `HOLD_UNKNOWN`, `promotion=false`. Do not count a no-retry mock as tested native delivery, security or A/B eligibility. Readback with exact scope may only close the original attempt. Baseline counts all attempts and failures/unknown, separated timing/roles/evidence, and charges; no performance thresholds fixed.

Microsoft Agent Framework at `1807b4f` was checked from exact [MIT license](https://github.com/microsoft/agent-framework/blob/1807b4fd83fb0c412273337909a2e38368bb1984/LICENSE), [checkpoint implementation](https://github.com/microsoft/agent-framework/blob/1807b4fd83fb0c412273337909a2e38368bb1984/python/packages/core/agent_framework/_workflows/_checkpoint.py), and [data-trust boundaries](https://github.com/microsoft/agent-framework/blob/1807b4fd83fb0c412273337909a2e38368bb1984/python/packages/core/agent_framework/_workflows/_checkpoint_encoding.py). Candidate comparison only, no dependency: do not deserialize external model/evidence artifacts as framework checkpoints. Keep CAR's current authoritative provenance separate.

No changes to R2, P1 conclusions, DistillFlow V1, or frozen historical experiments; P2 remains read-only; no P3.
