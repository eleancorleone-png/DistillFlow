# DF6-W07-CLOUD-DUAL-IMPLEMENTATION-001 · integration contract

This is a personal-edition candidate track, **not** original-machine or formal acceptance.
Frozen inputs: W07 public handoff `081b37b0db983b806d2660d10b3c2a75a72716d5`,
development handoff `44d42bdb4715061fc2e6781b1be38fd371aca6a0`.
Do not replace the frozen branches, source files, or previous attempt identities.
Q02, Q03 and MITA are outside this task.

| Property | Q01 | Q04 |
| --- | --- | --- |
| Owner of durable state | commissioned storage endpoint, fixed per host/installation | private authority endpoint, fixed issuer/E/K/W role policy |
| Identity | checked lease, attempt, plan and storage generation; operation signatures from frozen D1 | role-bound authenticated request, fixed scope, token/attempt association; no caller-supplied SID authority |
| Allow effect | no effect if unregistered, stale, revoked, expired, already claimed, or uncertain | exactly scoped consume decision; execution additionally requires the actual native effect-point binding |
| Crash or lost reply | reconcile original attempt read-only; do not create a second enrollment from an unknown one | consumed/unknown remains non-replayable; only separately bound terminal evidence can close |
| Terminal | same-attempt verified observer/held evidence required, finalization cannot manufacture it | receiver reads exact held object with identity, length and digest, under its own authorization |
| Durable object replay | authoritative current-state proof must not be reconstructed from the same restored storage | neither a second local file nor a different local account proves independent disaster recovery |
| Source privacy | private original source ZIPs stay in private AEM/Library; never copy into public repo or workflow | public files contain implementation and safe results only; no role credentials or private evidence |

Use separate data stores, process authority and trust registration for the two lanes. A backend
implementation may share an engineering pattern; no common mutable state or relabeled fixtures may
supply independent evidence. Use explicit `HOLD` whenever original contracts, bindings or state
continuity are missing. Neither native compilation nor a hosted run supplies an original PC receipt.

See each lane's README and generated results for exact tests and not-run entries. Unknown operations
are never automatically replayed. An on-host operation needs a new valid authority scope later.
