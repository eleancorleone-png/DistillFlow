# DF6-W09-INSTALLED-LOCAL-DRAFT-HANDOFF-058

Explicit local retention of one original-only draft capsule, then fresh installed 057 review after original path removal; source integrity checked, history not authenticated, no work state/authority recovery, production, model or formal status.

[Receipt](integration-receipt.json) · [Hosted evidence](test-logs.md) · [Independent review](independent-review.md).

## Self-review

An explicit `task-intent-prepare --file ABS --sha256 HEX --retain-draft` emits one canonical capsule to stdout. If retaining it, capture raw bytes locally and supply its independently calculated digest + revised text and digest to `task-intent-review --draft-capsule ABS --draft-capsule-sha256 HEX --revised-source ABS --revised-source-sha256 HEX`. It includes the complete original in Base64, not encrypted. Keep it out of logs, repositories and other destinations; product does not write it. Only W06-derived local draft structure, not provenance, current state or approval. Old modes stay unchanged. No new authorization or original-PC validation.
