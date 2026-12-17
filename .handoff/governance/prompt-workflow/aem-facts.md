> DF-AEM 发布：覆盖 `f06b28d5c2034281afde7e6d5464025992b7b2c2`；工具 `6f597877308498224ffb74e97264086f1e2ec2f5`。 [发布记录](https://github.com/eleancorleone-png/DistillFlow/commits/dev-handoff/.handoff/governance/prompt-workflow/aem-facts-meta.json) · [当前分支](https://github.com/eleancorleone-png/DistillFlow/tree/dev-handoff)。
> 静态包仅覆盖所示提交；核实更新与失败后再用于当前判断。

# DF-AEM-002 · 工程事实包

- 固定事实截面：[f06b28d5c2034281afde7e6d5464025992b7b2c2](https://github.com/eleancorleone-png/DistillFlow/commit/f06b28d5c2034281afde7e6d5464025992b7b2c2)
- 新鲜度：fixed_historical_or_explicit；增量：compared；阶段：independent_first
- 这是证据，不是建议或运行授权。用作当前材料前核对 dev-handoff 的 STATE/NEXT_TASK。

## 当前状态与相关回执

```json
{
  "task_id": "DF6-W07-EXPLICIT-PREVIEW-DEPENDENCY-014",
  "status": "INSTALLED_EXPLICIT_READ_ONLY_DEPENDENCY_VERIFIED",
  "formal_W07_acceptance_delta": 0,
  "scope": "Explicitly and independently approved read-only dependency inside the installed offline preview only"
}
```

### 当前工程回执（归档自述）


```json
{
  "task_id": "DF6-W07-EXPLICIT-PREVIEW-DEPENDENCY-014",
  "status": "INSTALLED_EXPLICIT_READ_ONLY_DEPENDENCY_VERIFIED",
  "formal_W07_acceptance_delta": 0,
  "candidate": {
    "commit": "536db49b3dc45b8e5ac69e1e45e690ee47be344a",
    "branch": "work/w07-explicit-preview-dependency-014"
  },
  "verification": {
    "run": 49936783406,
    "attempt": 1,
    "jobs": [
      153914223775,
      153914224098,
      153914224393,
      153914391409
    ],
    "windows_pass": 504,
    "linux_actual_pass": 360,
    "linux_platform_skip": 144,
    "linux_native_file_preview": "not_exercised",
    "ordinary_windows_token": {
      "builtin_administrators_sid_present": false,
      "builtin_users_sid_present": true,
      "is_user_an_admin": false,
      "sid_matches_ephemeral_account": true,
      "token_elevation": 0
    },
    "installed_dependency": {
      "both_full_ranges_present": true,
      "durable_cross_time_file_identity_proven": false,
      "faulted_final_spec_absent_no_replay": true,
      "formal_acceptance": false,
      "legacy_single_source_unchanged": true,
      "native_task_statuses_by_primary_and_dependency": {
        "before_final_publication": [
          "DELIVERED",
          "DELIVERED"
        ],
        "before_second_delivery": [
          "DELIVERED",
          "UNKNOWN"
        ],
        "valid_pair": [
          "DELIVERED",
          "DELIVERED"
        ],
        "wrong_second_sha": [
          "DELIVERED",
          "HOLD"
        ]
      },
      "ordinary_windows_token_proof": "OUTER_INSTALL_HARNESS",
      "owner_machine": "not_run",
      "preflight_refusals_without_workspace": [
        "missing_confirmation",
        "missing_dependency_pin",
        "repeated_dependency",
        "invalid_dependency_length",
        "wrong_dependency_length",
        "missing_dependency_path",
        "same_path",
        "case_alias",
        "same_digest",
        "same_logical_label",
        "hardlinked_dependency",
        "reparse_ancestor"
      ],
      "primary_only_target": true,
      "request_sha256": "f457d80a02ad8948940d28c81dfa7d90b8e82619b67af09ab9f8333ed54de59c",
      "side_effect_entrypoint_calls_in_direct_preview": 0,
      "source_bytes_unchanged": true,
      "status": "INSTALLED_W07_EXPLICIT_PREVIEW_DEPENDENCY_PASS"
    },
    "cleanup": []
  },
  "work": {
    "base": "91c3b1017f9256b9198d5dd51dc6a945819394e7",
    "scope": "one separately approved dependency in offline preview only",
    "changed_product_paths": [
      "distillflow/personal_prepare_cli.py",
      "preview/launch.py",
      "preview/QUICKSTART.md"
    ],
    "actual_reuse": [
      {
        "asset": "R31 FilePersonal.initialize, approve_new, deliver and recovery receipts"
      },
      {
        "asset": "R32 LocalContext and ordered manifest_sha256"
      },
      {
        "asset": "R36 CodeEdit.prepare(required=…)"
      }
    ],
    "fixed_differential": "R32 bound ordered rows; JSON wire sorted keys. Align writer before pinning; no weakening, old single-file equivalent.",
    "earlier_runs": [
      {
        "run": 49936364216,
        "job": 153912917460,
        "result": "Windows installed dependency failed, initial harness suppressed category"
      },
      {
        "run": 49936578272,
        "job": 153913689411,
        "result": "Windows native ordinary install prepared and retained two receipts, exact installed preview failed"
      }
    ]
  }
}
```
- [DF-AEM-002-R1](https://github.com/eleancorleone-png/DistillFlow/blob/f06b28d5c2034281afde7e6d5464025992b7b2c2/.handoff/checkpoints/DF-AEM-002-R1/integration-receipt.json) · IMPLEMENTATION_AND_FIXED_EVIDENCE_VERIFIED_PHONE_PUBLICATION_PENDING_AT_THIS_CUT (delta_receipt)
- [DF-AEM-002-R2](https://github.com/eleancorleone-png/DistillFlow/blob/f06b28d5c2034281afde7e6d5464025992b7b2c2/.handoff/checkpoints/DF-AEM-002-R2/integration-receipt.json) · IMPLEMENTED_AND_INDEPENDENTLY_VERIFIED_AT_FIXED_SOURCE_PHONE_PUBLICATION_PENDING_AT_THIS_CUT (delta_receipt)
- [DF-AEM-002](https://github.com/eleancorleone-png/DistillFlow/blob/f06b28d5c2034281afde7e6d5464025992b7b2c2/.handoff/checkpoints/DF-AEM-002/integration-receipt.json) · INTEGRATED_FIXED_READBACK_VERIFIED (delta_receipt)
- [DF6-PERSONAL-CLOUD-INSTALLABLE-001](https://github.com/eleancorleone-png/DistillFlow/blob/f06b28d5c2034281afde7e6d5464025992b7b2c2/.handoff/checkpoints/DF6-PERSONAL-CLOUD-INSTALLABLE-001/integration-receipt.json) · 见原文 (delta_receipt)
- [DF6-V1-CLOUD-EDIT-TRANSACTION-003](https://github.com/eleancorleone-png/DistillFlow/blob/f06b28d5c2034281afde7e6d5464025992b7b2c2/.handoff/checkpoints/DF6-V1-CLOUD-EDIT-TRANSACTION-003/integration-receipt.json) · CLOUD_INSTALLED_SYNTHETIC_EDIT_TRANSACTION_VERIFIED_NOT_FORMAL (delta_receipt)
- [DF6-W07-PERSONAL-PROTECTED-INTEGRATION-057](https://github.com/eleancorleone-png/DistillFlow/blob/f06b28d5c2034281afde7e6d5464025992b7b2c2/.handoff/checkpoints/DF6-W07-PERSONAL-PROTECTED-INTEGRATION-057/integration-receipt.json) · SDK_OPT_IN_PROTECTED_PATH_LAB_VERIFIED_NATIVE_ADMISSION_HOLD (delta_receipt)
- [DF6-W07-V1-CLOUD-INTEGRATION-002](https://github.com/eleancorleone-png/DistillFlow/blob/f06b28d5c2034281afde7e6d5464025992b7b2c2/.handoff/checkpoints/DF6-W07-V1-CLOUD-INTEGRATION-002/integration-receipt.json) · CLOUD_INSTALLABLE_INTEGRATED_PREVIEW_VERIFIED_NOT_FORMAL_V1 (delta_receipt)

## 工程评价依据（回执摘录）

以下为固定截面内的归档自述，非本次独立复验或授权。缺项未核实，不按零推算。历史回执按当时范围解读，不覆盖后续合法决议；同轮不同回执分列。
- current · f06b28d5c2034281afde7e6d5464025992b7b2c2:.handoff/checkpoints/DF6-W07-EXPLICIT-PREVIEW-DEPENDENCY-014/integration-receipt.json · SHA-256 1393290b6754b4fe3ebe6c28165d2155eec387daf270d9a9e81dd1d168db9f81 · archive_report_not_independent_verification

## 待对账（发布覆盖不等于完成对账）

- [DF-AEM-002](https://github.com/eleancorleone-png/DistillFlow/blob/f06b28d5c2034281afde7e6d5464025992b7b2c2/.handoff/checkpoints/DF-AEM-002/integration-receipt.json) · SHA-256 5cebb3c8e23356de0d60e57d3586dd3718a1faadb898a4a1decda07ff44218b8
- [DF-AEM-002-R1](https://github.com/eleancorleone-png/DistillFlow/blob/f06b28d5c2034281afde7e6d5464025992b7b2c2/.handoff/checkpoints/DF-AEM-002-R1/integration-receipt.json) · SHA-256 9c2da6acbaf966f163da2e5b27d0efbd695b09bfa42bdd8c1cb966349a3a7098
- [DF-AEM-002-R2](https://github.com/eleancorleone-png/DistillFlow/blob/f06b28d5c2034281afde7e6d5464025992b7b2c2/.handoff/checkpoints/DF-AEM-002-R2/integration-receipt.json) · SHA-256 44de88a638aa0dff8e83e3ac82d3cd634a3061a58a612ff1334f15202f577a06
- [DF-AEM-002-R2.1](https://github.com/eleancorleone-png/DistillFlow/blob/f06b28d5c2034281afde7e6d5464025992b7b2c2/.handoff/checkpoints/DF-AEM-002-R2.1/integration-receipt.json) · SHA-256 549c9c8f3c6687428f16c81fcf9bfee2f7b9a41ba4ef9da235adbe7e722cc839
- [DF6-PERSONAL-CLOUD-INSTALLABLE-001](https://github.com/eleancorleone-png/DistillFlow/blob/f06b28d5c2034281afde7e6d5464025992b7b2c2/.handoff/checkpoints/DF6-PERSONAL-CLOUD-INSTALLABLE-001/integration-receipt.json) · SHA-256 ebb94d9e056b347ee97edd5f548ff6b9140c5eb6ae8f68b02b182c2e5630573c
- [DF6-V1-CLOUD-EDIT-TRANSACTION-003](https://github.com/eleancorleone-png/DistillFlow/blob/f06b28d5c2034281afde7e6d5464025992b7b2c2/.handoff/checkpoints/DF6-V1-CLOUD-EDIT-TRANSACTION-003/integration-receipt.json) · SHA-256 ba5eb94d6e455a552ce802dcbb3358b568f1f33585bd725eeb2bb9ae58912cf7
- [DF6-W07-PERSONAL-PROTECTED-INTEGRATION-057](https://github.com/eleancorleone-png/DistillFlow/blob/f06b28d5c2034281afde7e6d5464025992b7b2c2/.handoff/checkpoints/DF6-W07-PERSONAL-PROTECTED-INTEGRATION-057/integration-receipt.json) · SHA-256 46a931398addfe12512dd3add55e58ca0fbdf6ea29f0184389a909ae0077821a
- [DF6-W07-V1-CLOUD-INTEGRATION-002](https://github.com/eleancorleone-png/DistillFlow/blob/f06b28d5c2034281afde7e6d5464025992b7b2c2/.handoff/checkpoints/DF6-W07-V1-CLOUD-INTEGRATION-002/integration-receipt.json) · SHA-256 6d53774fbf15ced8dd7bce7213916bdad70d5867b04a46bd5530ab3075b770b6

## 增量（最多展示二十条；JSON 保留采集结果）

- modified: `.handoff/NEXT_TASK.json`
- modified: `.handoff/STATE.json`
- added: `.handoff/checkpoints/DF6-W07-EXPLICIT-PREVIEW-DEPENDENCY-014/README.md`
- added: `.handoff/checkpoints/DF6-W07-EXPLICIT-PREVIEW-DEPENDENCY-014/execution-prompt.md`
- added: `.handoff/checkpoints/DF6-W07-EXPLICIT-PREVIEW-DEPENDENCY-014/independent-review.md`
- added: `.handoff/checkpoints/DF6-W07-EXPLICIT-PREVIEW-DEPENDENCY-014/integration-receipt.json`
- added: `.handoff/checkpoints/DF6-W07-EXPLICIT-PREVIEW-DEPENDENCY-014/next-execution-prompt.md`
- added: `.handoff/checkpoints/DF6-W07-EXPLICIT-PREVIEW-DEPENDENCY-014/test-logs.md`
- modified: `.handoff/governance/prompt-workflow/aem-facts-meta.json`
- modified: `.handoff/governance/prompt-workflow/aem-facts.json`
- modified: `.handoff/governance/prompt-workflow/aem-facts.md`

## 工程候选

- [536db49b](https://github.com/eleancorleone-png/DistillFlow/commit/536db49b3dc45b8e5ac69e1e45e690ee47be344a) · product · object_verified

## 治理引用核验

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
  "conflicts": [],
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

- [.handoff/AGENTS.md](https://github.com/eleancorleone-png/DistillFlow/blob/f06b28d5c2034281afde7e6d5464025992b7b2c2/.handoff/AGENTS.md) · f06b28d5 · fetched
- [.handoff/NEXT_TASK.json](https://github.com/eleancorleone-png/DistillFlow/blob/f06b28d5c2034281afde7e6d5464025992b7b2c2/.handoff/NEXT_TASK.json) · f06b28d5 · fetched
- [.handoff/STATE.json](https://github.com/eleancorleone-png/DistillFlow/blob/f06b28d5c2034281afde7e6d5464025992b7b2c2/.handoff/STATE.json) · f06b28d5 · fetched
- [.handoff/checkpoints/DF6-W07-EXPLICIT-PREVIEW-DEPENDENCY-014/integration-receipt.json](https://github.com/eleancorleone-png/DistillFlow/blob/f06b28d5c2034281afde7e6d5464025992b7b2c2/.handoff/checkpoints/DF6-W07-EXPLICIT-PREVIEW-DEPENDENCY-014/integration-receipt.json) · f06b28d5 · fetched

手机阅读版展示 4/30 条来源。完整来源与哈希见统一入口发布的机器包或本工具 JSON 输出。

## 受影响的判断

