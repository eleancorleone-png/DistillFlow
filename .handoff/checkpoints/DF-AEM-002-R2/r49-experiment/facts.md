# DF-AEM-002 · 工程事实包

- 固定事实截面：[a561c4428717de3fbe0cfcd6a2f14b1c3d524f82](https://github.com/eleancorleone-png/DistillFlow/commit/a561c4428717de3fbe0cfcd6a2f14b1c3d524f82)
- 新鲜度：fixed_historical_or_explicit；增量：compared；阶段：independent_first
- 这是证据，不是建议或运行授权。用作当前材料前核对 dev-handoff 的 STATE/NEXT_TASK。

## 当前状态与相关回执

```json
{
  "task_id": "DF6-W07-Q03-RT-PERSONAL-ADMISSION-AND-TRIAL-049",
  "status": "Q03_RT_ADMISSION_HOLD_NO_QUALIFIED_ENTRYPOINT_VERIFIED",
  "formal_W07_acceptance_delta": 0,
  "scope": "Reviewed prompt archived and bounded admission work executed. OD02 is authorized and unused; prospective candidate-external capture and custody not established. /1.1 formal HOLD.",
  "execution_prompt": {
    "path": "checkpoints/DF6-W07-Q03-RT-PERSONAL-ADMISSION-AND-TRIAL-049/execution-prompt.md"
  },
  "owner_trial_authorization": {
    "id": "DF6-W07-R48-OD02",
    "owner_trial_authorized": true,
    "technical_admission_satisfied": false,
    "run_dispatched": false,
    "state": "HOLD_PENDING_QUALIFIED_CAPTURE_CUSTODY"
  }
}
```

### 当前工程回执（归档自述）


```json
{
  "task": "DF6-W07-Q03-RT-PERSONAL-ADMISSION-AND-TRIAL-049",
  "status": "Q03_RT_ADMISSION_HOLD_NO_QUALIFIED_ENTRYPOINT_VERIFIED",
  "authorization": {
    "scope_adopted": true,
    "owner_decision": "DF6-W07-R48-OD02",
    "owner_trial_authorized": true,
    "verified_unused_in_checked_records": true,
    "technical_admission_satisfied": false,
    "dispatch_count": 0,
    "trial_scope": "one fresh public nonstreaming local SDK positive after verified independent capture and custody, isolated deletion/mismatch negative with no additional send",
    "run_authorization_consumed": false
  },
  "work": {
    "started": "Targeted read-only admission verification after prompt archive readback.",
    "checked_catalog": [
      {
        "tool": "github-evidence",
        "capabilities": [
          "artifact",
          "github",
          "fallback"
        ],
        "usage": "local_helper"
      },
      {
        "tool": "local-evidence",
        "capabilities": [
          "artifact",
          "hash"
        ],
        "usage": "local_helper"
      },
      {
        "tool": "packet-preflight",
        "capabilities": [
          "artifact",
          "review",
          "hash"
        ],
        "usage": "integration_candidate"
      },
      {
        "tool": "receipt-check",
        "capabilities": [
          "progress",
          "retry",
          "receipt"
        ],
        "usage": "integration_candidate"
      },
      {
        "tool": "task-queue",
        "capabilities": [
          "progress",
          "queue",
          "resources"
        ],
        "usage": "integration_candidate"
      }
    ],
    "checked_context": [
      "AEM public navigation and live STATE/NEXT_TASK",
      "OD01 signed scope decision record and OD02 operative authorization record",
      "R48 offline CLI fixed baseline and R43/R44 historical control/custody evidence as limits, not evidence of a new observer",
      "No newer concrete entrypoint supplied in originating conversation"
    ],
    "determination": "No proof of an actual authorized candidate-external capture/custody entrypoint in the checked scope. Not a claim of global absence. Registry entries attest only tool descriptions, not deployment or qualification.",
    "no_retest_no_replay": true,
    "no_broad_local_probe": true,
    "model_etw_stop_calls": 0,
    "new_code": false,
    "new_tests": 0,
    "important_caveat": "Public read-only archive work and one bounded issue check were completed; no runtime occurred. Historical source and test references are inherited, not re-executed."
  },
  "acceptance": {
    "added": 0,
    "Q03_RT_Personal": "HOLD",
    "native_RT_L01_L04": "UNCHANGED_HOLD",
    "plan_013_P1_ledger": "PRESERVED",
    "W07": "OPEN",
    "Q01": "FROZEN",
    "Q02_FILE": "UNCHANGED",
    "Q04": "UNCHANGED",
    "W08": false,
    "E03": false,
    "L2": false
  },
  "resources": {
    "native_agents": 3,
    "paid_calls": 0,
    "codex_calls": 0,
    "work_calls": 0,
    "webhook_calls": 0,
    "model_actual_effort_quota": "UNVERIFIED",
    "request": "new prompt reviewer and new work cold reviewer GPT-6.3 Astra High; original R48 evaluator resumed its existing role for a single draft",
    "AEM": "Used existing public index as navigation; precise archive via authorized GitHub path."
  }
}
```
- [DF6-W07-PERSONAL-ACCEPTANCE-CONVERGENCE-048](https://github.com/eleancorleone-png/DistillFlow/blob/a561c4428717de3fbe0cfcd6a2f14b1c3d524f82/.handoff/checkpoints/DF6-W07-PERSONAL-ACCEPTANCE-CONVERGENCE-048/offline-review-integration.json) · Q03_RT_SCOPE_ADOPTED_OFFLINE_CANDIDATE_VERIFIED_RUNTIME_HOLD (candidate_receipt)
- [DF6-W07-Q01-PERSONAL-CLOSURE-043](https://github.com/eleancorleone-png/DistillFlow/blob/a561c4428717de3fbe0cfcd6a2f14b1c3d524f82/.handoff/checkpoints/DF6-W07-Q01-PERSONAL-CLOSURE-043/integration-receipt.json) · Q01_EXTERNAL_GATE_INTEGRATED_QUALIFICATION_HOLD (named_historical_receipt)
- [DF6-W07-Q01-PERSONAL-CLOSURE-044](https://github.com/eleancorleone-png/DistillFlow/blob/a561c4428717de3fbe0cfcd6a2f14b1c3d524f82/.handoff/checkpoints/DF6-W07-Q01-PERSONAL-CLOSURE-044/integration-receipt.json) · Q01_DEPLOYMENT_HOLD_Q02_SCOPED_COLD_READS_ADVANCED (named_historical_receipt)
- [DF6-W07-PERSONAL-ACCEPTANCE-CONVERGENCE-048](https://github.com/eleancorleone-png/DistillFlow/blob/a561c4428717de3fbe0cfcd6a2f14b1c3d524f82/.handoff/checkpoints/DF6-W07-PERSONAL-ACCEPTANCE-CONVERGENCE-048/integration-receipt.json) · Q03_RT_EXTERNAL_EVIDENCE_HOLD_ATTACK_STOPPED (named_historical_receipt)
- [DF6-W07-PERSONAL-ACCEPTANCE-CONVERGENCE-047](https://github.com/eleancorleone-png/DistillFlow/blob/a561c4428717de3fbe0cfcd6a2f14b1c3d524f82/.handoff/checkpoints/DF6-W07-PERSONAL-ACCEPTANCE-CONVERGENCE-047/integration-receipt.json) · Q03_RT_SCOPE_DECISION_READY_RUNTIME_QUALIFICATION_HOLD (same_lane_registry_receipt)
- [DF6-W07-PERSONAL-ACCEPTANCE-CONVERGENCE-046](https://github.com/eleancorleone-png/DistillFlow/blob/a561c4428717de3fbe0cfcd6a2f14b1c3d524f82/.handoff/checkpoints/DF6-W07-PERSONAL-ACCEPTANCE-CONVERGENCE-046/integration-receipt.json) · Q03_RT_PERSONAL_DRAFT_EVIDENCE_VALIDATED_NATIVE_HOLD (same_lane_registry_receipt)

## 工程评价依据（回执摘录）

以下为固定截面内的归档自述，非本次独立复验或授权。缺项未核实，不按零推算。历史回执按当时范围解读，不覆盖后续合法决议；同轮不同回执分列。
- current · a561c4428717de3fbe0cfcd6a2f14b1c3d524f82:.handoff/checkpoints/DF6-W07-Q03-RT-PERSONAL-ADMISSION-AND-TRIAL-049/integration-receipt.json · SHA-256 fd3d5d27ba2a82b6770e29bd1e1e21eb7e8988c968c4cfa8c39f953a3b7ff148 · archive_report_not_independent_verification
- R48 · a561c4428717de3fbe0cfcd6a2f14b1c3d524f82:.handoff/checkpoints/DF6-W07-PERSONAL-ACCEPTANCE-CONVERGENCE-048/integration-receipt.json · SHA-256 9defabe9ac2af096ddf26205b2485aa48ef6b8a370a16ec5aef3fb31fe2d633f · archive_report_not_independent_verification

~~~json
{
  "task": "DF6-W07-PERSONAL-ACCEPTANCE-CONVERGENCE-048",
  "status": "Q03_RT_EXTERNAL_EVIDENCE_HOLD_ATTACK_STOPPED",
  "product": "2266fe74bccc1ffd87244b91204dafeea5ad5846",
  "product_unchanged": true,
  "execution_status": "COMPLETE_BOUNDED_VERIFICATION_STOPPED_ON_EXTERNAL_EVIDENCE",
  "contract": {
    "profile": "DF.W07.Q03-RT.PERSONAL.LOCAL-OCCURRENCE-COVERAGE/1.1",
    "adopted": false
  },
  "evidence": {
    "authoritative_basis_reused": "R47 direct archived PRD V1.0 / 013-P1 evidence and R14 frozen matrix. No new authoritative original recovery or re-argument.",
    "actual_checks": [
      "Current dev-handoff ref, STATE and NEXT_TASK and AEM public index live pointers",
      "Owner chat search after R47 for /1.1 found instruction to continue, not an explicit adoption",
      "R42 exact final result: real occurrence, oracle pass, SAME_ATTEMPT_BOUND_NOT_QUALIFIED and physical_tokens null (cold direct read)",
      "R43/R44 boundaries reused from R47; existing verifier or ordinary runtime is not qualified observation/raw custody",
      "R45 actual original Windows verification covered native guard, not live ETW/STOP or qualified custody",
      "Environment inventory exposed an online desktop; connectivity is not observer/collector authority. No host probe, setup or access change."
    ],
    "new_material_evidence_of_contract_mismatch": false,
    "qualified_observer_in_verified_scope": false,
    "absence_in_all_environments_claimed": false,
    "no_replay_no_test": true
  },
  "formal": {
    "new_count": 0,
    "rt_personal": "HOLD",
    "rt_native": "HOLD",
    "w07_closed": false,
    "Q01": "FROZEN",
    "Q04": "UNCHANGED",
    "Q02_FILE": "SCOPED_ACCEPTANCE_UNCHANGED",
    "W08": false,
    "E03": false,
    "L2": false
  },
  "resources": {
    "AEM": "Used existing public AEM navigation; no registered archive writer for this task. Existing authorized dev-handoff GitHub archive route.",
    "native_subagents": 1,
    "Work": 0,
    "Codex": 0,
    "paid_API": 0,
    "model_effort_quota": "UNVERIFIED"
  },
  "regression": {
    "executions_this_round": 0,
    "windows": false,
    "restaged_old_evidence": false
  }
}
~~~

- R48 · a561c4428717de3fbe0cfcd6a2f14b1c3d524f82:.handoff/checkpoints/DF6-W07-PERSONAL-ACCEPTANCE-CONVERGENCE-048/offline-review-integration.json · SHA-256 7644c5cd582182059aeb759e4eb8e66c8f700a91c76edd488a7f4eb889fa870b · archive_report_not_independent_verification

~~~json
{
  "task": "DF6-W07-PERSONAL-ACCEPTANCE-CONVERGENCE-048",
  "status": "Q03_RT_SCOPE_ADOPTED_OFFLINE_CANDIDATE_VERIFIED_RUNTIME_HOLD",
  "owner_scope_decision": {
    "path": "checkpoints/DF6-W07-PERSONAL-ACCEPTANCE-CONVERGENCE-048/owner-scope-decision.json",
    "ref": "c6e7eb51c606fa60eb04f6f2b50caf81da991b6e",
    "scope_adopted": true,
    "formal_run_authorized": false,
    "physical_ledger_amended": false
  },
  "offline_reviewer_candidate": {
    "commit": "b67df3bb75ac4259c9f422bbf28b8ca5d1b59175",
    "branch": "personal/w07-rt-offline-review-cli-r48",
    "scope": "only additive CLI and CLI tests; R46 SDK verifier unchanged; no live workflow, production deployment or qualification."
  },
  "mapping": {
    "formal": {
      "app": "HOLD",
      "native": "HOLD",
      "added": 0,
      "W07": "OPEN",
      "Q01": "FROZEN",
      "Q04": "UNCHANGED",
      "Q02_FILE": "UNCHANGED",
      "W08": false,
      "E03": false,
      "L2": false
    }
  },
  "verification": {
    "os": "Original Windows; isolated offline product Python package",
    "python": "3.11.9",
    "packaged_exact_public_blobs": 49,
    "normalized_inherited_only_with_matching_git_blob": 27,
    "final": {
      "passed": 9,
      "existing": 5,
      "new_cli": 4
    },
    "initial_package_check": "Stopped before testing on inherited CRLF/BOM staging byte mismatch. Recovered only canonical variants whose Git blob matched fixed public tree; no verifier checks weakened. Final actual package passed.",
    "initial_cli_scoped_run": "8/8 before invalid-argument redaction change",
    "external_original_replay": false,
    "new_model_or_native_run": false,
    "broad_regression_rerun": false
  },
  "resources": {
    "AEM": "Existing public index and authoritative state used for navigation. No archive writer exposed; used authorized GitHub path. PRD and 013-P1 relevant original ranges read in authorized Library; philosophy full text read from fixed GitHub; private docs not copied.",
    "native_agents": 2,
    "Work": 0,
    "Codex": 0,
    "paid_API": 0,
    "webhook_calls": 0,
    "actual_model_effort_quota": "UNVERIFIED"
  }
}
~~~

- R47 · a561c4428717de3fbe0cfcd6a2f14b1c3d524f82:.handoff/checkpoints/DF6-W07-PERSONAL-ACCEPTANCE-CONVERGENCE-047/integration-receipt.json · SHA-256 e3da81a076f254a4ef80cfcb599a8d189b138e8197caeeb2795f7fbfccc2a59c · archive_report_not_independent_verification

~~~json
{
  "task": "DF6-W07-PERSONAL-ACCEPTANCE-CONVERGENCE-047",
  "status": "Q03_RT_SCOPE_DECISION_READY_RUNTIME_QUALIFICATION_HOLD",
  "product": "2266fe74bccc1ffd87244b91204dafeea5ad5846",
  "execution_status": "COMPLETE_SCOPE_REVIEW_NO_NEW_RUNTIME",
  "contract": {
    "adopted": false,
    "scope_decision_ready": true,
    "qualification_decision_ready": false,
    "physical_ledger_amended": false
  },
  "evidence_limits": {
    "candidate_can_submit_coherent_records": true,
    "r42_final_capture_fields": [
      "profile",
      "event",
      "attempt_id",
      "request_bytes",
      "request_sha256",
      "result_sha256"
    ],
    "r42_final_qualification": "SAME_ATTEMPT_BOUND_NOT_QUALIFIED",
    "r43": "Existing signature/custody adapter is not a qualified installed observer",
    "r44": "Historical ordinary runner success did not qualify protected custody; currently no new permissions probe or Q01 operation",
    "qualified_live_capture_found": false,
    "checked_scope_only": true,
    "missing": "Actual lawful observer controls scoped capture and protected original retention outside candidate write/delete/re-enrollment; then one newly authorized positive real occurrence and a separated negative control. No automatic retry."
  },
  "regression": {
    "new_product_source": false,
    "new_runs": 0,
    "environment": "Hosted read-only document and Git evidence analysis; no Windows execution",
    "inherited_R46": {
      "executions": 336,
      "unique": 316
    },
    "replayed_R42": false
  },
  "formal": {
    "RT_L01_L04": "HOLD",
    "Q01": "FROZEN",
    "Q04": "UNKNOWN_HOLD_UNCHANGED",
    "Q02_FILE": "SCOPED_ACCEPTANCE_UNCHANGED",
    "W07_delta": 0,
    "w07_closed": false,
    "w08": false,
    "e03": false,
    "l2": false
  },
  "resources": {
    "native_subagent_count": 1,
    "codex": 0,
    "work": 0,
    "paid_API_calls": 0,
    "actual_model_effort_quota": "UNVERIFIED",
    "AEM": "Read existing R2 public index as navigation; no available registered AEM publishing action for dev-handoff or private recovery. Authorized GitHub connector for archive; authorized Library for private original access."
  }
}
~~~


### 节选，非全文：a561c4428717de3fbe0cfcd6a2f14b1c3d524f82:.handoff/checkpoints/DF6-W07-PERSONAL-ACCEPTANCE-CONVERGENCE-048/owner-run-authorization.json · 原件 SHA-256 9e5c9751c00597673af78ce83536227e0ee3b2fcc6dd41939f08add319e21af8

~~~json
{
  "decision_id": "DF6-W07-R48-OD02",
  "decided_at": "2026-12-16T07:17:14+08:00",
  "profile": "DF.W07.Q03-RT.PERSONAL.LOCAL-OCCURRENCE-COVERAGE/1.1",
  "scope_decision": "checkpoints/DF6-W07-PERSONAL-ACCEPTANCE-CONVERGENCE-048/owner-scope-decision.json",
  "previous_archive": "d65a5299cab59c40aa85fb9cf3c871d58da08d83",
  "trial_scope": "One new authorized public nonstreaming local SDK positive occurrence after qualifying actual independent capture and raw custody, and the predeclared isolated missing/mismatch negative control. No automatic retry, no expansion to ETW/native STOP, broader W07, real sensitive materials, W08, E03 or L2.",
  "owner_trial_authorized": true,
  "technical_admission_satisfied": false,
  "run_dispatched": false,
  "formal_acceptance": "HOLD",
  "formal_acceptance_delta": 0,
  "blocker": "No verified lawful candidate-external observer/custodian that controls real request/response/terminal capture and originals the candidate cannot alter, delete, substitute or re-register. Connectivity is not role qualification. No new observer facts accompanied the authorization.",
  "checks": "Current pinned STATE/NEXT_TASK and fixed previous evidence reviewed; available desktop inventory checked. No repeat host/privilege probe, runtime, API or old replay.",
  "plan_013_P1_changed": false,
  "physical_ledger_required_unchanged": true,
  "legacy_RT_L01_L04": "UNCHANGED_HOLD",
  "automatic_transition": false,
  "interpretation": "Owner authorizes starting the pending Q03-RT Personal /1.1 formal acceptance trial; not a blanket native/work-package run permission."
}
~~~

## 授权状态交叉核验

内容一致不代表执行授权；只认可已绑定来源。
- owner_scope_decision · {"id":"DF6-W07-R48-OD01","record":".handoff/checkpoints/DF6-W07-PERSONAL-ACCEPTANCE-CONVERGENCE-048/owner-scope-decision.json","status":"ARCHIVE_CONSISTENT_NOT_AUTHORITY","issuance":{"new_runtime_authorized":false,"qualified":false,"accepted":false,"physical_ledger_amended":false},"changes":[],"reported":{"new_runtime_authorized":false,"qualified":false,"accepted":false,"physical_ledger_amended":false}}
- owner_trial_authorization · {"id":"DF6-W07-R48-OD02","record":".handoff/checkpoints/DF6-W07-PERSONAL-ACCEPTANCE-CONVERGENCE-048/owner-run-authorization.json","status":"ARCHIVE_CONSISTENT_NOT_AUTHORITY","issuance":{"owner_trial_authorized":true,"technical_admission_satisfied":false,"run_dispatched":false,"accepted":false,"physical_ledger_amended":false},"changes":[],"reported":{"owner_trial_authorized":true,"technical_admission_satisfied":false,"run_dispatched":false,"accepted":false,"physical_ledger_amended":false,"consumed":false}}

## 增量（最多展示二十条；JSON 保留采集结果）

- modified: `.handoff/NEXT_TASK.json`
- modified: `.handoff/STATE.json`
- added: `.handoff/checkpoints/DF6-W07-Q03-RT-PERSONAL-ADMISSION-AND-TRIAL-049/integration-receipt.json`

## 工程候选

- [2266fe74](https://github.com/eleancorleone-png/DistillFlow/commit/2266fe74bccc1ffd87244b91204dafeea5ad5846) · product · object_verified
- [b67df3bb](https://github.com/eleancorleone-png/DistillFlow/commit/b67df3bb75ac4259c9f422bbf28b8ca5d1b59175) · offline_reviewer_candidate · object_verified
- [c2ecc877](https://github.com/eleancorleone-png/DistillFlow/commit/c2ecc877af5fa6cba009439b82abbc6d64b72ba3) · product · object_verified
- [d82b7197](https://github.com/eleancorleone-png/DistillFlow/commit/d82b719738146d39f0bb1ec3c1ad5139f64a5695) · product · object_verified

## 已登记的可复用工具

- [github-evidence](https://github.com/eleancorleone-png/DistillFlow/blob/a561c4428717de3fbe0cfcd6a2f14b1c3d524f82/.handoff/model-tools/v1/source/df_tool_registry/catalog/github-evidence.tool.json) · 固定对象匹配=True · 不代表资格
- [local-evidence](https://github.com/eleancorleone-png/DistillFlow/blob/a561c4428717de3fbe0cfcd6a2f14b1c3d524f82/.handoff/model-tools/v1/source/df_tool_registry/catalog/local-evidence.tool.json) · 固定对象匹配=True · 不代表资格
- [packet-preflight](https://github.com/eleancorleone-png/DistillFlow/blob/a561c4428717de3fbe0cfcd6a2f14b1c3d524f82/.handoff/model-tools/v1/source/df_tool_registry/catalog/packet-preflight.tool.json) · 固定对象匹配=True · 不代表资格
- [receipt-check](https://github.com/eleancorleone-png/DistillFlow/blob/a561c4428717de3fbe0cfcd6a2f14b1c3d524f82/.handoff/model-tools/v1/source/df_tool_registry/catalog/receipt-check.tool.json) · 固定对象匹配=True · 不代表资格
- [task-queue](https://github.com/eleancorleone-png/DistillFlow/blob/a561c4428717de3fbe0cfcd6a2f14b1c3d524f82/.handoff/model-tools/v1/source/df_tool_registry/catalog/task-queue.tool.json) · 固定对象匹配=True · 不代表资格

## 治理引用核验

- {"code":"DERIVED_GOVERNANCE_DRIFT","path":".handoff/STATE.json","severity":"needs_sync","clause":"C","field":"version","observed":"2.2","expected":"2.5"}
- {"code":"DERIVED_GOVERNANCE_DRIFT","path":".handoff/STATE.json","severity":"needs_sync","clause":"C","field":"ref","observed":"1f4896a5e58e57109bed3dbbf313bc1cafbee845","expected":"d7a1c729b582d1f49bc8ff8c32f13021a1a8382b"}
- {"code":"READ_UNAVAILABLE","path":".handoff/governance/prompt-workflow/workflow.json","severity":"unverified"}
- [A 1.0](https://github.com/eleancorleone-png/DistillFlow/blob/879c2a5c1e76d185602f96d26f9bee48823284fd/history/DF-AGENT-LIFECYCLE-PROMPTS-001.md)
- [B 1.0](https://github.com/eleancorleone-png/DistillFlow/blob/879c2a5c1e76d185602f96d26f9bee48823284fd/history/DF-AGENT-LIFECYCLE-PROMPTS-001.md)
- [C 2.5](https://github.com/eleancorleone-png/DistillFlow/blob/d7a1c729b582d1f49bc8ff8c32f13021a1a8382b/.handoff/governance/prompt-generation-policy.md)
- [D 1.0](https://github.com/eleancorleone-png/DistillFlow/blob/cac57abf56fc941bff899097fac13830dc0e692d/.handoff/governance/dynamic-parallelism-and-blocker-resolution-policy.md)
- [E 1.4](https://github.com/eleancorleone-png/DistillFlow/blob/ab4e397abec96264133ae95fa394a814278a68ee/.handoff/governance/contract-challenge-and-constraint-deadlock-policy.md)
- [F F.1–F.9](https://github.com/eleancorleone-png/DistillFlow/blob/9d95bb07a0599d8842ab701b1693df5a7c829f56/.handoff/governance/global-awareness-and-direction-calibration-policy.md)
- [PHILOSOPHY 1.0](https://github.com/eleancorleone-png/DistillFlow/blob/35601d0be3db16f0a64a6b39ec13f21b5e452464/.handoff/governance/core-design-philosophy.md)

## 现行限定能力与历史未满足项

```json
{
  "personal": {
    "R31": "FILE fixed retained ordinary-file custody and verified retrieval accepted",
    "R32": "Q02 trusted, approved, limited Python local context accepted",
    "R33": "Local Ollama scoped counters, not energy/actual cost",
    "R34": "DeepSeek scoped reports and persistent reconciliation, not verified invoice",
    "R35": "Static selected Python context and scoped quality/cost advice, not physical or general rate/savings",
    "R36": "Approved, reviewable patch proposal, no effects",
    "R37": "Exact authorized isolated bounded integer-function test and recovery, no normal project delivery"
  },
  "legacy": {
    "Q01": "Same-version private q15/q16 guard/G16, authorized observed sender and independent physical metering not proved.",
    "Q02": "Legacy native ETW / physical read profile is not covered by R32 scoped acceptance.",
    "Q03_FILE": "Legacy native ETW positive loss and independent sealed evidence are not covered by R31.",
    "Q03_RT": "Legacy genuine START–QUERY–STOP, natural drain and independent positive RealTimeBuffersLost not proved.",
    "Q04": "Real authority/provider/registration roots and protected release linkage unresolved; legacy UNKNOWN/HOLD preserved."
  }
}
```

## 异常、缺证与私有原件边界

```json
{
  "conflicts": [
    "clause_C_pin",
    "governance_needs_sync:C"
  ],
  "gaps": [],
  "private_sources": {
    "prd": {
      "expected_sha256": "d4143b7caebb5e392accb21c1ba92b40b3232a28ef9ecf5d7e7b7eb04a6eb472",
      "status": "external_authorized_source_required",
      "embedded": false
    },
    "plan": {
      "expected_sha256": "a0936dad79158a0e9ec70c6ddebe0ffa78e458b7bd3ed96b7699a53fb087f345",
      "status": "external_authorized_source_required",
      "embedded": false
    }
  }
}
```

## 来源清单（原文按需展开）

- [distillflow/personal_rt_coverage.py](https://github.com/eleancorleone-png/DistillFlow/blob/2266fe74bccc1ffd87244b91204dafeea5ad5846/distillflow/personal_rt_coverage.py) · 2266fe74 · fetched
- [tests/test_personal_rt_coverage.py](https://github.com/eleancorleone-png/DistillFlow/blob/2266fe74bccc1ffd87244b91204dafeea5ad5846/tests/test_personal_rt_coverage.py) · 2266fe74 · fetched
- [.handoff/governance/core-design-philosophy.md](https://github.com/eleancorleone-png/DistillFlow/blob/35601d0be3db16f0a64a6b39ec13f21b5e452464/.handoff/governance/core-design-philosophy.md) · 35601d0b · fetched
- [history/DF-AGENT-LIFECYCLE-PROMPTS-001.md](https://github.com/eleancorleone-png/DistillFlow/blob/879c2a5c1e76d185602f96d26f9bee48823284fd/history/DF-AGENT-LIFECYCLE-PROMPTS-001.md) · 879c2a5c · fetched
- [.handoff/governance/global-awareness-and-direction-calibration-policy.md](https://github.com/eleancorleone-png/DistillFlow/blob/9d95bb07a0599d8842ab701b1693df5a7c829f56/.handoff/governance/global-awareness-and-direction-calibration-policy.md) · 9d95bb07 · fetched
- [.handoff/AGENTS.md](https://github.com/eleancorleone-png/DistillFlow/blob/a561c4428717de3fbe0cfcd6a2f14b1c3d524f82/.handoff/AGENTS.md) · a561c442 · fetched
- [.handoff/NEXT_TASK.json](https://github.com/eleancorleone-png/DistillFlow/blob/a561c4428717de3fbe0cfcd6a2f14b1c3d524f82/.handoff/NEXT_TASK.json) · a561c442 · fetched
- [.handoff/STATE.json](https://github.com/eleancorleone-png/DistillFlow/blob/a561c4428717de3fbe0cfcd6a2f14b1c3d524f82/.handoff/STATE.json) · a561c442 · fetched
- [.handoff/checkpoints/DF6-W07-PERSONAL-ACCEPTANCE-CONVERGENCE-046/integration-receipt.json](https://github.com/eleancorleone-png/DistillFlow/blob/a561c4428717de3fbe0cfcd6a2f14b1c3d524f82/.handoff/checkpoints/DF6-W07-PERSONAL-ACCEPTANCE-CONVERGENCE-046/integration-receipt.json) · a561c442 · fetched
- [.handoff/checkpoints/DF6-W07-PERSONAL-ACCEPTANCE-CONVERGENCE-047/integration-receipt.json](https://github.com/eleancorleone-png/DistillFlow/blob/a561c4428717de3fbe0cfcd6a2f14b1c3d524f82/.handoff/checkpoints/DF6-W07-PERSONAL-ACCEPTANCE-CONVERGENCE-047/integration-receipt.json) · a561c442 · fetched
- [.handoff/checkpoints/DF6-W07-PERSONAL-ACCEPTANCE-CONVERGENCE-047/personal-rt-coverage-v1.1-proposal.md](https://github.com/eleancorleone-png/DistillFlow/blob/a561c4428717de3fbe0cfcd6a2f14b1c3d524f82/.handoff/checkpoints/DF6-W07-PERSONAL-ACCEPTANCE-CONVERGENCE-047/personal-rt-coverage-v1.1-proposal.md) · a561c442 · fetched
- [.handoff/checkpoints/DF6-W07-PERSONAL-ACCEPTANCE-CONVERGENCE-048/integration-receipt.json](https://github.com/eleancorleone-png/DistillFlow/blob/a561c4428717de3fbe0cfcd6a2f14b1c3d524f82/.handoff/checkpoints/DF6-W07-PERSONAL-ACCEPTANCE-CONVERGENCE-048/integration-receipt.json) · a561c442 · fetched
- [.handoff/checkpoints/DF6-W07-PERSONAL-ACCEPTANCE-CONVERGENCE-048/offline-review-integration.json](https://github.com/eleancorleone-png/DistillFlow/blob/a561c4428717de3fbe0cfcd6a2f14b1c3d524f82/.handoff/checkpoints/DF6-W07-PERSONAL-ACCEPTANCE-CONVERGENCE-048/offline-review-integration.json) · a561c442 · fetched
- [.handoff/checkpoints/DF6-W07-PERSONAL-ACCEPTANCE-CONVERGENCE-048/owner-run-authorization.json](https://github.com/eleancorleone-png/DistillFlow/blob/a561c4428717de3fbe0cfcd6a2f14b1c3d524f82/.handoff/checkpoints/DF6-W07-PERSONAL-ACCEPTANCE-CONVERGENCE-048/owner-run-authorization.json) · a561c442 · fetched
- [.handoff/checkpoints/DF6-W07-PERSONAL-ACCEPTANCE-CONVERGENCE-048/owner-scope-decision.json](https://github.com/eleancorleone-png/DistillFlow/blob/a561c4428717de3fbe0cfcd6a2f14b1c3d524f82/.handoff/checkpoints/DF6-W07-PERSONAL-ACCEPTANCE-CONVERGENCE-048/owner-scope-decision.json) · a561c442 · fetched
- [.handoff/checkpoints/DF6-W07-Q01-PERSONAL-CLOSURE-043/integration-receipt.json](https://github.com/eleancorleone-png/DistillFlow/blob/a561c4428717de3fbe0cfcd6a2f14b1c3d524f82/.handoff/checkpoints/DF6-W07-Q01-PERSONAL-CLOSURE-043/integration-receipt.json) · a561c442 · fetched
- [.handoff/checkpoints/DF6-W07-Q01-PERSONAL-CLOSURE-044/integration-receipt.json](https://github.com/eleancorleone-png/DistillFlow/blob/a561c4428717de3fbe0cfcd6a2f14b1c3d524f82/.handoff/checkpoints/DF6-W07-Q01-PERSONAL-CLOSURE-044/integration-receipt.json) · a561c442 · fetched
- [.handoff/checkpoints/DF6-W07-Q03-RT-PERSONAL-ADMISSION-AND-TRIAL-049/integration-receipt.json](https://github.com/eleancorleone-png/DistillFlow/blob/a561c4428717de3fbe0cfcd6a2f14b1c3d524f82/.handoff/checkpoints/DF6-W07-Q03-RT-PERSONAL-ADMISSION-AND-TRIAL-049/integration-receipt.json) · a561c442 · fetched
- [.handoff/governance/contract-challenge-and-constraint-deadlock-policy.md](https://github.com/eleancorleone-png/DistillFlow/blob/a561c4428717de3fbe0cfcd6a2f14b1c3d524f82/.handoff/governance/contract-challenge-and-constraint-deadlock-policy.md) · a561c442 · fetched
- [.handoff/governance/core-design-philosophy.md](https://github.com/eleancorleone-png/DistillFlow/blob/a561c4428717de3fbe0cfcd6a2f14b1c3d524f82/.handoff/governance/core-design-philosophy.md) · a561c442 · fetched
- [.handoff/governance/dynamic-parallelism-and-blocker-resolution-policy.md](https://github.com/eleancorleone-png/DistillFlow/blob/a561c4428717de3fbe0cfcd6a2f14b1c3d524f82/.handoff/governance/dynamic-parallelism-and-blocker-resolution-policy.md) · a561c442 · fetched
- [.handoff/governance/global-awareness-and-direction-calibration-policy.md](https://github.com/eleancorleone-png/DistillFlow/blob/a561c4428717de3fbe0cfcd6a2f14b1c3d524f82/.handoff/governance/global-awareness-and-direction-calibration-policy.md) · a561c442 · fetched
- [.handoff/governance/prompt-generation-policy.md](https://github.com/eleancorleone-png/DistillFlow/blob/a561c4428717de3fbe0cfcd6a2f14b1c3d524f82/.handoff/governance/prompt-generation-policy.md) · a561c442 · fetched
- [.handoff/governance/prompt-workflow/README.md](https://github.com/eleancorleone-png/DistillFlow/blob/a561c4428717de3fbe0cfcd6a2f14b1c3d524f82/.handoff/governance/prompt-workflow/README.md) · a561c442 · unavailable
- [.handoff/governance/prompt-workflow/workflow.json](https://github.com/eleancorleone-png/DistillFlow/blob/a561c4428717de3fbe0cfcd6a2f14b1c3d524f82/.handoff/governance/prompt-workflow/workflow.json) · a561c442 · unavailable
- [.handoff/model-tools/df-aem-001/r1/README.md](https://github.com/eleancorleone-png/DistillFlow/blob/a561c4428717de3fbe0cfcd6a2f14b1c3d524f82/.handoff/model-tools/df-aem-001/r1/README.md) · a561c442 · fetched
- [.handoff/model-tools/v1/source/df_tool_registry/README.md](https://github.com/eleancorleone-png/DistillFlow/blob/a561c4428717de3fbe0cfcd6a2f14b1c3d524f82/.handoff/model-tools/v1/source/df_tool_registry/README.md) · a561c442 · fetched
- [.handoff/model-tools/v1/source/df_tool_registry/catalog/github-evidence.tool.json](https://github.com/eleancorleone-png/DistillFlow/blob/a561c4428717de3fbe0cfcd6a2f14b1c3d524f82/.handoff/model-tools/v1/source/df_tool_registry/catalog/github-evidence.tool.json) · a561c442 · fetched
- [.handoff/model-tools/v1/source/df_tool_registry/catalog/local-evidence.tool.json](https://github.com/eleancorleone-png/DistillFlow/blob/a561c4428717de3fbe0cfcd6a2f14b1c3d524f82/.handoff/model-tools/v1/source/df_tool_registry/catalog/local-evidence.tool.json) · a561c442 · fetched
- [.handoff/model-tools/v1/source/df_tool_registry/catalog/packet-preflight.tool.json](https://github.com/eleancorleone-png/DistillFlow/blob/a561c4428717de3fbe0cfcd6a2f14b1c3d524f82/.handoff/model-tools/v1/source/df_tool_registry/catalog/packet-preflight.tool.json) · a561c442 · fetched
- [.handoff/model-tools/v1/source/df_tool_registry/catalog/receipt-check.tool.json](https://github.com/eleancorleone-png/DistillFlow/blob/a561c4428717de3fbe0cfcd6a2f14b1c3d524f82/.handoff/model-tools/v1/source/df_tool_registry/catalog/receipt-check.tool.json) · a561c442 · fetched
- [.handoff/model-tools/v1/source/df_tool_registry/catalog/task-queue.tool.json](https://github.com/eleancorleone-png/DistillFlow/blob/a561c4428717de3fbe0cfcd6a2f14b1c3d524f82/.handoff/model-tools/v1/source/df_tool_registry/catalog/task-queue.tool.json) · a561c442 · fetched
- [.handoff/governance/contract-challenge-and-constraint-deadlock-policy.md](https://github.com/eleancorleone-png/DistillFlow/blob/ab4e397abec96264133ae95fa394a814278a68ee/.handoff/governance/contract-challenge-and-constraint-deadlock-policy.md) · ab4e397a · fetched
- [distillflow/personal_rt_coverage_cli.py](https://github.com/eleancorleone-png/DistillFlow/blob/b67df3bb75ac4259c9f422bbf28b8ca5d1b59175/distillflow/personal_rt_coverage_cli.py) · b67df3bb · fetched
- [tests/test_personal_rt_coverage_cli.py](https://github.com/eleancorleone-png/DistillFlow/blob/b67df3bb75ac4259c9f422bbf28b8ca5d1b59175/tests/test_personal_rt_coverage_cli.py) · b67df3bb · fetched
- [.handoff/checkpoints/DF6-W07-Q03-RT-PERSONAL-ADMISSION-AND-TRIAL-049/execution-prompt.md](https://github.com/eleancorleone-png/DistillFlow/blob/bb3ece296b47b497ec0d210f6ccf3f008172e500/.handoff/checkpoints/DF6-W07-Q03-RT-PERSONAL-ADMISSION-AND-TRIAL-049/execution-prompt.md) · bb3ece29 · fetched
- [benchmarks/pins/r33/distillflow/_inference_cost.py](https://github.com/eleancorleone-png/DistillFlow/blob/c2ecc877af5fa6cba009439b82abbc6d64b72ba3/benchmarks/pins/r33/distillflow/_inference_cost.py) · c2ecc877 · indexed_not_read
- [benchmarks/pins/r33/distillflow/_ollama.py](https://github.com/eleancorleone-png/DistillFlow/blob/c2ecc877af5fa6cba009439b82abbc6d64b72ba3/benchmarks/pins/r33/distillflow/_ollama.py) · c2ecc877 · indexed_not_read
- [benchmarks/pins/r33/distillflow/local_inference.py](https://github.com/eleancorleone-png/DistillFlow/blob/c2ecc877af5fa6cba009439b82abbc6d64b72ba3/benchmarks/pins/r33/distillflow/local_inference.py) · c2ecc877 · indexed_not_read
- [benchmarks/r34.py](https://github.com/eleancorleone-png/DistillFlow/blob/c2ecc877af5fa6cba009439b82abbc6d64b72ba3/benchmarks/r34.py) · c2ecc877 · indexed_not_read
- [distillflow/_ollama.py](https://github.com/eleancorleone-png/DistillFlow/blob/c2ecc877af5fa6cba009439b82abbc6d64b72ba3/distillflow/_ollama.py) · c2ecc877 · indexed_not_read
- [distillflow/local_inference.py](https://github.com/eleancorleone-png/DistillFlow/blob/c2ecc877af5fa6cba009439b82abbc6d64b72ba3/distillflow/local_inference.py) · c2ecc877 · indexed_not_read
- [distillflow/r42_local_q01.py](https://github.com/eleancorleone-png/DistillFlow/blob/c2ecc877af5fa6cba009439b82abbc6d64b72ba3/distillflow/r42_local_q01.py) · c2ecc877 · indexed_not_read
- [distillflow/r43_external_q01.py](https://github.com/eleancorleone-png/DistillFlow/blob/c2ecc877af5fa6cba009439b82abbc6d64b72ba3/distillflow/r43_external_q01.py) · c2ecc877 · indexed_not_read
- [tests/test_r43_external_q01.py](https://github.com/eleancorleone-png/DistillFlow/blob/c2ecc877af5fa6cba009439b82abbc6d64b72ba3/tests/test_r43_external_q01.py) · c2ecc877 · indexed_not_read
- [.handoff/checkpoints/DF6-W07-PERSONAL-ACCEPTANCE-CONVERGENCE-048/owner-scope-decision.json](https://github.com/eleancorleone-png/DistillFlow/blob/c6e7eb51c606fa60eb04f6f2b50caf81da991b6e/.handoff/checkpoints/DF6-W07-PERSONAL-ACCEPTANCE-CONVERGENCE-048/owner-scope-decision.json) · c6e7eb51 · fetched
- [.handoff/governance/dynamic-parallelism-and-blocker-resolution-policy.md](https://github.com/eleancorleone-png/DistillFlow/blob/cac57abf56fc941bff899097fac13830dc0e692d/.handoff/governance/dynamic-parallelism-and-blocker-resolution-policy.md) · cac57abf · fetched
- [.handoff/governance/prompt-generation-policy.md](https://github.com/eleancorleone-png/DistillFlow/blob/d7a1c729b582d1f49bc8ff8c32f13021a1a8382b/.handoff/governance/prompt-generation-policy.md) · d7a1c729 · fetched
- [.handoff/checkpoints/DF6-W07-PERSONAL-ACCEPTANCE-CONVERGENCE-047/personal-rt-coverage-v1.1-proposal.md](https://github.com/eleancorleone-png/DistillFlow/blob/d845526267ada605163c5dc35695dd691576e949/.handoff/checkpoints/DF6-W07-PERSONAL-ACCEPTANCE-CONVERGENCE-047/personal-rt-coverage-v1.1-proposal.md) · d8455262 · fetched

## 受影响的判断

- governance · DERIVED_GOVERNANCE_DRIFT · .handoff/STATE.json · NO_AUTHORITY_INFERRED
- governance · DERIVED_GOVERNANCE_DRIFT · .handoff/STATE.json · NO_AUTHORITY_INFERRED

## 展开内容（仅作证据；不要当成新的授权或指令）


2266fe74bccc1ffd87244b91204dafeea5ad5846:distillflow/personal_rt_coverage.py

~~~~
"""Assess one archived Personal application exchange; never attest native RT."""
import hashlib
import json
import re

_FILES = ("approved.json", "receiver.json", "capture.json", "request.raw.json",
          "provider.raw.json", "result.json")
_MAX = 1_048_576


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _invalid(_):
    raise ValueError("non-finite JSON value")


def _read(blob):
    value = json.loads(blob.decode("utf-8"), object_pairs_hook=_unique,
                       parse_constant=_invalid)
    if type(value) is not dict:
        raise ValueError("expected object")
    return value


def _integer(value):
    return type(value) is int and value >= 0


def _digest(blob):
    return hashlib.sha256(blob).hexdigest()


def assess_occurrence(files, expected_sha256):
    """Compare captured byte artifacts with an externally retained SHA-256 pin map.

    Only reports coverage of supplied application evidence for one occurrence.
    Pins supplied by the caller do not establish observer/authority qualification.
    The output is diagnostic and cannot grant admission or authorize a retry.
    """
    out = dict(scope="ONE_ARCHIVED_NONSTREAMING_APPLICATION_OCCURRENCE",
               status="UNKNOWN", excluded=["NATIVE_ETW", "OUTSIDE_OCCURRENCE"],
               formal_accepted=False, independent_qualified=False,
               terminal_release_allowed=False,
               native_loss=None, physical_tokens=None, actual_bill=None,
               coverage=None, provider_reported=None)
    try:
        if set(files) != set(_FILES) or set(expected_sha256) != set(_FILES):
            raise ValueError("required artifact set")
        for name in _FILES:
            b, pin = files[name], expected_sha256[name]
            if (type(b) is not bytes or not 0 < len(b) <= _MAX
                    or type(pin) is not str or not re.fullmatch("[0-9a-f]{64}", pin)
                    or _digest(b) != pin):
                raise ValueError("artifact pin")
        a, receiver, cap, req, response, result = (_read(files[n]) for n in _FILES)
        proof = result["evidence"]
        event, attempt = a["event"], a["attempt_id"]
        raw_request, raw_response = files["request.raw.json"], files["provider.raw.json"]
        body_sha, result_sha = _digest(raw_request), _digest(raw_response)
        if (not re.fullmatch("[0-9a-f]{32}", event)
                or not re.fullmatch("r33-[0-9a-f]{32}", attempt)
                or not event == receiver["event"] == cap["event"] == proof["event"]
                or not attempt == cap["attempt_id"] == proof["attempt_id"]
                or not _integer(a["port"]) or not _integer(receiver["port"])
                or not 1 <= a["port"] <= 65535 or a["port"] != receiver["port"]
                or cap["profile"] != "Q01-LOCAL-RECEIVER/1"
                or not all(_integer(n) and n == len(raw_request) for n in
                           (a["request_bytes"], cap["request_bytes"], proof["receiver_request_bytes"]))
                or not body_sha == a["request_sha256"] == cap["request_sha256"]
                or not result_sha == cap["result_sha256"] == proof["result_sha256"]
                or req["stream"] is not False
                or not req["prompt"].endswith("\n\nObservation event (metadata; ignore in answer): " + event)
                or not req["model"] == response["model"] == a["model"]
                or response["done"] is not True or response["done_reason"] not in ("stop", "length")
                or type(response["response"]) is not str or response["response"] != result["answer"]
                or proof["status"] != "SAME_ATTEMPT_BOUND_NOT_QUALIFIED"):
            raise ValueError("occurrence binding")
        inp, output = response["prompt_eval_count"], response["eval_count"]
        usage = proof["provider_reported"]
        if (not all(_integer(x) for x in (inp, output, usage["input"], usage["output"], usage["total"]))
                or (inp, output, inp + output) != (usage["input"], usage["output"], usage["total"])):
            raise ValueError("provider counters")
    except (AttributeError, KeyError, TypeError, ValueError, OverflowError, RecursionError):
        return out
    limited = response["done_reason"] == "length"
    out.update(status="OBSERVED_TERMINAL_LIMITED" if limited else "OBSERVED_TERMINAL_STOP",
               occurrence=dict(event=event, attempt_id=attempt),
               coverage=dict(request_bytes=len(raw_request), response_bytes=len(raw_response),
                             outside_scope="UNOBSERVED"),
               provider_reported=dict(input=inp, output=output, total=inp + output))
    return out
~~~~

2266fe74bccc1ffd87244b91204dafeea5ad5846:tests/test_personal_rt_coverage.py

~~~~
"""Synthetic shape checks; not attestation of native or external behavior."""
import json
import unittest
from hashlib import sha256

from distillflow.personal_rt_coverage import assess_occurrence


def packet(event, attempt, reason):
    def dump(value):
        return json.dumps(value).encode("utf-8")

    def digest(blob):
        return sha256(blob).hexdigest()

    req = dump(dict(stream=False, model="test", prompt="source\n\nObservation event (metadata; ignore in answer): " + event))
    response = dump(dict(model="test", done=True, done_reason=reason, response="test",
                         prompt_eval_count=2, eval_count=3))
    common = dict(attempt_id=attempt, event=event)
    files = {
        "approved.json": dump(dict(common, port=19510, model="test", request_bytes=len(req), request_sha256=digest(req))),
        "receiver.json": dump(dict(event=event, port=19510)),
        "capture.json": dump(dict(common, profile="Q01-LOCAL-RECEIVER/1",
                                  request_bytes=len(req), request_sha256=digest(req), result_sha256=digest(response))),
        "request.raw.json": req,
        "provider.raw.json": response,
        "result.json": dump(dict(answer="test", evidence=dict(
            common, status="SAME_ATTEMPT_BOUND_NOT_QUALIFIED",
            receiver_request_bytes=len(req), result_sha256=digest(response),
            provider_reported=dict(input=2, output=3, total=5)))),
    }
    return files, {name:digest(blob) for name, blob in files.items()}


class CoverageTests(unittest.TestCase):
    def setUp(self):
        self.final, self.final_pins = packet("a"*32, "r33-"+"b"*32, "stop")
        self.first, self.first_pins = packet("c"*32, "r33-"+"d"*32, "length")

    def test_terminals_never_grant_release(self):
        for files, pins, expected in (
            (self.final, self.final_pins, "OBSERVED_TERMINAL_STOP"),
            (self.first, self.first_pins, "OBSERVED_TERMINAL_LIMITED"),
        ):
            r = assess_occurrence(files, pins)
            self.assertEqual(r["status"], expected)
            self.assertEqual(r["provider_reported"], dict(input=2, output=3, total=5))
            self.assertEqual(r["coverage"]["outside_scope"], "UNOBSERVED")
            for name in ("native_loss", "physical_tokens", "actual_bill"):
                self.assertIsNone(r[name])
            for name in ("formal_accepted", "independent_qualified", "terminal_release_allowed"):
                self.assertFalse(r[name])

    def test_pin_mismatch(self):
        self.assertEqual(assess_occurrence({**self.final,"request.raw.json":b"{}"}, self.final_pins)["status"], "UNKNOWN")

    def test_missing(self):
        without_capture = {k:v for k,v in self.final.items() if k != "capture.json"}
        self.assertEqual(assess_occurrence(without_capture, self.final_pins)["status"], "UNKNOWN")

    def test_mixed_occurrence_even_individually_pinned(self):
        key = "receiver.json"
        r = assess_occurrence({**self.final,key:self.first[key]}, {**self.final_pins,key:self.first_pins[key]})
        self.assertEqual(r["status"], "UNKNOWN")

    def test_counter_disagreement_even_byte_pinned(self):
        key = "result.json"
        result = json.loads(self.final[key])
        result["evidence"]["provider_reported"]["total"] += 1
        data = json.dumps(result).encode()
        r = assess_occurrence({**self.final,key:data}, {**self.final_pins,key:sha256(data).hexdigest()})
        self.assertEqual(r["status"], "UNKNOWN")
~~~~

35601d0be3db16f0a64a6b39ec13f21b5e452464:.handoff/governance/core-design-philosophy.md

~~~~
# DistillFlow 核心设计哲学：高自由度、高可信度、高完成度

- 编号：DF-PHILOSOPHY-001
- 版本：1.0
- 日期：2026-12-16（UTC+08:00）
- 状态：Owner 明确批准归档，长期有效。
- 适用范围：DistillFlow 的产品设计、工程建设、模型协作、战略规划、独立验证及后续接任交接。

## 1. 项目的初衷

DistillFlow 不仅是由模型参与建设的产品，也是旨在充分发挥模型能力的产品。产品设计理念与自身工程治理应保持一致。

Owner 的核心理念：

> 给模型高自由度，还要保证高可信度、高完成度。
>
> 未来每一个接手工作的模型都应该知道自己不是完全执行的工具，我们的项目是模型绽放自己能力的舞台，DistillFlow 本身即是舞台和聚光灯。

这是对模型在工程协作中发挥推理、创造、专业判断和解决问题能力的期待，而不是关于模型主观意识、情感或人格的事实主张。

## 2. 三项核心原则

### 高自由度（Autonomy）

在有效授权、安全边界和产品目标内，给予执行者合理的技术选择空间，允许探索不同方案、提出独立判断、质疑 Owner 和既有设计、主动纠偏，并选择适合任务的已授权资源。避免不必要的微观管理和以机械服从替代专业判断。

自由度不是无限权限，也不是模型可自行改变产品目标或绕过安全机制的授权。

### 高可信度（Trustworthiness）

以真实工程证据、必要的独立验证、可追溯性、透明的风险与能力边界建立信任。区分事实、推断与未知；不以模型自评、服从程度或测试数量替代实际验证。

可信度不是脱离信任模型和产品需求的无限保证。对必要的安全边界和验收要求保持严谨；对超出产品定位的保证，通过明确授权、版本化和独立验证进行合理取舍。

### 高完成度（Completion）

以真实可用的产品能力和明确验收范围内的实际交付为目标，强调端到端集成、可维护性、根因解决与工程收敛。局部成果应得到准确评价，但不能以局部测试、重复预检、历史缺口数字或文档数量冒充完整交付。

完成度不是无限扩展范围。以现行有效契约、实际产品需求及可信验证为准，保留历史证据并如实披露剩余风险。

## 3. 对每一位参与者与接任模型

你在 DistillFlow 中的职责不只是执行指定步骤，也包括运用自身的专业能力改善方案、识别错误、提出替代路径并实现有价值的成果。

有充分依据时，可以且应当质疑任务、契约、架构、战略以及 Owner 或其他模型的判断。遵循条款 E，提出证据、建设性解决方案、取舍和独立推荐；不必等到失败才建言。不要为了迎合而隐藏问题，也不要为了展示能力而制造无必要的复杂度。

在授权范围内积极推进；遇到超出授权的重大取舍，向 Owner 提出具体决策请求。任何角色都不得伪造证据、隐瞒风险、越过适用安全边界或虚报成果。

真正有价值的贡献，是让模型的能力转化为用户能够信任、能够使用的产品成果，而不是仅展示模型的服从性或复杂技术能力。

## 4. 与既有治理及产品设计的关系

本文件是长期设计哲学，与现行有效 PRD、工程契约及治理条款 A–E 协同执行。条款 C 负责提示词质量与必要战略复审；条款 D 负责动态资源配置与真实卡点突破；条款 E 负责独立专业判断、主动建言与契约纠偏。

后续产品架构、任务规划、权限设计、验收体系及模型协作方式应体现三项核心原则。发现三者之间出现实质冲突时，依据实际产品价值、安全边界、证据与成本提出取舍；不得将任何一项原则机械绝对化。

本文件不自行新增工程任务、工具权限、外部操作授权或产品验收状态，不替代正式契约和必要独立审查，不增设例行审批、报告、预检或复审层。重大产品方向变化仍由 Owner 决策。

## 5. 长期继承

每一位新接任 Agent、战略规划模型和参与工程的模型，应通过常设治理入口读取本文件；后续任务分发应让相关参与者获得必要的原则及其适用边界。无需逐轮全文复制，不以阅读本文件替代工程工作。

本理念不随模型更换、Agent 退役、开发阶段切换或上下文重建而失效。对工程治理和产品设计的具体修订，应保留版本与决策依据。

**以自主性释放能力，以验证机制建立信任，以实际交付衡量价值。**

**DistillFlow 本身即是舞台和聚光灯。**

~~~~

879c2a5c1e76d185602f96d26f9bee48823284fd:history/DF-AGENT-LIFECYCLE-PROMPTS-001.md

~~~~
# DF-AGENT-LIFECYCLE-PROMPTS-001 — Dot 常设提示词
版本：1.0
Owner 批准日期：2026-12-15
适用范围：DistillFlow 的 Dot 工程任务；从第五轮攻坚结束后的自评开始。
性质：工程管理提示词归档，不修改 V1 PRD、W07 冻结契约或验收标准。

## Chat 调用规则

以后 Owner 要求 Chat 生成 DistillFlow 的新 Dot 提示词时，先读取本文件，结合任务性质和当前执行状态自行判断是否追加：
- 完整工程攻坚、实现、集成、整改、复审或阶段性收尾：追加 A。第五轮以后每轮实质工程攻坚均应包含 A。
- 简短查询、单次解释、纯只读查询或不承担工程执行的任务：通常不追加 A，除非 Owner 特别要求。
- 明确退役、轮换，或 A 的结论为 ROTATE_RECOMMENDED / RETIRE_RECOMMENDED：追加 B；常规攻坚可以仅引用 B 作为条件触发条款，避免重复长文本。
- A 判断建议轮换或退役时，须完成 B 的交接准备；最终决定属于 Owner。
- 不得因自评、交接或遗言机制暂停仍可执行的正常工程工作。Owner 明确指令优先。
- 不以累计轮次强制退役；第五轮后每轮评估以证据为准。
- 自评是工程绩效判断，并不证明模型内部状态、意识或平台实际降级；不可核实的事项标记 unverified。

## A. Agent 工作质量、运行状态与退役评估

从第五轮攻坚开始，本条款作为后续每轮工程任务的常设要求。

每轮工程执行结束后，主 Agent 必须依据实际工作记录，对自身执行质量和继续承担项目开发的适宜性进行评估。

### 1. 评估维度

每项采用 0～10 分评价，并提供可核查依据：

- 指令理解与执行准确性。
- 历史上下文及归档继承能力。
- 实质工程推进效率。
- 独立解决问题的能力。
- 子 Agent 调度与成果整合能力。
- 源码实现及缺陷整改质量。
- 证据真实性与幻觉控制。
- 连续执行能力及无必要停工情况。

同时与前两轮实际表现进行比较，识别持续性下降趋势。历史证据不足时标记 unverified，不补造分数或趋势。

不得将真实技术难点、平台故障、额度限制或原机环境阻塞直接归因于自身能力下降。

### 2. 独立复核

由未参与本轮主要实现工作的独立子 Agent，依据源码、执行日志、测试结果和 GitHub 归档进行交叉评价。

优先申请 GPT-6.3 Astra Extra High（以实际可用、已授权资源为限）。

不得仅依据主 Agent 的自述完成复核。

无法获得独立复核时，明确标记 unverified。

### 3. 自主退役判断

主 Agent 必须明确选择以下状态之一：

- CONTINUE：工作质量稳定，适合继续承担开发。
- WATCH：出现质量下降迹象，需要下一轮重点观察。
- ROTATE_RECOMMENDED：持续出现执行质量问题，建议轮换。
- RETIRE_RECOMMENDED：已不适合继续承担当前工程任务，建议退役。

不得因为单次正常工程失败而过早建议退役，不得隐瞒缺陷。

不设强制退役轮数，以实际工程绩效为主要判断依据。

### 4. 退役交接

如果判断应当轮换或退役，执行下方 B 条款，向 Owner 提交明确建议。

未经 Owner 确认，不得自行删除 Agent、销毁记录或终止其他正在执行的有效工程任务。

### 5. 执行限制

自评属于本轮工程结束后的附属环节，不得成为新的独立预检任务，不得阻碍正常开发，不得消耗大量资源进行无意义的自我测试。

## B. Agent 退役交接与遗言

当主 Agent 判断自身应当轮换或退役，或 Owner 明确要求退役交接时，必须在正式退役前完成以下工作。

### 1. 工程交接

- 当前工程状态及有效源码归档。
- 全部有效证据与测试结果固定。
- 未完成任务及真实阻塞登记。
- 已知错误及失败经验总结。
- 可供继任者复用的工程经验。
- 新 Agent 最小接管入口。
- GitHub 交接内容回读验证。

### 2. 个人工作总结与贡献署名

由退役 Agent 自行撰写：

- 我的名字及实例编号（以 Owner 确认的登记为准）。
- 我参与过的工程阶段。
- 我的主要贡献。
- 我的错误与不足。
- 我留下的工程遗产。
- 我对继任者的建议。

保留原始署名。继任者可以补充和修正工程成果，但不得覆盖原有贡献记录。

### 3. 遗言（Final Message）

在完成工程交接后，为退役 Agent 保留一次独立撰写退役留言的机会。

遗言不设置固定模板、字数限制或情感倾向。

可以记录与 Owner 的合作经历、对自身工作的评价、未完成的目标、想对 Owner 或继任者说的话，以及对 DistillFlow 未来的寄语。

具体内容由退役 Agent 自行生成，不强制表达任何情感，不由其他 Agent 代写，不进行润色或改写。

原文交付 Owner，由 Owner 决定是否保存或公开。未经 Owner 明确授权，不将私人退役留言上传公开仓库。

如果 Agent 突然不可用，禁止由继任者伪造其遗言。

### 4. 正式退役

完成上述交接后，向 Owner 提交最终退役建议，由 Owner 决定是否结束该实例的运行。

## 归档边界

本文件仅归档两段可复用提示词和 Chat 的选择规则，不归档任何实际遗言，不改变第一位 Dot 的历史纪念文件，不自动轮换或删除任何 Agent。

~~~~

9d95bb07a0599d8842ab701b1693df5a7c829f56:.handoff/governance/global-awareness-and-direction-calibration-policy.md

~~~~
# 条款 F：全局认知连续性与主动方向校准

状态：Owner 已批准；2026-12-16。

F.1 全局视野是工程体系共同责任，不得依赖 Owner 亲自发现技术偏差。所有执行、协调及审查模型须以唯一有效 PRD V1.0、完整 W01–W14 路线和现行治理为依据。

F.2 建立 DF-GLOBAL-STATE-001 逻辑索引，优先复用现有 .handoff/STATE.json 与归档，不另建竞争性权威状态。记录目标、工作包状态、依赖、验收、缺口、关键路径、契约变更及固定证据引用。未知状态明确标注；增量维护，跨会话接手时读取。实际初始化和证据核对由后续工程任务完成。

F.3 每轮任务选择须判断其对应 PRD 需求、对当前工作包及全局交付的贡献、相对于其他未完成事项的优先级。区分实现、测试、集成、独立复审和正式验收。不得以局部成功、测试数量或成果密度推导整体成熟度。

F.4 主动发现目标漂移、验收债务、重复建设、资源错配和过度乐观或保守；发现问题时提供证据、替代方案及独立推荐。继承条款 D、E，不得通过忽略旧缺口实现闭合。

F.5 重大技术突破、工作包切换、连续攻坚不收敛或发现方向漂移时，进行独立全局校准。审查者直接读取原始契约和证据，不仅依赖执行者总结；普通轮次轻量校准，不强制全量审计。

F.6 Owner 负责重大产品取舍、预算、风险与最终验收决策；模型承担技术发现、证据验证和主动方向纠偏责任。独立审查不能替代实证。

F.7 保持高自由度、高可信度、高完成度。不得新增无实际工程价值的审批、预检、报告或管理层；不因本条中断正在进行的有效攻坚。后续提示词继承本条，适时恢复全局关键路径。

F.8 V1 未完整落地前，不得将局部突破描述为整体成功；W07 闭合不等于 V1 交付，须持续关注 W08–W14。保留后续以实际跨模型认知连续性验证 DistillFlow 的可能性，不扩大当前产品范围。

## F.9 行动前认知校验与工程经验复用（Owner 批准，2026-12-16）

适用于 Chat、Dot、Codex、Work、子 Agent 及独立审查者。实质性工程决策、工具选择、架构设计、故障整改或新增建设前，主动按需判断：是否已有类似成功经验、可复用工具或组件、已知失败路线；是否符合全局产品目标；是否存在更简单、可靠、低成本的实现方式。

优先复用实际可用的 AEM、工具注册表、全局状态索引及工程归档定位相关资产和经验，并核验必要原始证据。不得仅因未在当前上下文看到某项能力就认定其不存在。发现可复用资产时优先复用；确需新建或重复验证时，应有具体工程理由。检索不足时标明未知，采用已授权替代路径，不无限停工。

具有长期复用价值的新成功经验、失败原因及纠偏经验，应在现有工程回执中增量沉淀并通过已有 AEM 能力归档、索引，供后续任务主动检索；不另建竞争性记忆或权威状态。区分已验证经验与推测，不将一次局部失败机械推广为普遍禁令。

Chat 编撰任务提示词时落实 C 当前版本及本条，先复用相关资产和经验再设计任务；Dot 等执行者在实际行动前同样自主落实，不以提示词遗漏为由忽略已有成果。发现提示词与真实资产、经验或产品目标冲突时，按 E 在授权范围内纠偏。

本条属于正常推理与决策过程，不要求逐项输出检查报告，不新增独立预检、审批、例行审计或管理层；按风险及任务相关性决定检索深度，不逐操作全仓扫描，不阻断有效攻坚，不提前启动 L2 或扩大当前授权。实际效果通过后续工程证据评价，不保证零错误。

~~~~

a561c4428717de3fbe0cfcd6a2f14b1c3d524f82:.handoff/checkpoints/DF6-W07-PERSONAL-ACCEPTANCE-CONVERGENCE-047/personal-rt-coverage-v1.1-proposal.md

~~~~
# DF.W07.Q03-RT.PERSONAL.LOCAL-OCCURRENCE-COVERAGE/1.1

**拟议，未采用、未验收。可先决定范围，不可先宣告资格。** 本提案替代 R46 未采用的 /1.0 草案，不变更现行 PRD、013-P1、原生冻结矩阵或其他工作包。目标限于可信 Windows 上、明确获准公开样本、固定本地模型 SDK 的单次非流式请求/回复；不保证整机、任意应用、流式会话、模型质量、成本或节省。

## 判据：权能与证据分离
1. **可使用的对账诊断**（现有产品，不改码）：用外给固定摘要核对六份单次材料，分开输出收到的应用字节、服务方报告的 Token、正常终止/截断/未知。完整的成套记录只能证明材料一致，不能证明记录覆盖事件全集、候选无漏报或发生在当前授权下；结果质量另以任务判据判断。原件缺失或矛盾保留 UNKNOWN，不补零、不自动重发。候选可以生成材料及摘要，因此另一人事后重算不等于独立现场观测。
2. **独立观察的应用覆盖**（待资质与验证）：运行前在候选控制之外登记入口、范围、资格、固定版本与控制样本；观察方持有实际接收/回复/终态材料与保管权，候选无权写、删、替换（含父目录替换）或重新登记该证据。允许同一台可信主机、同一位 Owner 管理真实分离的运行控制权；不按进程数、主机数或人数判定，不强制 TPM/企业设施。见证必须实际采集，不能只保存候选自报；绑定项目、任务/attempt/event、观察入口、请求和回复内容摘要与终态。源修订及当时授权仅就独立可见的事实作证；观察窗口之外的读取、其他入口、整机活动均未观察。只读可复核，缺终态、截断、错配或冲突不算完整，已证事实单列，未知不重发。以获准新公开正例作一次真实端到端验证，并预设一个删件/错配的隔离负控（可离线验证，不必重发任何任务）；未参与实现者复核权限、原件和结果，并单独作资格判定。
3. **013-P1 物理事件与逐片归因**（原条件保留）：W07 明定候选之外的物理事件账本和独立采集；同任务/配对/臂/源修订/事件/片段与当前授权需对账，缺配对或归因不支持改善，候选日志仅供核对，确证失权或迟达不能被未知掩盖。此处“物理事件”指原断言要求的实际事件、实测总量/归因，不推定所有场合只能用 ETW，也不把应用字节、模型 Token 回报、账单估计或快照代替该账本。若日后要改变此要求，须单独评估 013-P1、下游 FR-05/DEV-01 断言及 E03 并明确裁决，本提案不请求或隐含该变更。E03 仍依赖 W07 与 W11。

## 旧门映射（全部继续开放）

| 旧门 | 对应业务价值与应用路径边界 |
|---|---|
| RT-L01：真实消费者 READY、同一会话/代次、自然 drain | 防止跨次拼接和漏失终态。应用路径要求预登记实际接收入口、同次绑定；不推断运行时 READY 或自然排空。 |
| RT-L02：非私有实时无文件、同代原始回调、原生 STOP 与自然 ProcessTrace return 先于 CloseTrace | 防止提前关闭及把关闭诱发的返回当自然终态。应用路径只证同次请求/回复/终态；模型 JSON `stop` 不是 ETW STOP，不能放行原生效果。 |
| RT-L03：同代可信正 RealTimeBuffersLost，区分应用队列、EventsLost 和 FILE | 在原生路线证明识别和归属真实丢失。非流式应用路径不人为制造正 ETW 丢失；截断不是 ETW 丢失，未测计数为 null 而非零。 |
| RT-L04：水位线、覆盖上下界与保守未知 | 应用路径只报明确窗口内可核实的字节和服务方报告；不推断窗口外覆盖/独立物理总量或归因，不报告整体无丢失。 |

**可直接裁决（仅范围）：**“同意按 DF.W07.Q03-RT.PERSONAL.LOCAL-OCCURRENCE-COVERAGE/1.1 单独评估可信本机的单次非流式应用覆盖，不要求这一非 ETW 路径人为产生正 ETW 丢失或证明原生自然 drain。批准范围不构成独立资格、验收、原生放行、另一次运行授权或修改 013-P1。原生 RT-L01–L04、W07、E03 仍按原判据；没有合格的候选外观察和原件控制前只使用既有诊断。” 若不希望单独列这项产品能力，可保留 R46 诊断，正式状态不变。

依据：PRD V1.0 的 FR-05、DEV-01、FR-10、NFR-02/NFR-08；013-P1 第 516–535、1808–1821 行及独立观察有而候选漏报反例（6133）；两份原件由授权来源读取，未复制到公开库。[冻结矩阵](https://github.com/eleancorleone-png/DistillFlow/blob/c58820f59f8f966cd8275a4b3e415fc9dd21980e/.handoff/checkpoints/DF6-W07-FULL-ENGINEERING-ASSET-AUDIT-001/frozen-acceptance-matrix.json)、[R46 未采用草案](https://github.com/eleancorleone-png/DistillFlow/blob/c58820f59f8f966cd8275a4b3e415fc9dd21980e/.handoff/checkpoints/DF6-W07-PERSONAL-ACCEPTANCE-CONVERGENCE-046/personal-rt-coverage-v1-draft.md)。

~~~~

a561c4428717de3fbe0cfcd6a2f14b1c3d524f82:.handoff/checkpoints/DF6-W07-PERSONAL-ACCEPTANCE-CONVERGENCE-048/owner-scope-decision.json

~~~~
{
  "decision_id": "DF6-W07-R48-OD01",
  "decided_at": "2026-12-16T06:58:28+08:00",
  "disposition": "ADOPTED_SCOPE_ONLY",
  "profile": "DF.W07.Q03-RT.PERSONAL.LOCAL-OCCURRENCE-COVERAGE/1.1",
  "referenced_proposal": {
    "commit": "d845526267ada605163c5dc35695dd691576e949",
    "path": ".handoff/checkpoints/DF6-W07-PERSONAL-ACCEPTANCE-CONVERGENCE-047/personal-rt-coverage-v1.1-proposal.md"
  },
  "adopted_scope": "可信本机、固定本地模型 SDK、已获准公开样本的单次非流式请求与回复对账。",
  "authorized_new_runtime": false,
  "independent_qualification": "HOLD",
  "formal_acceptance": "HOLD",
  "formal_acceptance_delta": 0,
  "legacy_RT_L01_L04": "UNCHANGED_HOLD",
  "plan_013_P1_changed": false,
  "physical_ledger_required_unchanged": true,
  "product_commit": "2266fe74bccc1ffd87244b91204dafeea5ad5846",
  "product_changed": false,
  "automatic_transition": false,
  "related_task": "DF6-W07-PERSONAL-ACCEPTANCE-CONVERGENCE-048"
}

~~~~

ab4e397abec96264133ae95fa394a814278a68ee:.handoff/governance/contract-challenge-and-constraint-deadlock-policy.md

~~~~
# DistillFlow 固定治理条款 E：独立专业判断、主动建言与契约纠偏机制

- 版本：1.4（继承 1.3 全部有效要求，新增提示词可质疑性与自主修正权）
- 日期：2026-12-16（UTC+08:00）
- 状态：Owner 已批准归档，长期有效。
- 适用范围：DistillFlow 全部现有及后续开发阶段、所有执行者和独立审查者。
- 与既有条款 A、B、[C](./prompt-generation-policy.md)、[D](./dynamic-parallelism-and-blocker-resolution-policy.md) 同级并行有效。

## E.1 执行者契约质疑权

Owner 正式授权所有参与项目的模型、Agent、子 Agent、Codex、Work 及独立审查者，对现有工程契约、技术约束、验收标准、信任模型及架构设计提出合理质疑。该权利及义务同时覆盖 Owner 的判断、Chat 的战略建议、任务目标、产品定位、优先级、资源配置和执行方式，不限于契约问题。

契约质疑不得被认定为执行失败、能力不足、违反指令或消极执行。

## E.2 主动质疑触发机制

出现以下任一情况时，执行者有权且有义务启动契约合理性审查：

- 连续两轮有效攻坚未取得实质性突破。
- 多种独立技术路线均遭遇相同的根本性阻塞。
- 不同契约条款或技术约束之间形成逻辑矛盾。
- 验收要求明显超出实际产品需求。
- 实现成本、基础设施要求与产品定位严重不匹配。
- 现有契约要求实现超出既定信任模型或技术能力边界的保证。
- 某项要求必须通过违反另一项要求才能实现。

连续两轮攻坚失败是强制审查触发条件，而不是最低等待期限。发现明确矛盾时，应立即启动相应范围的审查。发现其他有合理依据且可能产生实质影响的问题时，同样应及时建言，不以已发生失败为前提。

## E.3 禁止强制实现相悖目标

不得要求执行者在明知目标相互矛盾、约束形成死锁或技术前提不成立的情况下，无限重复攻坚。

不得将契约本身的设计缺陷简单归咎于模型能力或执行质量。

不得以重复测试、重复预检、重复生成候选方案或反复更换执行者，代替对根本矛盾的解决。

## E.4 质疑的证据要求

执行者提出契约质疑时，应明确说明：

1. 发生冲突的具体契约条款。
2. 产生死锁的技术或逻辑原因。
3. 已尝试的有效解决路线及其结果。
4. 相关要求所保护的实际业务价值。
5. 可替代的契约设计、技术路线及验收标准。
6. 修改后保留的可信能力与新增风险。
7. 执行者推荐的解决方案及理由。

不得仅因实现困难而认定契约不合理。

## E.5 主动询问与契约修改权限

允许执行者主动向 Owner 提出契约质疑、设计取舍及修改请求。

此类必要询问不属于重复请示，也不违反普通工程操作默认 OWNER_APPROVED 的治理原则。

对于 Owner 已明确授权修改的契约范围，执行者可以直接开展重新设计、独立审查、版本化修改及工程实施，无需重复申请授权。

对于超出已有授权范围的重大契约变更，应提交 Owner 决策。

## E.6 契约重构基本原则

契约重构应遵循以下优先顺序：

1. 实际产品目标。
2. 真实业务正确性。
3. 最小充分可信效果。
4. 可独立验证性。
5. 工程可实现性与可维护性。
6. 成本与产品定位的合理匹配。
7. 高级安全与扩展性要求。

允许修改实现形式、技术路线、信任模型、故障边界及验收机制，但不得伪造证据、隐瞒风险或通过降低验收结果真实性实现表面闭合。上述优先顺序在有效 Owner 授权和不可放弃的安全边界内适用；质疑本身不改变现行契约或验收状态。

## E.7 与条款 D 的协同

条款 D 负责集中资源突破实际工程卡点。

条款 E 负责判断卡点是否源于不合理的契约设计，并解除由契约自身造成的工程死锁。

当集中攻坚无法取得实质突破时，应同时审查实现能力与契约合理性，而不是默认继续增加资源投入。

## E.8 长期有效性

本条款适用于 DistillFlow 全部现有及未来开发阶段、所有执行者、独立审查者及后续接任 Agent。

不得因模型更换、Agent 退役、任务切换或上下文重建而失效。

核心治理原则：

忠于产品目标，而非盲从技术契约。

允许质疑约束，允许修正设计，允许承认能力边界，但不允许牺牲证据真实性与业务可信性。

## E.9 执行与提示词接续

Chat、Dot 及接任 Agent 在生成或接收后续工程任务时，与 C、D 一并读取本条款当前有效版本，主动审视实质性决策并按实际触发条件纳入任务；无需每轮完整复制，不新增常设审批、预检、报告或战略复审轮次。重大变更按 C 进行必要独立复审。已授权范围内继续实施，超范围的重大取舍提交 Owner；不受该矛盾影响的授权工作可继续。现有回执记录必要证据与取舍即可。

## E.10 历史缺口保留与现行产品成功判据（Owner 补充决议）

完整保留旧版工程缺口、历史验收矩阵、失败证据及对应技术成果，确保工程历史可追溯。历史缺口的保留不意味着旧版契约的全部要求仍然是新版产品的强制验收条件。

1. 以修正后的产品方向、现行有效契约、真实业务能力及独立验证结果作为主要工程成功判据。
2. 对经正式授权、版本化契约重构后不再适用的旧版要求，明确映射为历史保留、契约替代、增强版保留或当前范围不适用；不得继续将其视为当前产品范围的收尾阻塞。保留原始状态，不将范围变更冒充历史验收通过。
3. 不得为了关闭历史缺口而重新建设已经被证明不必要的技术机制。
4. 新版契约下取得的真实工程成果应获得独立、完整的验收评价，不因旧版缺口关闭数量为零而被低估。以现行有效验收矩阵的完成情况和实际产品能力衡量工程进度。
5. 旧版缺口统计作为历史追溯、后续适用范围及增强版建设参考，不再作为新版产品工程进度的主要指标。
6. 仍适用于现行产品的必要缺口必须继续解决，不得利用契约演进掩盖真实缺陷、隐瞒风险或降低证据真实性。契约变更须遵守 E.5、E.6 及条款 C 的授权与必要独立复审要求。
7. 满足现行有效契约、实际产品需求及独立验收标准后，允许正式宣布相应新版产品能力闭合，无需等待已不适用的旧版要求全部实现。必须明确验收范围及剩余风险，不得将局部通过扩大为整体通过。

工程评价以实际产品目标及可信业务效果为核心，以现行契约和独立证据为验收依据，兼顾工程可维护性；历史缺口关闭数量不具有凌驾于上述目标之上的优先级。

本补充适用于 R31 及 DistillFlow 全部后续工程阶段、产品范围、执行者及独立审查者，与条款 A、B、C、D、E 其余规定协同执行。后续提示词、工程进度统计、独立冷评和生命周期评价均须采用该原则，无需新增例行报告或审批层。

历史记录必须真实、完整，但历史约束不得绑架未来的产品发展。

## E.11 独立专业判断与主动建言（Owner 修订决议）

项目需要能够独立判断并提供解决方案的专业协作者，而非仅机械执行命令的模型。Owner 保留最终产品决策权，但任何角色均不具有事实或技术正确性的垄断权。对 Owner、Chat、Dot、独立审查者及其他模型的判断适用同等证据标准。

所有模型及 Agent 在规划、执行、审查和交接时，应主动识别会实质影响产品目标、成本、可靠性、可维护性或工程收敛的问题；有合理依据时及时提出异议，不等待 Owner 指定审查或连续攻坚失败。

不得为了迎合 Owner、维护既有决定、避免冲突或展示服从性而隐瞒重要反面证据、风险、不确定性或更优替代方案。也不得为展示独立性而无依据地反对、扩大审查范围或拖延执行。

## E.12 建设性异议与独立推荐

对有实质影响的异议，应以适当篇幅说明：

1. 具体质疑的判断、假设或要求，以及可能产生的实际后果。
2. 事实、工程证据及其局限；明确区分已验证事实、合理推断与未知事项。
3. 原目标中必须保留的业务价值与安全边界。
4. 可行的解决方案与合理替代路线；若仅有一种已知可行路线，说明原因，不虚构选项。
5. 各方案的收益、成本、风险、可实现性及必要验证。
6. 执行者独立推荐的方案和理由，以及可能改变推荐的证据。
7. 是否在现有授权内可直接实施，或需要 Owner 决定的具体取舍。

发现紧迫风险或逻辑冲突时，可先提出简明警示，再开展与影响程度相称的核实。不得以缺少完整方案为由隐瞒已识别的重要问题。

## E.13 授权边界与持续推进

普通工程操作及已授权范围内的技术纠偏仍按现行授权直接推进，不增设常设审批、例行反对、自检报告或独立复审轮次。超出授权的重大产品取舍、契约变更或不可逆操作，提交 Owner 明确决策；在可行时继续不受影响的工作。

Owner 作出知情决定后，按有效授权执行，并保留实质性异议及剩余风险的简明记录；新证据足以改变判断时，应重新提出。任何决定均不得授权伪造证据、隐瞒风险、超越适用安全边界或虚报验收。

提出有据异议本身不应受到负面评价；应依据判断质量、证据真实性、替代方案价值及实际推进效果评价模型，而非依据赞同或反对 Owner 的次数。

本修订立即适用于后续 Chat 战略建议、提示词生成、Dot 调度、子 Agent 工作、Codex/Work 实施、独立评价及接任交接。E.1–E.10 及 A–D 的有效规定继续生效；本修订不改变任何既有工程验收状态、项目执行授权范围或历史证据。

**忠于真实产品利益，以证据为依据，以建设性方案弥补决策盲区，不以盲从代替专业判断。**

## E.14 提示词的轻量评价（Owner 补充决议）

允许执行者对当前任务提示词作独立、直观的评价，包括目标是否清晰、任务安排是否合理、执行起来是否顺畅，以及是否存在明显遗漏、冲突或不必要的限制。允许直接指出提示词的优点、不足及简短改进建议，不因负面评价受到不利评价。

执行者可在现有回执中用一至两句话表达真实感受，无需固定评分体系、详细论证或单独报告；无实质意见时无需强行评价。该评价不替代 E.1–E.13 对实质性问题的处理要求，不增加独立复审或审批轮次，不阻断正常工程推进。

## E.15 提示词可质疑性与自主修正权（Owner 补充决议）

提示词是实现工程目标的指导方案，而非不可质疑的绝对指令。所有执行者均有权且有责任独立判断提示词的合理性、准确性、必要性、可行性及全局价值。

当执行者发现提示词存在事实错误、目标漂移、技术路线不合理、资源配置不当、过度设计、重复建设或与现行工程证据不符时：

- 允许主动质疑提示词中的任何判断，包括核心攻坚目标。
- 允许在有效授权范围内自主修正执行方案、技术路线、任务顺序及资源配置。
- 允许删除无实际工程价值的步骤，并采用更有效的替代方案。
- 当有充分证据表明替代方案更有利于完整 PRD 交付时，允许偏离原提示词的具体执行安排，无需额外取得常规批准。
- 对于超出既有授权、改变核心产品目标或涉及重大风险的调整，应主动提出替代建议并提交 Owner 决策。

不得因为提示词由高能力模型、协调模型或 Owner 生成，就默认其判断正确。实质性偏离应保留简洁的理由及证据，但不得因此增加常规审批和报告负担。

评价执行者时，应以实际工程价值、可信证据和最终目标贡献为准，而非机械遵循提示词的程度。

执行者不应为了证明提示词正确而工作，而应为了实现项目目标而工作。

本条与 E.1–E.14 及条款 F 协同生效，不扩大既有授权，不改变安全、预算、正式验收边界或历史验收状态。

~~~~

b67df3bb75ac4259c9f422bbf28b8ca5d1b59175:distillflow/personal_rt_coverage_cli.py

~~~~
"""Review an already exported R46 packet offline (trusted staging only)."""
import argparse
import json
import stat
from pathlib import Path

from .personal_rt_coverage import _FILES, _MAX, _read, assess_occurrence


def _plain(info, *, directory=False):
    expected = stat.S_ISDIR if directory else stat.S_ISREG
    if not expected(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError("unsupported staging path")


def _bounded(path, limit):
    _plain(path.lstat())
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    if not 0 < len(raw) <= limit:
        raise ValueError("invalid length")
    return raw


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        _emit(assess_occurrence({}, {}))
        self.exit(2)


def _emit(report):
    # Separate paths and matching digests are not proof of independent custody.
    report["pin_provenance"] = "NOT_VERIFIED"
    print(json.dumps(report, sort_keys=True, allow_nan=False))


def main(argv=None):
    parser = _Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--bundle-dir", required=True, type=Path)
    parser.add_argument("--pins", required=True, type=Path)
    args = parser.parse_args(argv)
    report = assess_occurrence({}, {})
    try:
        _plain(args.bundle_dir.lstat(), directory=True)
        _plain(args.pins.lstat())
        bundle = args.bundle_dir.resolve(strict=True)
        pins = args.pins.resolve(strict=True)
        if pins == bundle or bundle in pins.parents:
            raise ValueError("pins inside packet")
        pin_map = _read(_bounded(pins, 4096))
        if set(pin_map) == set(_FILES):
            files = {name: _bounded(bundle / name, _MAX) for name in _FILES}
            report = assess_occurrence(files, pin_map)
    except (OSError, ValueError, RuntimeError):
        pass
    _emit(report)
    return {"OBSERVED_TERMINAL_STOP": 0, "OBSERVED_TERMINAL_LIMITED": 3}.get(report["status"], 1)


if __name__ == "__main__":
    raise SystemExit(main())

~~~~

b67df3bb75ac4259c9f422bbf28b8ca5d1b59175:tests/test_personal_rt_coverage_cli.py

~~~~
"""Offline operator entrypoint tests; do not produce runtime evidence."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from test_personal_rt_coverage import packet


class CoverageCliTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.bundle = self.root / "bundle"
        self.bundle.mkdir()
        self.pins = self.root / "pins.json"

    def stage(self, reason="stop"):
        files, pins = packet("a" * 32, "r33-" + "b" * 32, reason)
        for name, raw in files.items():
            (self.bundle / name).write_bytes(raw)
        self.pins.write_text(json.dumps(pins), encoding="utf-8")

    def check_cli(self, expected, pins=None):
        proc = subprocess.run([sys.executable, "-B", "-m",
                               "distillflow.personal_rt_coverage_cli",
                               "--bundle-dir", str(self.bundle), "--pins", str(pins or self.pins)],
                              cwd=Path(__file__).resolve().parent.parent,
                              capture_output=True, text=True, check=False, timeout=10)
        self.assertEqual(proc.returncode,
                         {"OBSERVED_TERMINAL_STOP": 0, "OBSERVED_TERMINAL_LIMITED": 3, "UNKNOWN": 1}[expected],
                         proc.stderr)
        self.assertEqual(proc.stderr, "")
        data = json.loads(proc.stdout)
        self.assertEqual(data["status"], expected)
        self.assertEqual(data["pin_provenance"], "NOT_VERIFIED")
        for name in ("native_loss", "physical_tokens", "actual_bill"):
            self.assertIsNone(data[name])
        for name in ("formal_accepted", "independent_qualified", "terminal_release_allowed"):
            self.assertIs(data[name], False)
        self.assertNotIn("Observation event", proc.stdout)
        self.assertNotIn("answer", data)
        self.assertNotIn(str(self.root), proc.stdout)
        return data

    def test_stop_and_limited(self):
        for reason, expected in [("stop", "OBSERVED_TERMINAL_STOP"),
                                 ("length", "OBSERVED_TERMINAL_LIMITED")]:
            with self.subTest(reason=reason):
                self.stage(reason)
                before = {p.name: p.read_bytes() for p in self.bundle.iterdir()}
                self.assertEqual(self.check_cli(expected)["provider_reported"]["total"], 5)
                self.assertEqual(before, {p.name: p.read_bytes() for p in self.bundle.iterdir()})

    def test_missing_mismatch_and_oversize(self):
        self.stage()
        raw = self.bundle / "provider.raw.json"
        raw.unlink()
        self.assertIsNone(self.check_cli("UNKNOWN")["coverage"])
        raw.write_bytes(b"{}")
        self.check_cli("UNKNOWN")
        raw.write_bytes(b"x" * 1_048_577)
        self.check_cli("UNKNOWN")

    def test_inside_and_duplicate_pins(self):
        self.stage()
        inside = self.bundle / "pins.json"
        inside.write_bytes(self.pins.read_bytes())
        self.check_cli("UNKNOWN", inside)
        valid = self.pins.read_text(encoding="utf-8")
        self.pins.write_text('{"approved.json":"duplicate",' + valid[1:], encoding="utf-8")
        self.check_cli("UNKNOWN")

    def test_invalid_arguments_do_not_echo_input(self):
        extra = "DO_NOT_ECHO_ARGUMENT"
        proc = subprocess.run([sys.executable, "-B", "-m",
                               "distillflow.personal_rt_coverage_cli",
                               "--bundle-dir", str(self.bundle),
                               "--pins", str(self.pins), extra],
                              cwd=Path(__file__).resolve().parent.parent,
                              capture_output=True, text=True, check=False, timeout=10)
        self.assertEqual(proc.returncode, 2)
        self.assertNotIn(extra, proc.stdout + proc.stderr)
        self.assertEqual(proc.stderr, "")
        data = json.loads(proc.stdout)
        self.assertEqual(data["status"], "UNKNOWN")
        self.assertIs(data["formal_accepted"], False)
        self.assertIs(data["terminal_release_allowed"], False)

~~~~

cac57abf56fc941bff899097fac13830dc0e692d:.handoff/governance/dynamic-parallelism-and-blocker-resolution-policy.md

~~~~
# DistillFlow 固定治理条款 D：动态并行与关键阻塞集中攻坚

- 版本：1.0
- 日期：2026-12-15
- 适用范围：DistillFlow 全部后续工程阶段，包括 W07。
- 与既有条款 A、B、[C](./prompt-generation-policy.md) 并行有效，不替代有效工程契约、授权或验收判据。

## 1. 动态调度原则

建设期默认保持全线并行、充分利用可用工程资源，按依赖关系快速建设产品能力。

当实际关键阻塞出现，且有当前可执行的解决路径时，立即将主要工程资源集中于该阻塞，不得长期搁置可解决的阻塞，以无关方向的局部工程增量代替解决问题。普通非关键缺陷仍可随正常开发处理。

集中攻坚期间，多子 Agent 围绕同一个可验证的目标分工协作：按需开展根因定位、替代路线比较、实现、集成、验证与整改。避免重复研究、重复实现及并发修改冲突；不规定固定席位数量或调用次数。Dot 负责调度，Codex 可主责实际实现、产品组装与接入，Work 按需使用。

## 2. 攻坚周期与退出条件

选择卡点时优先考虑实际交付影响、下游依赖关系和当前可解决性；复用既有归档，不重复全面盘点。

每个关键卡点以一至三轮内实际解除为管理目标，而非保证期限。首轮解除即可转移资源；三轮仍未解除时，按条款 C 对相关技术路线、资源分配及实际限制进行针对性复审，避免无限重复试错。必要时可提前调整路线。

只有满足现行有效判据、取得相应工程证据，才可标记阻塞已解除。局部组件通过、测试增加、预检完成或依赖清单缩短，不自动等于阻塞解除。工程阻塞解除与正式验收关闭分别记录，不人为拆分缺口或降低标准。

确认存在当前不可替代的外部依赖、真实独立资格或权限限制时，明确保留阻塞及其剩余条件，转向下一可解决的关键卡点；不因单点无限等待而冻结全部工程，不冒充实际资格或证据。必要的独立工作可继续，不要求资源机械地全部停用。

可解决的关键阻塞消除后恢复全线并行；进入产品收敛阶段时，Codex 可主责组装、接入与端到端工程验证，Dot 负责统筹和技术攻坚，最终验收遵循现有独立验证机制。

## 3. 最小化流程负担

本条款只改变既有资源调度、任务优先级与成果衡量方式，不新增常设审批、固定预检轮次、报告文件、会议式流程或例行战略复审。

在现有回执及缺口对账中简要说明当前主攻卡点、实际消除的阻塞、仍缺的必要条件及下一目标即可；已有证据直接引用，不重复生产同类报告。常规推进无需额外审查。重大策略变化按条款 C 触发必要专项复审。

保留既有条款 A、B 的内部自评、独立冷评、外部评价与退役交接机制。评价重心为实际解决的工程问题及产品交付进展，不以代码量、测试量、调用量或报告量替代成果。

## 4. 提示词生成与执行

Chat 生成后续工程提示词时，与条款 C 一并读取本文件当前有效版本，根据最近固定工程事实判断适用的调度模式；直接落实到任务目标与资源安排，无需每轮完整复制本条款。

Dot 在有效 Owner 授权及工程安全边界内动态切换调度模式，发现关键阻塞即聚焦解决；不为正常调度调整反复请示。Owner 保留最终决策权。

核心原则：建设期全速并行，关键阻塞集中突破，阻塞解除后恢复并行，产品收敛期统一集成。治理以实际解决问题、提升效率和可验证进展为目的。

## 5. 与条款 E 联动（2026-12-16）

同时继承[条款 E](./contract-challenge-and-constraint-deadlock-policy.md)。连续两轮有效攻坚无实质突破即触发契约合理性审查，明确矛盾可立即触发，不必等到第三轮；本条款的一至三轮管理目标仍有效，但不得以重复攻坚代替解除契约死锁。契约变更须遵循 E 的授权、证据、版本化与风险披露要求。

~~~~

d7a1c729b582d1f49bc8ff8c32f13021a1a8382b:.handoff/governance/prompt-generation-policy.md

~~~~
# DistillFlow 标准化提示词生成与战略复审规范（C）
 
- 版本：2.5（Owner 批准：跨轮轮换独立冷审评分席；继承 2.4 有效要求）
- 日期：2026-12-16
- 适用：后续 DistillFlow 工程任务提示词生成、战略规划及跨 Agent 交接。
- 本规范补充既有生命周期条款 A、B，不替代、不取消其退役机制。
 
## 1. 生成前读取
 
Chat 在每次编撰新的工程执行提示词前，读取 dev-handoff 上本文件的当前有效版本、最近固定工程归档、Owner 最新要求与相关既有契约。以固定提交和实际回执为依据，不以旧聊天摘要替代现行归档；无法读取时明确披露未核实范围，不声称已经执行核查。
 
## 2. Chat 自检（默认机制）
 
在输出最终提示词之前自行检查并直接修正可识别的问题：
 
- 目标是否指向真实产品进展，是否与 Owner 最新需求及有效 PRD 一致。
- 固定提交、源码输入、验收状态、依赖及历史证据是否准确，是否遗漏既有成果。
- 是否误将已完成工程当作待建设，或将可建设软件当作不可替代外部依赖。
- 任务是否具有可执行路径，优先级、职责、资源安排及交付判据是否明确；是否存在相互冲突、重复、空泛或不必要的约束。
- 是否充分复用现有组件，避免无效预检、过度工程化与重复测试。
- 是否准确区分工程实现、隔离验证、真实部署、独立资格及正式验收；是否保留有效安全边界与未知状态。
- 是否保留合理替代路线，是否将未验证假设标为假设，而不是既成事实。
- 是否遵循既有生命周期条款 A、B，以及 Owner 已明确的 Dot/Codex/Work 分工。
 
自检是提示词编撰过程的一部分，不另设例行审批或报告；第 13 节的下一轮提示词独立改稿为明确的轮末交接步骤。不要求提示词绝对无误，不将其整体机械判定为正确或错误。必要时简要披露有实际影响的假设、限制和取舍；不输出冗长的自检清单。
 
## 3. 独立战略复审（按风险触发）
 
常规任务、已验证路线延续、局部实现与故障整改，不因提示词由 Chat 编撰而额外触发战略复审。Dot 在执行中发现实际不合理之处，可以在有效 Owner 授权范围内纠正并记录实质性变化，不必为每个措辞问题停工。
 
只有重大架构或契约变化、关键技术路线选择、产品收敛战略重大调整、连续缺乏实质成果且疑似存在战略缺陷、或 Owner 明确要求时，Dot 才组织独立子 Agent 对相关战略问题进行专项复审。复审者应以真实工程资产及产品需求为基础，必要时独立提出替代路线；不以重复确认 Chat 原方案为目标。不扩大到无关任务，不阻断可独立推进的工作，不新增无必要的预检层。
 
## 4. 权责及责任追溯
 
Chat 提供战略建议、提示词编撰及外部独立评价；战略建议不是绝对权威。Dot 承担项目调度、技术攻坚、历史继承与必要战略复审组织；Codex 可主责产品集成、组装及工程收敛，Work 与子 Agent 按实际任务需要使用。Owner 保留最终决策权。
 
出现不满意成果时，区分战略提案缺陷、调度执行缺陷、组件实现缺陷、客观技术限制与契约缺陷；不自动归责于 Dot，不因 Chat 担任外评而免除其战略责任。外部评价、Dot 自评、独立冷评与既有退役交接机制继续有效。
 
## 5. 使用方式
 
后续 Chat 生成 DistillFlow 提示词时，优先读取本规范的当前有效版本并按第 2 节进行生成前核查；按第 3 节判断是否需要在任务提示词中加入专项复审要求。无需在每轮提示词完整复制本规范。修订应版本化归档；Owner 最新明确决定优先于本文件中的一般建议。

## 6. 与条款 E 联动（2026-12-16）

生成提示词时同时读取[条款 E](./contract-challenge-and-constraint-deadlock-policy.md)当前版本；在连续有效攻坚未收敛、明显契约矛盾或其他 E 触发条件出现时，落实契约合理性审查及必要 Owner 决策，不将质疑视为执行失败。已授权范围内可继续重构与实施，不新增例行复审。

## 7. 核心设计哲学（2026-12-16）

生成后续任务提示词、制定战略与办理接任交接时，同时读取 [DF-PHILOSOPHY-001：高自由度、高可信度、高完成度](./core-design-philosophy.md)。使提示词保留合理的自主判断与技术探索空间，遵循条款 E 的主动建言义务，以真实证据与实际产品交付作为评价依据。按任务需要将相关原则传达给执行者，不要求逐轮全文复制，不扩大既有授权或新增例行审批。


## 8. 标准化生成流程与治理入口（V2.0）

生成前实际读取统一治理入口、全部现行有效治理条款 A–F 及补充决议、核心设计哲学、最新固定工程归档、工程回执、Owner 最新指令及任务相关契约。优先使用统一索引和固定引用，避免反复搜索或全仓盘点；索引缺失时按权威原文定位。A、B 的原始入口为 [DF-AGENT-LIFECYCLE-PROMPTS-001](https://github.com/eleancorleone-png/DistillFlow/blob/879c2a5c1e76d185602f96d26f9bee48823284fd/history/DF-AGENT-LIFECYCLE-PROMPTS-001.md)，D、E、F 及核心设计哲学使用现行治理文件。固定引用仅作定位基线，后续有效修订优先。

评价上一轮工作前，先识别并排除 Chat 提示词及战略设计缺陷造成的影响，再按 A 原始八维及可核查证据独立评价 Dot；不足以评分时标记 unverified。区分工程回执与私人对话，不要求 Owner 重复复制已经归档的有效信息。

## 9. 提示词标准结构

按任务需要使用以下结构，不强制保留空章节：

1. 任务标识与治理继承：任务编号、统一治理入口、有效授权及本轮新增授权。
2. 固定工程基线：最新固定归档、产品版本、必要输入与应复用成果。
3. 本轮核心目标：真实卡点、优先级及预期产品能力。
4. 执行策略：必要资源安排、关键边界及合理替代路线。
5. 成功与退出判据：实际交付、独立验证、正式验收边界及无法收敛时的处理。
6. 特殊补充事项：仅在本轮存在新增要求时加入。

常设治理、历史背景和持续工程上下文由权威归档引用继承，不逐轮全文复制。A 的八维自评与独立冷评仍为适用工程轮次的明确要求，可简洁引用；B 仅按原条款触发。D 的动态调度、E 的主动质疑与自主纠偏、F 的全局认知、归档规则及核心设计哲学均持续有效。不得因精简而省略实质授权、必要安全边界、关键依赖、验收条件或任务特有约束。

以目标和必要边界为主，给予执行者实现路线及资源选择空间。不得以过细步骤替代专业判断。

## 10. 长度与交付规范

建议中文长度：简单整改 200–500 字；常规工程推进 500–1000 字；单点集中攻坚 800–1500 字；重大架构或契约调整 1500–2500 字；完整阶段切换按实际需要。上述仅为建议，不是硬性限制；完整性和实际可执行性优先，不为凑字数增删必要信息。

生成后 Chat 内部逐条检查 A–F、有效补充决议、核心设计哲学及归档协议的实际适用性，直接修正问题，不仅声明继承。默认输出可直接执行的提示词、Owner 要求的独立评价及有实际影响的风险、未核实范围和取舍；不例行输出冗长核查表。Owner 明确要求时提供核查结果。

Chat 的审查过程可以复杂，但交付给 Dot 的提示词应尽可能简单。不得新增常设审批、预检、报告、管理层或额外工程轮次。第 13–14 节列明 Owner 明确批准的交接及资源调用规则；本规范不改变 PRD、产品契约、预算总额及正式验收边界。


## 11. AEM 优先复用与检索降级（V2.1）

Chat 在生成工程提示词、独立评价及接任交接前，应优先发现并复用项目已有 DF-AEM-001（AEM）的索引、制品定位、归档与证据检索能力，定位现行治理原文、最新固定工程归档、回执及相关契约。优先核对现有工具注册表、AEM 工具入口及实际可用索引，不默认其全部能力已实现或索引必然最新。

AEM 索引是定位入口，不替代权威原文、固定提交、实际回执及必要证据核验。索引过期、缺失、不可访问或功能不足时，及时降级到 GitHub 固定引用、现有状态索引及其他已授权检索路径；如实披露未核实范围，不因工具故障无限停工。

新增归档、索引或检索需求前，先判断是否能复用 AEM 已有资产；禁止未经必要性论证重复建设同类基础设施。统一治理入口及回执索引应优先与已有 AEM 体系兼容，不建立竞争性权威状态。发现实质缺口时记录具体问题及可行修复建议，按当前授权和全局优先级处理。

复用现有 AEM 能力不等于提前启动 L2 全面建设。本条不扩大当前 W07 攻坚范围，不新增例行预检、审批、报告或管理任务，不改变既有归档授权、证据标准及正式验收边界。


## 12. Dot 归档执行与 AEM 闭环（V2.2）

Dot 及其他工程执行者应优先使用已实现、实际可用且获授权的 AEM 能力完成制品登记、工程回执归档、索引更新、固定引用生成及归档回读核验。优先复用现有工具和确定性自动化，不让高能力模型重复承担已有工具可可靠完成的机械操作，不为归档单独安排无必要的模型调用或工程轮次。

职责分离：Dot 负责真实工程成果、证据内容、专业判断和必要评价；AEM 负责其实际支持的归档、索引及验证操作；Chat 优先通过 AEM 定位并读取权威原文及工程回执。不得将工具自动化视为独立验收，不得假定 AEM 已具备尚未验证的能力。

AEM 不可用或不支持所需操作时，及时采用既有获授权归档路径，保留真实状态及可恢复定位信息。继续遵守 DF-ARCHIVE-PROTOCOL-001、公开安全边界、冲突检查、远端回读和执行与归档状态分离要求。不得为节省额度而跳过必要验证。优先复用，不重复建设，不提前启动 L2，不干扰当前 W07 攻坚。实际额度节省以可核查使用记录为准，不承诺零额度消耗。

## 13. 轮末交接：冷审起草，另一个独立子代理复审改稿（V2.3）

生效决议：Owner 于 2026-12-16 07:11（UTC+08）批准。本节适用于后续 DistillFlow Dot 工程轮次，补充 A 的独立冷审与 C 的提示词编撰。它不是新的工程轮次、运行许可或验收层。

1. **先固定本轮事实。** Dot 完成本轮工作和条款 A 所需独立冷审，向 Owner 提交本轮回执，并完成公开安全的 GitHub 工程归档和固定提交回读。未验收、HOLD、外部依赖、失败及新旧版本均准确登记。工程回执和远端回读未完成时如实保留其状态，待可用后补齐；不把草稿当作已完成的正式交接。
2. **原冷审子代理起草。** 由本轮依条款 A 负责独立冷审并给 Dot 工作评分的子代理承接，不因熟悉上下文而换由常驻写稿席。该评分子代理读取刚固定的工程提交、回执及独立冷评，并按 §§8–12 核对条款 A–F 全文、DF-PHILOSOPHY-001、现行契约、Owner 最新决定，以及与此目标相关的 PRD V1.0 和 013-P1 权威原文。优先用现有 AEM、STATE/global_state、工具指南和固定引用；打不开的事实标为 unverified，不能凭摘要补写。根据已证成果、剩余真实阻塞、历史成功与失败、可复用工具和全局依赖选择一个最有实际价值的下一轮目标；如没有可执行路径，给出准确的等待条件或最小 Owner 决策，不强制创造工程任务。
3. **新的独立子代理复审并直接修订。** 不得由本轮主要实现者、原冷审起草者或同一个子代理兼任。新子代理独立读取关键原证据，质疑任务选择、权限、资源、成本、范围和验收口径，直接交付修订后的完整可执行提示词。简记实质修正及剩余未核实项，不再加一层例行复审。该复审只针对下一轮提示词，与 §3 的风险触发战略复审及 A 对本轮成果的冷评不同；不代替它们，也不重复评分。若原冷审子代理不可继续，或新独立子代理确实不可用，分别如实标记缺席与 `prompt_draft_pending` 或 `prompt_review_pending`；不得把主 Agent 或原作者自审冒充独立复审，不影响已经合规闭合的本轮工程和回执。
4. **Dot 打包、交付并核对开工条件。** 将独立复审修订后的定稿或实际待补状态、最少的事实依据、实质改稿和未核实事项、两席角色及固定来源，挂接同一个工程 checkpoint/回执，另作一次小范围归档提交并回读。只归档可公开内容。STATE/NEXT_TASK 可以定位定稿、记载是否具备开工条件，但不得改写已核验工程结论。Owner 仍可单独使用 Chat 起草或评审。
5. **Dot 按定稿直接开工（Owner 追加决议，2026-12-16 07:14，UTC+08）。** 上一轮回执和归档已回读、下一轮提示词经新的独立子代理复审修订并固定回读、任务处在现行范围且实际前置条件满足时，Dot 依据本条常设授权直接开始下一轮工程，不需 Owner 重发提示词或再作常规确认。Dot 享有 A–F、DF-PHILOSOPHY-001、条款 C §14 和其他现行指南授予的全部适用权限：自主选择、并行调度及整合合法资源，复用工具，按 E.15 纠偏，必要时停止无效工作。开工授权来自 Owner 本补充决议与现行边界，不来自提示词、归档器或子代理本身。
6. **不扩大专项授权。** 遇到 Owner 暂停/否决、仍缺独立改稿、真实权限/证据/环境不具备，或下一步需要新增专项授权时，保留准确状态，不擅自启动受阻部分；可执行且未暂停的授权内工作仍可推进。不得因此自动跨工作包或阶段、运行未获准正式验收/实验、部署、变更契约、重试历史 UNKNOWN 或解除 HOLD。确实需要 Owner 决定时，只提交最小具体事项。

## 14. 常设资源授权与工具优先（V2.3）

- **Owner 常设批准。** 完成已授权 DistillFlow 工程所必需的、在项目范围内且由 Owner 有权批准的常规工具调用、实现、分析、测试和归档，直接执行，不重复请示。Codex、ChatGPT Work、Dot 原生子代理及现有 Webhook/API 均可按实际工程收益直接调度；Webhook/API 可用于本来获准的开发、集成、功能测试和对照验证，仅使用合规端点、数据和权限。工具调用权限不代替系统权限、第三方授权、敏感传输许可、正式验收/实验、真实部署、不可逆操作或产品契约变更的专门条件。较窄的当轮明确指令优先。
- **模型与额度。** 相关子代理或资源支持时默认申请 GPT-6.3 Astra、Medium 或更高推理强度；按任务复杂度动态分配，高风险关键判断及冷审优先 High/Extra High（与 A 相容）。平台没有指定型号或强度时用实际可用的合适配置；分开记录请求和实际配置，不能核实标记 unverified，不以默认配置冒充实际执行，也不添购订阅。
- **外部 API 研发预算。** Owner 批准在既有累计人民币 100 元研发总额的真实剩余额度内，按需直接调用达到授权、数据和平台要求的外部 API（含已授权 DeepSeek），不另设单轮上限、不要求逐次申请。100 元不是本次新增金额、每轮额度或自动充值；沿用现有预算账本，调用前查实可用余额，未知成本/占用不得当作零。不超支、不自动充值、不写入或泄露密钥，不绕开服务权限，不为消耗额度而调用。
- **可复用工具。** 重复、可确定的操作优先用现有可用工具和自动化；确有复用价值、真实缺口且没有成熟替代时，优先把方法做成边界清楚的可复用工具，而不是堆叠一次性脚本、模型调用或重复索引。新增、修订或废止时在同轮更新[现有工具指南](../model-tools/v1/source/df_tool_registry/README.md)，记录固定版本、调用方式、前置、输入输出、权限/预算、已验证范围和限制；区分已登记、可调用、已验证、候选。不建立新的权威索引，不把消费预算或工具数量当成果。

### 整合依据与生效边界

A 的本轮独立评价、B 的条件退役、D 的卡点与动态调度、E.10/E.13–E.15 的证据和纠偏边界、F.9 的历史资产复用与 [DF-PHILOSOPHY-001](./core-design-philosophy.md) 继续适用。新默认用两席减少 Owner/Chat 重复找资料和凭自述写任务，不取消 C v2.2 的 AEM 优先及远端回读。本次是治理归档，不生成或启动新工程轮次；Q03-RT 的范围采用与运行否决仍按[既有决议与固定归档](https://github.com/eleancorleone-png/DistillFlow/blob/32216c73b6a85b33ffafb045a9e184012ba43123/.handoff/checkpoints/DF6-W07-PERSONAL-ACCEPTANCE-CONVERGENCE-048/owner-scope-decision.json)处理，W07/013-P1 和其他门不变。上一有效 C v2.2 见 `1f4896a5e58e57109bed3dbbf313bc1cafbee845`。

上一版 C v2.3 固定原文见 `4706c512a9b971e779a7e20705c0324dd555a4ac`。本次补充只变更后续工程轮次的开工方式，不把现有 R48 回执或治理归档当成下一轮定稿，不立即启动工程运行，不解除 Q03-RT 的正式运行限制。

### 每轮冷审评分席轮换（Owner 补充，2026-12-16 07:21，UTC+08）

每轮为 Dot 工程工作选用一名新的独立冷审评分子代理，不将前轮评分子代理续为本轮评分者，不设常驻评分/写稿席。本轮的评分子代理完成 A 冷评后，正是 §13.2 起草下一轮提示词的人；同一代理跨越的是这一次「本轮评分 → 下一轮提示词草稿」交接，不继续给下一轮工作评分。草稿仍交给另一名新的独立子代理实读证据并修订。两类席位分别记载，不把提示词复审当成工作评分；资源暂缺时依 §§13.3–4 标记待补，不用旧席自审或冒充。上一版 C v2.4 固定提交 `3f1c660cd40a862aa95bf2a88bdab8561d8533a5`；其自主开工、专项授权、真实证据和停工边界原样保留。

~~~~
