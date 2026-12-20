# Private-root hosted Windows setup: preflight HOLD

Owner authorized one isolated temporary directory trial; fixed commit `2029a38815e24fab67942dfb60f7593e0445e379`, [job 156360372683](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50672761325/job/156360372683). Job failed at Reserve protected source and build roots. Actual markers:
```
DF3_WORKSPACE_EXACT=PASS
DF3_BOOTSTRAP_CLEANUP=PASS
DF3_HOLD_PREFLIGHT
```
Git checkout/driver verification, Python setup, build, installed witness and ordinary-account actions were all skipped. The unchanged default workspace ACL and bootstrap cleanup were directly reported; installed behavior on this branch is unknown. In the isolated bootstrap source, cleanup PASS is assigned only when at least one reserved root was entered in the owned-root list and all listed roots were deleted/read back absent. The error was not logged in a way that identifies the exact reservation/readback/output substep. Do not assert a particular ACL normalization, failed API, or active residue from this result.

The prior installed synthetic primary/current/stale success remains as observed in [the diagnostic run](v3-diagnostic-trial-result-20261221.md); that occurrence's workspace cleanup HOLD is unchanged. No retry, no real model, VS Code discovery, original PC install or formal acceptance. Codex on Owner Windows prepared reviewed source and transported the one approved public Git ref; the failed test itself occurred exclusively on GitHub-hosted Windows.

A higher-signal follow-up, if pursued, isolates only native private directory creation/admission/cleanup in hosted Windows, obtains allowlisted creation error versus structural and semantic ACL reasons, and does not reinstall product or create a test account unless required to prove effective ordinary denial. Preserve restrictive ACE identity/type/access/flags, protected inheritance and actual scope checks; do not replace them with a relaxed SDDL assertion or use Owner machine to reproduce this hosted-only startup condition.
