# DF-AEM-001 automatic receipt delivery candidate

Goal: for a registered task, after a designated receipt is generated or
delivered, preserve its complete source without requiring the Owner to forward
each receipt. Public GitHub holds only code and sanitized test outcomes.
Unregistered chats and personal activity are out of scope.

## Deployment qualification (not performed by local tests)

1. **Dot / child task:** register the project, task and exact producer stream
   at dispatch. Bind a trusted publisher to the exact supported completion
   callback and receipt attachments; do not derive scope or event identity
   from model text. Test with an actual triggered run, no copy or root
   relay, and immutable delivery ID. Acknowledge the event only after all
   declared parts pass private readback. Incomplete, missing, inaccessible
   or conflicting parts cannot advance the task closure gate.
2. **Ordinary Chat through CAR:** keep the existing synthetic site unchanged.
   A separate private candidate must support a task-bounded submission via a
   supported tool, a durable immutable outbox, a least-privilege delivery
   principal, and an independently checkable AEM acknowledgement. Preserve
   source as Chat only when CAR has trusted evidence of origin. A CAR post
   of reconstructed JSON does not prove the exact displayed Chat response or
   a historical file; use only the exact received text or attachment bytes.
   Confirm again if the platform requires it; do not describe a run with
   recurring user prompts as unattended. Prove submit → outbox → AEM
   readback → acknowledgement on the same registered attempt. Never reuse
   the current fixed synthetic tool as a generic private-data receiver.
3. **Private persistence:** verify process restart, separate restoration
   target, latest checkpoint held outside the rollback domain, and timely
   access revocation. Verify exact bytes independently after restore, not
   only counts or digests in the producer response. No run may publish raw
   payload or sensitive metadata.
4. **Go/no-go:** no automatic task closure, W07/CAR acceptance, broad history
   access, platform workarounds, or extra payment. Automatic capture does
   not alter the user's existing gates. The experimental CAR host contract
   (`CAR-L2-WEB-ADAPTER-CANDIDATE-002/HOST-CONTRACT.json`) explicitly does
   not authorize live launch. A tested transport hook is not a claim that a
   production subscription or independently controlled host exists.

## Fault acceptance

A duplicate never creates a second stored event. A conflicting replay, a
missing part, an expired/revoked grant, ambiguous store commit or incomplete
source observation never emits a new success. Local capture with incomplete
source acknowledgement is retained for reconciliation; look up the same
attempt and verify before any replay of a side effect. Keep separate
observations for delivered, byte-verified, ack persisted and formal proof.

