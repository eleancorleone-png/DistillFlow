# CAR joint durable upstream HOLD (offline prototype)

Pinned source: `cc6c5dc174b4c46cb5b789f0d07483c263c48c08`,
`experiments/chatagent-runtime/research/CAR-L2-JOINT-001`. The archived v1 joint
keeps an original ARMED when upstream gates stop recovery. This separate
fixture keeps its exact JSON correlation envelope and frozen recovery R2
dependency; it does not replace, rerun, or claim integration of the original
CSM/A modules.

```sh
sha256sum -c SHA256SUMS
python3 -B hold_bridge.py | cmp results.json -
```

Python 3.11+ with SQLite deserialize, local temporary files only. The initial
effect subprocess exits 77 after its single committed synthetic increment.
Each mismatch writes the typed reason and HOLD_UNKNOWN in the same CAR
authority transaction, then exits 79 before returning any acknowledgment.
Cold workers see the durable HOLD. Bad A binding, bad CSM grants/bindings,
stale grants, read revocation, and wrong envelope cause no destination open
intent and no closure. Corrected current gates may read exactly the original
source once and close only the original attempt; the old HOLD reason is
retained. Execution revocation alone does not revoke separately authorized
readback. Three blocked relaunch probes are counted separately from retries.

The observer uses only the separate CAR state and audit, not the target
database. "No open" derives from the only bounded source-open path's pre-open
intent log and no observed intent; it is not OS instrumentation. A/CSM inputs,
grants, source identity and original receipt are synthetic. This does not
prove real authorization, authenticated cross-surface identity, native
Windows, actual Chat behavior, production effect semantics or formal L2.
No production source, live service, Windows, model/API, paid tool, GitHub
write, phase transition, PRD freeze release or promotion.

