# W07 Q01 — exact Ollama template offline checkpoint

## Scope and result

The 1,506-byte Qwen3 model-template layer was verified against SHA-256 `2d54db2b9bb29ce7db54fea63a891f5859603813c555b1f88b5e0994652897f9`. The offline probe compiled and used the original Ollama `template.Parse` / `Template.Execute` implementation from revision `e0e730131950d51c7a75b4381237212d9d1652e1`, with Go 1.26.11 and eight effective dependencies checked against the frozen module checksums. The independent reviewer re-ran the hash-pinned binary and guard against the original template, without rebuilding the compiler output.

| Offline check | Result |
| --- | --- |
| Four synthetic fixtures across two processes | Matched byte-for-byte |
| Three basic cases, with unset/false/true think options and no assistant thinking | 185 bytes each; SHA-256 `5a56fc7c94cb6fc27cd28ab8aafc3d0ae7a3a776efd6133dbef33c930df43c6e` |
| History and literal fixture | 276 bytes; SHA-256 `f383c013f73d7c2a7ae811e01424401d906d3512a5a1d0910b55305c405aee4b` |
| One-byte template mutation | Rejected, exit 2, no stdout |
| Offline execution guard | 21 socket and io_uring syscall entrypoints denied; no daemon or inference |

## Outstanding

The result is limited to offline rendering. It does not cover real tool calls, assistant thinking content, actual active service selection, or evaluated token vectors. Exact Ollama source permits either Go or embedded GGUF template selection; the bounded read of the existing expected Windows log found no matching selection record. The read-only environment did not issue `/api/show` because it can mutate server cache/logging or ensure directories. There was no live send, model load, or acceptance. The next offline step binds exact rendered bytes to an explicitly classified reference token-ID sequence; the real candidate's body, selected route, final prompt, and native token-vector evidence still require separate attempt-bound observation.

No template bytes, prompt content, logs, machine paths, or private identifiers are included.
