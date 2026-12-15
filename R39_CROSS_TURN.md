# R39: bounded Personal cross-turn context
Use `distillflow.cross_turn.CrossTurn` with the existing R31 FILE installation,
current pinned R32 catalog (`LazyTurnSources`), a private `TurnStore` and an
independent trusted application/operator authority. Do not accept authorizations
from the reuse database, R38 receipts, the model, or the mutable source tree.

- On each turn, acquire a current grant for task/project/recipient/epoch,
  exact catalog and read labels. On dispatch, additionally require a current
  export grant, exact request review hash and explicit public data; transport,
  persistent attempt/UNKNOWN and budget stay on the R34 DeepSeek path.
- Retain stable exact FILE identities across turns. Reopen without eagerly
  retrieving every snapshot body. A miss fetches that entire immutable body,
  verifies its digest, and returns the required range through the adapter.
- The default is full authorized context. Explicit `strategy="selected"`
  uses the existing R35 bounded static dependency selection with full
  fallback. It is not an independent quality/price guarantee. The transport
  is stateless: each turn receives complete selected current semantics.
- A caller may supply an explicitly authorized Windows source root; R38 full
  digest comparisons refuse mismatches at preparation and before dispatch.
  These are point-in-time comparisons, not a lock through remote execution.
  Without this option the workflow is approved immutable retained context
  only, never a statement about a mutable checkout.
- Durable local cache state contains source bytes; store it in a private
  project directory. Scope/epoch changes inhibit subsequent use; they do
  not erase bytes already retained/disclosed. Across restart the operator
  must independently resupply the current grant; cache cannot restore it.
- Scope of savings: distinct current FILE payload bodies and selected
  prompt/request bytes. The integrated R35 graph operates on whole modules;
  a changed file is read whole even when only one line changed. The core
  has same-version byte interval subtraction; across-version interval
  reuse is not inferred. No physical I/O, OS ACL or tamper-proof local
  identity, universal conversation/quality, or settled bill claim.

The two-process real benchmark in `benchmarks/r39_live.py` uses one synthetic
task, five modules, one same-size dependency change. A reads/sends full;
B reuses locally and sends the same full current bytes; C reuses locally and
sends the dependency closure. See the R39 archive for the frozen run.

`PreparedTurn.reconcile_context` 的 `context_evidence_complete` 仅证明历史坐标与请求相合；`complete` 还要求该次回执在本地 campaign 账本中可唯一归属且两次读回一致。否则报告 `HOLD_USAGE_RECONCILIATION`（若已重建坐标）且不显示可用合计。这个只读步骤不承担实时文件验证、预算批准、实际账单或重发授权。
