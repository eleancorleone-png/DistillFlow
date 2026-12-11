# W07 Q01 — offline render to reference-token checkpoint

Result: **PASS_BOUNDED_OFFLINE_COMPOSITION**, independent replay completed. This does not qualify Windows native send or the actual Ollama runner.

The official Go renderer's exact UTF-8 output was piped into a frozen, reference-mode Qwen3 tokenizer harness. The two exact native GGUF tables used during reconstruction are pinned by the earlier evidence. Four frozen synthetic cases were verified; the typed vectors bind the prompt hash plus ordered token IDs, GGUF types, and precise byte spans. The independent reviewer separately decoded each vector and verified complete contiguous byte coverage.

| Synthetic input shape | UTF-8 bytes | Ordered token count | Typed vector SHA-256 |
| --- | ---: | ---: | --- |
| Three basic cases; no assistant thinking | 185 | 39 | `14c7afb00f3517bf59ade87c0ed7e4dc12afe82a54a35fbecdb9e4e9ad27cd47` |
| One history case | 276 | 56 | `89c52c3487b3de6c452df839bea6b55de1994337b42bfc56cdc49ffa118bed65` |

One-byte template changes, fixture-shape swaps, unknown arguments, synthetic user input containing a literal role marker, and same-length prompt edits were rejected. Replacing one ID without changing token count changed the digest. The exact accepted fixture outputs license only the tested role/control and thinking delimiters; this is not a general special-token policy. Reference runs excluded automatic BOS/EOS, truncation, and padding. The typed serializer is not a standalone validator: the guarded tokenizer path checks coverage before serialization, and reuse requires trusted artifact pins.

No live request, daemon start, model evaluation, independent native receive, or runner consumption was observed. No raw prompts, template bytes, local paths or private identifiers are included. Next: use the existing Candidate sender and original receiver hooks to establish same-attempt wire bytes, final prompt, and actual token IDs without transferring any offline pass to native acceptance.
