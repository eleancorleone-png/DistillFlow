# W07 Q04 — first-fault cold fork R2

Date: 2026-12-09. Independently reviewed offline source and synthetic evidence only.

- Preserve the native result at the call boundary, before release or cleanup can overwrite its error status. Keep the primary operation fault distinct from later cleanup faults. The historical failure's exact API remains unknown.
- A separate name keeps the recorder distinct from custody inventory. Register cleanup ownership before acquiring or transferring each handle, then release held resources once in reverse order on early failure. An uncertain close is not retried.
- The author passed 17 regression tests and three full-function-entry synthetic failure tests. Independent review verified the archive, six member pins and exact source diff, and inspected test coverage without rerunning the suite.
- The native entry remains fail-closed (`NOT_READY`, exit 78). An independently provisioned durable receipt endpoint, authenticated original readback, one-use issuance/replay protection and reviewed native integration remain required. No service was registered or started, and no historical residue was changed by this patch.

Reviewed archive SHA-256: `d7f7a61298878cbe563b82c9d7b0e40247540d1e054d12749beee5101d0fb7b2`.

Formal acceptance: **not passed**. No phase transition.
