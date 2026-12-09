# W07 Q03 — RT26 elevated read-only timing

Date: 2026-12-09. Scope: one read-only measurement on the original Windows host in an elevated interactive-identity context; not Q03 runtime qualification.

- All nine recorded phases returned OK. Total: 334.16 ms. The narrow process query, including its helper startup, took 297.50 ms; the sandbox-management inventory query, including its helper startup, took 33.75 ms. All other phases together took about 2.92 ms.
- This current elevated WMI sample is not the previous non-elevated context or the RT24 CIM query. It cannot explain the historical 86 ms shortfall, split query time from helper startup, or measure writes and flushes.
- Engineering follow-up: compare the same query cold versus a prewarmed helper, always issue a fresh query after the measurement origin, and retain the original deadline and identity checks. Do not reuse a pre-origin result.
- No Sandbox guest, ETW session, or release signal; no consume/retry of the guest diagnostic. Formal acceptance remains **not passed**.

Reviewed profiler package SHA-256: `8c6817729a0e9001a40ff63eba8bffbc2fc304e2c2a32cd82ae7abf939c9efd4`.
