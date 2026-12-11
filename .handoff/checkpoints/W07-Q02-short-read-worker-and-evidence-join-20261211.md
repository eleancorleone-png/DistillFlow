# W07 Q02 — short-read worker and evidence join

**New offline source progress; native FileIO remains HOLD.** The previous deny-only candidate is unchanged.

- A separate Win32 source worker, given one already-held trusted read-only file handle, verifies scoped identity and snapshots, asks for exact offset 3072, and performs one synchronous buffered 8192-byte read. It records the actual returned count rather than copying the expected 1024. No path open, file modification, acquisition or ETW start belongs to this worker. Independently reran 11/11 fake ABI cases. Worker SHA-256 `98fcc36c5381db9d2c894290582b6a7210586ada6d7cd379df97846838b231f0`.
- The narrow evidence seam passed two synthetic descriptor cases and 38 fail-closed checks for stale or spliced identities, ambiguous order, incomplete lifetimes or terminals and mismatched actual observations. It never infers the byte count from OpEnd extra information. Source SHA-256 `59f38e5e7d6857f0bd61c0e1f3159364a46dd81e27cb4869b61db92efbba87b1`. Existing decoder compatibility was not tested against an exact pinned artifact; this is a proposed normalized seam, not a deployed decoder adapter.
- Testing reproduced that a pre-call time check alone cannot prevent a late fake effect. Actual native execution requires a trusted at-effect guard, independently held file position and lifecycle/custody, and an eligible original sealed ETL with real same-generation stop/drain and resource limits. No simulated positive substitutes for any of these.

No Windows fixture, socket, capture, or new native acceptance was performed.
