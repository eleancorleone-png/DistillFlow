# AEM unattended archive scope and acceptance (R4)

Separate the **source action** from **archive and readback**. A permission card
at the source means that particular run is not unattended from start, even
when archival happens programmatically without anyone forwarding a result.
Never label a state-changing MCP tool read-only or change its annotations to
avoid platform controls. An approval option or prior approval for a different
app does not prove this app's operation can run unattended.

- A registered Dot-owned producer can publish to a narrowly scoped local
  inbox, after which a deterministic worker handles private capture and
  readback; a platform-wide Dot/subagent completion subscriber is not
  exposed by the interfaces checked. Local worker evidence does not prove
  automatic receipt from arbitrary Chat sessions or attachments.
- A new synthetic CAR action can atomically write an outbox record and a
  same-host copy of its exact bytes/index as part of the same approved
  operation. Separate readback verifies the sealed copy. This needs no
  second write action for archival, but may still require source approval.
  A same-host copy is not independent AEM custody. The authenticated
  Chat-to-separate-private-AEM path and actual actor proof must be observed
  before claiming a production route.
- Runtime observation for the exact private test app: its per-app setting
  inherited the global default, which allows reads but asks before writes.
  The platform exposes a per-app option to automatically approve low-risk
  operations, but no approval setting was changed. An owner-authorized,
  bounded synthetic trial must observe whether the action itself is allowed.
  Do not use global permission changes, classify real evidence as synthetic,
  retry uncertain writes, or repurpose the R3 already-consumed slot.
- Go/no-go for unattended qualification: exact same event/bytes, private
  durable target with actual readback, a real source identity, recovery that
  never creates a second effect, and no user action/approval from trigger to
  result. Track interactive launch separately. None releases W07/CAR gates.
