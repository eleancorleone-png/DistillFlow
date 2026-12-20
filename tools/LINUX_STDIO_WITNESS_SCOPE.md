# W09 direct Linux stdio writer seam

Base: `tools/production_read_session.py` at `8583ad92a8f42c232fa2cc68706612e209eb3e3d`. The scratch copy matches that source byte for byte. Nothing wires this into `sdk_server()`: the default SDK scaffold remains empty/HOLD.

- The local trusted transport owner must serialize its observed stdin EOF, same-request MCP cancel and time expiry with reads and sends. The reader runs in a separate worker and returns its opaque generation-scoped ticket; the owner never queues or yields after taking the authorized payload. The owner checks controls both before taking the ticket and after encoding it.
- The writer uses the installed/pinned MCP SDK's JSONRPCResponse, CallToolResult and TextContent types. It accepts an exclusively owned Linux subprocess stdout pipe, guards the actual pipe's `PIPE_BUF` (4096 here), and does one nonblocking atomic write attempt. Unsupported fd/platform, oversize or backpressure never trigger stock SDK fallback, splitting or replay. Unexpected partial success or unclassified write error is terminal UNKNOWN; no resend. A successful syscall is transport acceptance, not peer receipt, and recovery cannot retract it. There is no claim about a physical EOF not yet observed by the owner.
- This is not a daemon, parser/server replacement, product admission path, VS Code proof, native picker, real user consent, nor Windows adaptation. Windows anonymous pipes and a stock SDK callback/writer queue have not been shown to supply an equivalent fence; status HOLD. Integrate only after a Windows writer is separately verified together with host lifecycle. No settings or trust modifications.

## Local witness

In the scratch folder with the reviewed base and pinned MCP SDK 1.30.0 available:
```sh
PYTHONPATH=../df-w09-editor-install-witness/.sdk-control python -B -m unittest -v test_linux_stdio_witness test_production_read_session
```

The parent and child use actual OS subprocess stdin/stdout pipes. The fixture uses synthetic intent and a bounded reader under the base guard; private gates and stderr markers are testing instrumentation, never a grant source. Wire races use actual stdin closure, MCP cancellation and wall-clock monotonic deadline. The post-`take` test pauses only real SDK JSON serialization for ordering; the write is still the real syscall. Test stdout is parsed with the SDK; a single matching response is checked after successful acceptance. Original Windows `open-v1`, editor launch, host trust, human consent and physical EOF semantics are not part of this Linux witness.

Exact final local witness on Linux Python 3.12.16 / MCP SDK 1.30.0: 24 passed, including 9 new groups using 19 subprocess peers. Independent static review confirmed no unauthorized read/response and the Linux runtime atomic bound. Ordering starts only when EOF or a **complete valid control frame** is observed; an incomplete cancel prefix is not a cancellation event. Successful kernel acceptance is not peer receipt or retraction. Windows/real editor/product startup remain HOLD.
