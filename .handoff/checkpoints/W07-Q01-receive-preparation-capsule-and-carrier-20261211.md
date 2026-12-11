# W07 Q01 — receive-only review capsule and carrier

**Preparation improved; the original-host test remains HOLD.**

- A private, reproducible 16-member source-review archive was built and read back byte-for-byte. Size 68,380 bytes; SHA-256 `1f6b08fe8948a1f7232b1454336038b3c7bee41968f88a147586f8ae7af3424a`. It contains source and review records only, no deployable entry or executable. This is the earlier immutable capsule; the carrier delta below is a separate frozen result, not described as bundled into that archive.
- The collect-only creation source now has an exact independent 9-case mock replay. That supersedes the earlier independent offline rerun gap, not the unverified native ABI or authority boundary.
- A targeted State R2 carrier join requires independently supplied send, ordered EOF, completion and seal times and strict same-connection binding. No boolean or convenience timestamp can stand in for ordered EOF. Independent offline replay 11/11, including unchanged State R2 in memory and a shared-reader race. Source SHA-256 `5979288f44bcab04897196aef1b40bf9541949644c0e605603913e496b0981fe`.
- Normalized carrier consistency cannot authenticate the immutable original view, event origin, actual Owner clock or ack. Actual independently protected source/role mapping, callable scoped native launcher, job and connection custody, cleanup, and authenticated at-effect approval remain unverified. The public checkpoint contains no raw prompts, owner paths, credentials or private source artifacts.

No Windows program, socket, model, ETW or installation was run.
