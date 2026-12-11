# CAR chat naming and index — additive implementation backlog

Status: requested by Owner, queued, not implemented. This is a separate backlog addition; do not edit or refreeze the original PRD and do not bypass the live adapter gate. First implement local naming/registry; platform title sync is optional and capability-gated.

## Name and binding

Generate a short display name, e.g. `CAR｜队列核心｜独立复审｜R2`. Keep the CAR chat ID and verified platform conversation ID/locator as separate fields. Neither display name, task ID nor a chat link alone proves who operated a client, a new context, or formal review independence. User title changes and duplicate titles do not change identity. Automatic native rename only on an explicitly supported, authorized path; otherwise keep the CAR alias without modifying ChatGPT.

## Index and lookup

One record per registered conversation. Store project, task/revision, role (implementation/review/handoff), status and last verified update, predecessor/successor, private platform conversation reference with source/verification state, and links/digests for artifacts and last handoff. Task/conversation linkage must support a chat completing several steps and distinct fresh chats doing work and review. Do not store full transcripts or secrets by default. Private conversation IDs, links and user information must not enter the public GitHub archive.

Lookup by project, task/revision, role, status or alias. Show current and historical entries separately; return multiple candidates on ambiguity rather than guessing. Keep unverified references out of automatic routing. Opening a reference is separate from sending, renaming, or creating a conversation.

## Acceptance (not run)

1. Rename and restart: same registered identity and previous artifacts remain findable.
2. Two identical titles resolve to distinct conversations; ambiguous lookup does not route.
3. Implementation, review and handoff return their own task revision, role and original references; a stale successor cannot silently replace the current one.
4. After a checkpoint, a human-started new chat can link to the prior attempt without duplicating the tool effect, exposing secrets, or forcing transcript copying.
5. Missing, inaccessible or unverified platform references never become actionable; cross-project and public export checks reject private locators.
