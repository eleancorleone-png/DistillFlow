# Q04 Personal terminal receipt review (R53)
 
The read-only product entry is `distillflow.verify`. It contains no sender,
signer, enrollment, role configuration, or authority issuer.

- `review_retained_q04_terminal` is an SDK adapter for the existing R1 archived terminal
  receipt format. It invokes the archived `join_retained` implementation byte-for-byte
  and adds explicit non-authorization flags. The original archive is unchanged.
  Supply its existing scope, independently retained launcher and observer digest pins,
  and held raw originals. Its bounded matching status is not a current grant or
  verdict on any unresolved history.
- `reconcile_q04(expected=..., originals=..., cutoff=...)` is a **distinct, unadopted**
  prospective review profile, `DF.W07.Q04.PERSONAL.REVIEW/0.1`, not a replacement for
  NC05, R4b, protected native interfaces, or the expanded signing original. It can
  report precisely which roles' records match the nominated cut, plus a given terminal
  outcome and its digest. A matching recorded failure is not promoted into success.

For the prospective profile, the authorized independent host retains the project,
task, attempt, effect-scope label, epoch, release and manifest digests, grant ID,
authority and revocation head digests, the review cutoff (UTC seconds), and six
trusted AEM R1-shaped original bindings, in order: registrar.enroll, I.grant,
E.terminal, K.seal, W.observe, authority.tip. It separately supplies the observed
binding and exact canonical raw JSON for each. Each record binds the same scope and
its role, source and time; the grant has an exclusive expiry, the terminal has a
reported outcome/result digest, and both custodian and observer bind the terminal
raw digest. The current authority tip must align with the independently retained
cut and be active. Missing, mismatched, stale-at-cut or denied inputs remain HOLD.

The SDK **does not obtain or authenticate the trust roots, effective Windows
permissions, protected object control, trusted clock or head freshness**. Source IDs,
hashes, a coherent packet, and an equal effect-scope label do not establish role
independence, freshness, non-rollback, or isolation from old effects. Never source
both the pins and the observed originals from an untrusted candidate.
Do not export raw originals or production pins through public archives. Do not
create a replacement enrollment, retry UNKNOWN, or use a new name to discard old
history. Historical UNKNOWN/HOLD, #17 and 013-P1 independent physical evidence
remain unchanged. No approval request to alter these gates is bundled with this change.

## R54 future authority source (isolated, no effects)

The upstream `distillflow.q04_future_authority` module is for a fresh, no-effect
laboratory scope. Its trusted controller owns the new single-attempt state and
clock. It supplies the existing R53 interface with the registrar, issuer and
current-authority records; it does not capture or create executor, custodian or
observer originals. The independent review host still supplies those originals
and their pins. Public integration fixtures label those three terminal-side
records as synthetic. A match is still for review only, not an execution grant.

Operating prerequisites are not created by the module: a trusted owner must
provision a fresh no-effect domain, protect the authority state and its ancestors
from the candidate (including replacement, ownership and ACL changes), bind the
controller to a separate identity, and connect actual independently controlled
sources. No dispatch, model call, identity installation, ACL mutation, retry,
or historical registration uses this path. Do not export the controller's store
or expose its mutating calls to the candidate.

Revocation and expiry block fresh review. A cut is only a snapshot; a previously
exported packet is not a current authority source. An admitted reviewer must
obtain the current state and clock through the controlled path. Deployment
and independent qualification are not demonstrated by isolated tests. Restoring
an earlier copy of the *same registered store* can be undetectable even when
the registration pin survives. A separately retained current-state checkpoint
or a mandatory HOLD on unknown recovery is still required for that threat. This does not
adopt /0.1, alter R1, clear historical UNKNOWN/HOLD or satisfy the 013-P1 physical
ledger and paired registration.

The protected lab operator explicitly calls
`FutureAuthority.create(path, release_sha256=..., manifest_sha256=...,
ttl_seconds=...)` only for a fresh scope and retains the returned
`registration_sha256` outside the store. On restart the operator uses
`FutureAuthority.open(path, registration_sha256=...)`, never `create` to
recover a missing or uncertain scope. Supply an independently controlled UTC
clock. `snapshot()` is for the protected capture flow; it must not be reused
as proof of current authorization. The protected reviewer calls
`review(pins=..., originals=...)` with independently retained E/K/W precisely
bound to this cut. A call with no originals holds. `revoke()` belongs only to
the trusted controller and cannot be undone within the intact pinned store.

The controller serializes grants, revocation and review-state reads in its local
state store. It may update a clock watermark there; this is not a product
execution. A current match describes one observed cut, never a reusable permit.
Only the separately qualified operator can attest the clock, the authoritative
file and the effective rights on it. If the file, pin or time is uncertain, the
operational disposition is HOLD, not a new registration. A deliberate revoke
can record a permanent denial without obtaining a new valid clock value,
provided the pinned store is intact. A retained watermark is bookkeeping, not
a timestamp attesting when the revocation occurred.
