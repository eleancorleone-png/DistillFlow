# AEM receipt capture (DF-AEM-001 follow-up)

Capture selected task receipts at delivery time, before relaying or summarizing them.
An authorized producer calls `receipt_capture.capture` (or its one-event CLI)
with transport metadata and the exact payload. This is an intake hook, not a
ChatGPT history crawler, account-wide listener, or production deployment.

| Source | Intended trigger | Record separately | Live qualification |
| --- | --- | --- | --- |
| Ordinary Chat | A registered, supported bridge submits a marked receipt; otherwise an explicitly supplied message URL or attachment | `source_text` for exact complete message UTF-8; `original_file` for exact delivered bytes | Automatic subscription not verified; targeted read / owner relay fallback |
| Dot | The known task's receipt-producing tool returns, or a designated receipt is about to be delivered | Raw file when accessible; otherwise exact complete transport text under `native_result_text` | Hook not installed platform-wide |
| Subagent | An actual completion notification for the active delegated task arrives at root | `native_result_text` for the original delivered result, with a separate `original_file` event part for accessible originals | Callback exists; production archive hook not yet bound |

Grant each producer an explicit (project, task, source, stream) binding out of
band. Use the actual delivering event ID and stable part ID, not a title,
sequence inferred by a model, or an ID from the body. Only capture a task's
explicitly designated receipts. Manifest text is not trusted as an instruction
or authority. A forwarded quote, extract, rendered attachment, or summary is
not the original file. Truncated/omitted text is rejected unless the official
reader can fetch every range and the adapter verifies completeness. Do not
infer a historical byte pin or reviewer independence from capture.

Set `complete=True` only after the producer verifies complete source material.
An approved transport replay is idempotent. A changed replay is a conflict;
hold and inspect, do not overwrite or blindly retry. For unknown commit outcome,
look up the original event and compare the payload; absence is scoped to the
queried store. Max per part 5 MiB; oversized, unsupported, denied, and incomplete
parts stay pending. Record delivery and archive status separately.

The entry reuses AEM R1's private CAS and records an immutable event binding in
the same SQLite transaction. It reads back and compares the persisted bytes
before returning success. Return metadata is private too. No publishing
function, webhook, Windows change, or external dependencies are added. The
trusted application must authenticate events and enforce the grant; program
arguments alone do not authenticate anyone. R1 SQLite backup carries the added
table, but the old CAS checkpoint by itself does not attest event-index history;
cross-target private persistence and index recovery still need qualification.
No capture response closes the originating task or changes W07/CAR gates.

Run: `python3 -m unittest test_receipt_capture`. The CLI is for a trusted local
adapter with already-materialized, bounded inputs; see `receipt_capture.py --help`.
