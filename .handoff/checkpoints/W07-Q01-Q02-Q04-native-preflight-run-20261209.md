# W07 — three original-Windows scoped preflights

Date: 2026-12-09. Each development gate received an independent review without the author conversation. The following one-shot native runs were non-elevated, separate from formal qualification, and not retried.

| Lane | Observed result | What it does not establish |
| --- | --- | --- |
| Q01 | G18 isolated compiled gate exited 71, missing-mask 3, no acquired leases and no dispatch. | The actual installed Broker, real admitted-copy lifetime, authorized send, and matching independent acknowledgment were not exercised. Static review confirmed placement after the actual plan copy and identified a late-authentication cleanup dependency. |
| Q02 | Exact historical project ETL read-only playback exited 0: 13 callbacks, 11 private markers, zero target kernel events, two other. No new session. | No native FileIO event or independent correlation from this run. Historical marker counts must not be promoted to kernel-file evidence. |
| Q04 | The existing native Ed25519 library accepted one RFC 8032 public vector and rejected two fixed changes, exit 0. | No enrolled R3 identity, genuine signed seven-envelope chain, durable authorization, marker, or independent signed readback was exercised. The separate cloud review reran public vectors and rejection cases against the pinned original semantic verifier; operational event kinds cannot substitute for signing roles. |

Frozen reviewed package SHA-256:
- Q01 G18: `f71ae3f7921565d0992d33b6aa5ad49fc6f7e77bc74981d3edeea13045071093`.
- Q02 original record decoder: `b811e75a4524d4ad64fe2428094e181f49c83a13379b2a6995667a9df145cbde`.
- Q04 Windows public KAT: `25c94b41927d1dace8b176658465f12ede698774d2d1550a750fad6e6b6973b2`.
- Q04 cloud read-only R3 bridge: `b9914185d7f449fcc05d407f742d2785e615b45d396e8a7ff56b92c2c2f88127`.

Formal acceptance: **not passed**. No phase transition.
