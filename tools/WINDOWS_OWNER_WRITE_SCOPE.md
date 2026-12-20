# W09 Windows one-owner direct writer seam (scratch only)

Fixed bases: [8583ad92 local session and guard](https://github.com/eleancorleone-png/DistillFlow/commit/8583ad92a8f42c232fa2cc68706612e209eb3e3d) and [8bfebc66 real Linux ordering protocol](https://github.com/eleancorleone-png/DistillFlow/commit/8bfebc66c584fdbb79f28c5de0a57ea499886cc9). The two fixed source files were compared byte for byte, and this directory uses the unmodified 8583ad92 rule file.

Already separate, actual Windows evidence:
- [50688110468 / 156408793733](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50688110468/job/156408793733) real ordinary VS Code inherited pipe mode readback/restore, existing installed synthetic checks and cleanup, not a direct-write receipt.
- [50688515885 / 156410080216](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50688515885/job/156410080216) real ordinary VS Code raw no-content handshake/empty tools and native EOF with cleanup. No terminal receipt was observed before the test called Stop Server; a native EOF was verified afterward. This is not a claim about the exact physical disconnection instant. No product build, install, project or model read/write in that raw witness.

## What this component adds

A trusted host adapter, running on the exact thread that owns the same inherited NOWAIT input/output pair, supplies three existing rule callbacks (take_current, poll_phase, terminal stop) and a bounded control drain. No stock SDK file writer, alternate pipe, or asynchronous response queue is used by this component. Nothing wires it into the default SDK server: no producer grant or exposure, default empty tools / HOLD.

1. Before it dispatches a private read, the owner calls `permit_read(request_id)`. Only an exact `Control.CLEAR` may proceed. An observed EOF, same-request cancellation, deadline or ambiguous/exhausted drain stops with no new read. Original EditorPort performs actual locked admission; the bounded admitted reader drains under the existing local guard and returns only an opaque generation ticket. The adapter must associate that ticket to the exact request ID itself, never obtain consent or private locator from the editor request.
2. `publish` drains controls again, validates the current ticket via `take_current`, and uses pinned MCP SDK `CallToolResult`, `TextContent` and `JSONRPCResponse`. After encoding, the owner drains and checks READY/deadline **again**, then goes straight to native one-attempt `write_once` without suspension. The host's real input parser must dispatch stdin EOF and exact `notifications/cancelled` on this same owner; a normal unknown/over-budget drain must not return CLEAR. Concurrent unregistered authority transitions are outside that requirement; these checks do not know physical EOF racing before the syscall.
3. Only native WRITTEN **and** exact full byte count is WRITTEN. Zero count, short count (possibly a byte prefix was emitted), error, invalid or unclassified outcome all terminal UNKNOWN once an attempt is made. Never write a suffix, an error frame onto the damaged wire, or an automatic replay; never resurrect an ended writer. Before write, an application-oversize frame (16,384 bytes cap) can be suppressed with no bytes. There is no Windows PIPE_BUF/atomicity claim; kernel acceptance is not evidence the peer parsed it, and bytes accepted cannot be recalled. [Microsoft byte-pipe wait semantics](https://learn.microsoft.com/en-us/windows/win32/ipc/named-pipe-type-read-and-wait-modes).

No native host adapter changes, production package, or new service are included. A credible next test has the existing disposable ordinary host drive the one true counted synthetic response and explicit pre-read/pre-write cancel/Stop plus no-repeat; separately hold a synthetic peer reader to test backpressure and observe exact count or report it unobserved. Natural guard drain vs watchdog/host kill and actual host cancellation delivery are separate evidence. No real model, user picker, account, permission, Trust, or original-PC action.

Portable run:
```sh
PYTHONPATH=../df-w09-editor-install-witness/.sdk-control python -B -m unittest -v test_windows_pipe_writer test_production_read_session
```
The new unit tests use status doubles for native WriteFile, the exact rule component, and real MCP SDK serialization. They do not repeat the prior real Windows raw EOF witness or claim Windows private write proof.

Independent source review accepted this component only. Real adapter must bind pending request ID to the exact ticket and reject any mismatch before taking its payload; that gate belongs before activation, not a claim about this unbound helper. Real Windows same-session counted payload+shutdown is not yet proven. Root independently reran 23/23 portable checks against MCP SDK 1.30.0.
