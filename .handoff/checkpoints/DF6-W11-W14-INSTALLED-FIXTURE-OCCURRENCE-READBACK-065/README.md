# 065 · Offline readback of one fixed synthetic occurrence

After the bounded producer for the fixed public W05 Echo fixture has exited, use the installed command:

`fixture-occurrence-review --bundle-dir ABS --pins ABS`

Select the local evidence bundle and a separate pins file. The bundle has exactly four recognized evidence leaves for this operation: candidate event, sealed directory, observer receipt, and captured body. The reader verifies their exact bytes against the pinned digests, checks the expected fixture label across the records and rejects mixed occurrences even when the captured text is the same. It neither relaunches the producer nor opens project state. Unknown and inconsistent evidence yields HOLD; no files are modified.

This is scoped to fixed synthetic fixture content. A matching result does not authenticate the issuer, prove independent observation or custody, count real tokens, or grant permission. The reader does not use a model, provide release or retry authority, or transmit the files. Existing R40 behavior plus 035/064 readers remain unchanged. The 041 and 053 local HOLDs and formal acceptance status remain unchanged.
