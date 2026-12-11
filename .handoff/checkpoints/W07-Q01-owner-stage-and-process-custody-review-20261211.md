# W07 Q01 — Owner stage and process custody review

**Bounded offline components passed; personal/native launch remains HOLD.** Nothing was installed or launched.

- Owner Stage R2 independently passed 11 checks. It compares exact staged inputs and uses a fixed public reason taxonomy. It rejects untrusted container/key behavior, requires boot enrollment start/end with maximum span 300 seconds, and preserves strict connect/effect cutoffs. Even a fully consistent draft emits HOLD/exit 2. Source SHA-256 `1f3514840221c8054828689898551e864a840b4fbb9db41d448f1c8aad407cc7`.
- Win64 process-custody R2 independently re-ran 12 mock checks. A separate ten-case injection tested two actor opens against five held process/thread/job handle values: borrowed aliases were never queried or closed, earlier legitimate mock tokens were closed exactly once where applicable. Source SHA-256 `5c952c590906f4a0df4859575142d4ed7f35564a95d0d9b93f5edf0286b94b5a`.
- The original Windows executor's own token was checked read-only: Medium integrity; SeIncreaseQuotaPrivilege, SeAssignPrimaryTokenPrivilege and SeDebugPrivilege were absent. This is the current executor, not the Owner's console token or an assessment of every supported launcher. No permissions or other processes/accounts were changed.

The future entry still requires explicitly authorized task-scoped staging, two real restricted roles, verified startup privilege and token rights, creation-retained process/thread/job references, real guard-at-effect and exact raw acknowledgement evidence. Simulated orchestration is undergoing independent review. Tracking these conditions does not weaken formal W07 acceptance.
