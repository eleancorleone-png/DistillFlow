# AEM bounded host integration: qualification notes

This increment exercises a fixed local producer and a durable private source for
the existing automatic receipt adapters. It is not a platform extension.

- The fixed producer is only a single harmless built-in task. It must not be
  widened into an arbitrary user-supplied command runner. A live Dot or native
  subagent runtime still needs a supported event bridge with authenticated
  source identity, immutable event ID and complete designated receipt parts.
- The CAR outbox is bound to one server-registered task and exact receipt.
  Local bearer capabilities separate submission, byte read, ACK read and
  ACK write. These capabilities and a local reference to the AEM store do
  not demonstrate cross-service identity, deployment or distinct ownership.
  The existing owner-only CAR pilot remains fixed-synthetic and unchanged.
- One private Library backup/restore probe used exactly three synthetic
  source classes. The backup container was re-materialized unchanged and
  restored in a fresh path under the previously pinned checkpoint. The
  Library action was bounded and invoked by Dot; it was not a deployed
  unattended backup, independent trust root or Windows verification.

Required to label production automatic: for every designated receipt from a
registered task, demonstrate authenticated producer → exact original bytes →
private durable archive → independent readback → recorded acknowledgement,
with no user making a transfer, and recovery scoped to that same event when
the outcome is uncertain. No blanket automatic history access is implied.
The exact text transported by CAR is not proof of the text displayed in a
Chat or of separate historical file bytes.

No W07/CAR acceptance or task closure changed. Public repo archives only
source and sanitized test summaries, not raw receipts, keys or private links.

## Hosted CAR option to verify next

A separate private Sites MCP Worker is a candidate ingress. The supported
MCP gateway supplies a Site-scoped user identity and a D1 binding is a
candidate for the durable outbox. Neither supplies an independent AEM service
identity by itself. Before any live test, verify the exact owner-only audience,
accepted task grant, no additional charges, separate authenticated scoped
consumer and absence of a way around platform approval. Use only a new
synthetic task and keep the old pilot unchanged. No automatic rollout.

The portable private backup envelope binds a separately supplied file SHA-256
and latest AEM snapshot pin. It does not derive freshness from its own body
and it does not upload anything. Do not store private snapshots in GitHub or
pass them to untrusted programs. The underlying SQLite restore validates the
receipt schema, indexes and exact bytes in a fresh directory.

For this local producer, restore the producer journal separately with R1 Store
backup and its independently retained checkpoint; the receipt snapshot covers
the archive DB, not the producer's dispatch/completion/ACK journal. Do not
rerun a task after deleting, replacing, or rolling back the registered root.
The backup envelope uses Base64 for transport, not encryption. The size bound
is 8 MiB for the complete SQLite image including overhead. The external latest
pin, separate producer journal and CAR outbox are not included.

The CAR host adapter checks the actual destination before reading or writing
receipt payloads. The local registration is pinned to both AEM store ID and
canonical path; moving to a new restoration path requires explicit trusted
requalification, not silent destination substitution. This does not protect
against an administrator rolling back the same store/path; keep a latest pin
outside that rollback domain.
