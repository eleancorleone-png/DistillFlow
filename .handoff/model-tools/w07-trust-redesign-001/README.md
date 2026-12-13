# DF6-W07-TRUST-REDESIGN-001 · bounded feasibility

**Decision:** Prefer an external-authority-first hybrid candidate (HTA-lite)
for further evaluation. The present formal path is **BLOCKED_EXTERNAL_TRUST**.
This is not an implementation choice for a service or product release. Keep
the personal profile and W07 acceptance contracts separate.

| Candidate | What it can establish | Why it is not a formal solution by itself |
|---|---|---|
| A. TPM / Secure Boot / VBS first | Non-exportability and evidence about measured components when separately verified | Does not prove ordinary Windows observations or protect the verifier's current reference, recovery policy, or authoritative original |
| B. External log witness / WORM first | Can help show a checkpoint existed or persisted and a log remained consistent | Does not prove the observation, current revocation, exact execution, or role qualification; recovery and account-control paths still matter |
| C. External authority + protected source and custody, optional hardware attestation | Keeps Windows as executor while anchoring rights, raw evidence, latest state and recovery outside common local control | Requires real qualified scopes and actual cross-control evidence; no such qualified route is currently verified |
| D. Same-host separated service identities alone | Useful technical isolation for the personal profile | Existing lab evidence shows common Administrator/SYSTEM access; do not treat this as independent formal custody |

A second PC is neither prescribed by the recovered measurement text nor
sufficient by itself; the expanded formal signing original has not been
verified. The same person may own the Windows workstation and make product
decisions, but cannot be the sole party able to reset or adopt the
authoritative trust state. A distinct administrative/recovery boundary can
supply a responsibility only if its actual controls, continuity, and
eligibility meet the original contract. Do not assume one entity can combine
roles. An external hash service cannot turn an untrusted observation into a
trusted original or prove the latest state. Unavailability stops effects,
not an excuse to re-enroll. Local snapshots of both sides are not an external
pin. The new graph is a documentary control preflight, not an authority.

## Interfaces to preserve and evaluate

- **TrustProvider:** independent genesis and active root/delegation, exact
  scope, authenticated predecessor or authentic absence; separately governed
  succession/recovery; never trust a replacement solely for its name.
- **AuthorityProvider:** bounded, exact attempt/timing/action, distinct issuing
  and consuming roles where required, active revocation and single-use
  ledger. Bind actual admission/use at a protected boundary. A valid remote
  token and a local time-of-check are not proof of an actual Windows effect.
- **ObserverProvider:** actual independent source path, not Candidate
  readback; preserve event, session/generation, admitted object and timing.
  For native Windows effects use held identities and original observations.
- **CustodyProvider:** exact original bytes and independently authenticated
  readback under verified write/admin/restore separation. AEM stores evidence
  and lineage; AEM alone is not a formal custodian or reviewer.
- **FreshnessProvider:** actual current authenticated head retained outside
  all common rollback routes; check availability, continuity and recovery
  governance. An old signed checkpoint is insufficient.
- **VerificationProvider:** exact independent review scope and origin, native
  vs synthetic separation, rule/version mapping; unknown/conflicting terminal
  can only be reconciled using its original attempt, not replayed.

## Operator order

1. Stop additional formal-only local replay of common-control scenarios
   already covered. Preserve existing fail-stop, triage and evidence adapters.
2. In parallel, locate the exact expanded signing original; verify proposed
   external control/recovery scopes via read-only evidence; on connected
   original Windows run only separately bounded non-mutating capability
   inventory. No opening actual measurement or commissioning deployment now.
3. Review the matrix against effective administered, device, backup, restore,
   and joint recovery paths; keep external availability, trust roots and
   observer authenticity distinct. Only then select a provider/approve
   qualification. No provider registration, secret generation, uploads,
   attestation enrollment, policy updates or fees are approved by this packet.

`node test-control-boundary.cjs` checks synthetic documentary control logic.
It does not reproduce vulnerabilities, attest effective access, prove runtime
conditions, authorize a real effect or produce usable signatures.
