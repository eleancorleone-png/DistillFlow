> DF-AEM 发布：覆盖 `5af2572a79a4122820cb2e4f00d1dfc9c419d688`；工具 `6f597877308498224ffb74e97264086f1e2ec2f5`。 [发布记录](https://github.com/eleancorleone-png/DistillFlow/commits/dev-handoff/.handoff/governance/prompt-workflow/aem-facts-meta.json) · [当前分支](https://github.com/eleancorleone-png/DistillFlow/tree/dev-handoff)。
> 静态包仅覆盖所示提交；核实更新与失败后再用于当前判断。

# DF-AEM-002 · 工程事实包

- 固定事实截面：[5af2572a79a4122820cb2e4f00d1dfc9c419d688](https://github.com/eleancorleone-png/DistillFlow/commit/5af2572a79a4122820cb2e4f00d1dfc9c419d688)
- 新鲜度：fixed_historical_or_explicit；增量：compared；阶段：independent_first
- 这是证据，不是建议或运行授权。用作当前材料前核对 dev-handoff 的 STATE/NEXT_TASK。

## 当前状态与相关回执

```json
{
  "task_id": "DF6-W14-OFFLINE-KIT-FIRST-PLAN-019",
  "status": "OFFLINE_KIT_CURRENT_CANDIDATE_FIRST_PLAN_VERIFIED",
  "formal_W07_acceptance_delta": 0,
  "scope": "rebuildable test kit only, same verified inner, synthetic first plan"
}
```

### 当前工程回执（归档自述）


```json
{
  "task_id": "DF6-W14-OFFLINE-KIT-FIRST-PLAN-019",
  "status": "OFFLINE_KIT_CURRENT_CANDIDATE_FIRST_PLAN_VERIFIED",
  "formal_W07_acceptance_delta": 0,
  "candidate": {
    "commit": "31ac838cacb3a1d3cde8ea256638b0f2bfaa145a"
  },
  "verification": {
    "run": 49944087609,
    "attempt": 1,
    "jobs": [
      153939266316,
      153939394316
    ],
    "linux_targeted_unit_pass": 4,
    "linux_native_windows_first_plan": "SKIPPED_LINUX",
    "linux_native_wrong_inner_or_installer_pre_python": true,
    "ordinary_windows_token": {
      "builtin_administrators_sid_present": false,
      "builtin_users_sid_present": true,
      "is_user_an_admin": false,
      "sid_matches_ephemeral_account": true,
      "token_elevation": 0
    },
    "windows_first_plan": {
      "approved_file_snapshots": 2,
      "bundle_sha256": "0acc774b09cd91b844831d462e654c6291c39eb47e70de82170bd5f019ce2ec4",
      "candidate_commit": "31ac838cacb3a1d3cde8ea256638b0f2bfaa145a",
      "diff_sha256": "9a89b29055a53d5dd1803fa551c55196c6ff760664c5cad9f76de4923b31420d",
      "distinct_operation_digest_values_verified": true,
      "first_plan_scope": "same_ordinary_kit_install_before_cleanup",
      "fixture_sha256": "8c380f59e141443652bd7a040eece19332337bb23b449e8c6e3b72639bda0483",
      "formal_acceptance": false,
      "intent_sha256": "64f8e60286bcbece52bbd1aa582d75639a14402f295c0a7ad4ed0f678c4936ee",
      "launcher_verbs_exercised": [
        "prepare",
        "preview",
        "fixture-plan"
      ],
      "manifest_sha256": "a348cd88a442a28dea37fede1ba7f5796225dedec76f08151357a3cf39d92d90",
      "native_file_receipt_sha256": {
        "half_context.py": "346b0fb319541abc3379c14d1a28a33c4aeea8fa536a2d7e60cce8459315d65c",
        "logic.py": "af67a607ba9cda40f3a460a222d6464c61dad1229fb6b4d5a9c534f3b7bbfa7e"
      },
      "negative_cases": [
        "missing_dependency_path",
        "missing_dependency_approval",
        "single_snapshot_as_pair",
        "wrong_preview_pin",
        "changed_preview_with_new_pins"
      ],
      "no_observed_transactions_or_source_writes": true,
      "one_required_dependency_occurrence": true,
      "only_prepare_stage_created_observed_file_audit_records": true,
      "owner_machine": "not_run",
      "package_label": "distillflow-personal-cloud@0.16.0",
      "preview_sha256": "b5b0f6f0c5ba3f6d62b82f7af8c75029ae7e6aefd071926ff0b7e548ef10d7f5",
      "primary_only_target": true,
      "release": false,
      "request_sha256": "665b42f7e738b947a50642559392987c5602a23efafb5b9704246656f1d70fcb",
      "status": "INSTALLED_W14_OFFLINE_KIT_FIRST_PLAN_PASS"
    },
    "windows_native_wrong_inner_or_installer_pre_python": true,
    "cleanup": [],
    "inner_full_regression_reference": 49942230076,
    "inner_full_regression_not_rerun_on_kit": true,
    "earlier_runs": [
      {
        "run": 49943741843,
        "result": "Linux KeyError package_id; Windows skipped"
      },
      {
        "run": 49943850594,
        "result": "Linux kit passed; Windows wrapper OFFLINE_INSTALL_KIT_FAILED; malformed PowerShell identified by fixed source review, log did not show parse exception"
      }
    ]
  },
  "work": {
    "scope": "existing four-file 011 install kit rebound to fixed verified 018; ordinary Windows first fixed public two-snapshot plan only",
    "old_011_inner": "56064c07f3c3b056b1347db2f7d0988b3a58d03f @0.9.0",
    "actual_reuse": [
      "011 exact builder/installer/offline native gate and ordinary Windows credentialed kit",
      "018 inner archive exactly unchanged (including public 016 plan)",
      "existing doctor source manifest verification",
      "first native 016 argv using exact FILE + catalogue + R36 + isolated fixed plan, never executing plan"
    ]
  }
}
```
- [DF-AEM-002-R1](https://github.com/eleancorleone-png/DistillFlow/blob/5af2572a79a4122820cb2e4f00d1dfc9c419d688/.handoff/checkpoints/DF-AEM-002-R1/integration-receipt.json) · IMPLEMENTATION_AND_FIXED_EVIDENCE_VERIFIED_PHONE_PUBLICATION_PENDING_AT_THIS_CUT (delta_receipt)
- [DF-AEM-002-R2](https://github.com/eleancorleone-png/DistillFlow/blob/5af2572a79a4122820cb2e4f00d1dfc9c419d688/.handoff/checkpoints/DF-AEM-002-R2/integration-receipt.json) · IMPLEMENTED_AND_INDEPENDENTLY_VERIFIED_AT_FIXED_SOURCE_PHONE_PUBLICATION_PENDING_AT_THIS_CUT (delta_receipt)
- [DF-AEM-002](https://github.com/eleancorleone-png/DistillFlow/blob/5af2572a79a4122820cb2e4f00d1dfc9c419d688/.handoff/checkpoints/DF-AEM-002/integration-receipt.json) · INTEGRATED_FIXED_READBACK_VERIFIED (delta_receipt)
- [DF6-PERSONAL-CLOUD-INSTALLABLE-001](https://github.com/eleancorleone-png/DistillFlow/blob/5af2572a79a4122820cb2e4f00d1dfc9c419d688/.handoff/checkpoints/DF6-PERSONAL-CLOUD-INSTALLABLE-001/integration-receipt.json) · 见原文 (delta_receipt)
- [DF6-V1-CLOUD-EDIT-TRANSACTION-003](https://github.com/eleancorleone-png/DistillFlow/blob/5af2572a79a4122820cb2e4f00d1dfc9c419d688/.handoff/checkpoints/DF6-V1-CLOUD-EDIT-TRANSACTION-003/integration-receipt.json) · CLOUD_INSTALLED_SYNTHETIC_EDIT_TRANSACTION_VERIFIED_NOT_FORMAL (delta_receipt)
- [DF6-W07-PERSONAL-PROTECTED-INTEGRATION-057](https://github.com/eleancorleone-png/DistillFlow/blob/5af2572a79a4122820cb2e4f00d1dfc9c419d688/.handoff/checkpoints/DF6-W07-PERSONAL-PROTECTED-INTEGRATION-057/integration-receipt.json) · SDK_OPT_IN_PROTECTED_PATH_LAB_VERIFIED_NATIVE_ADMISSION_HOLD (delta_receipt)
- [DF6-W07-V1-CLOUD-INTEGRATION-002](https://github.com/eleancorleone-png/DistillFlow/blob/5af2572a79a4122820cb2e4f00d1dfc9c419d688/.handoff/checkpoints/DF6-W07-V1-CLOUD-INTEGRATION-002/integration-receipt.json) · CLOUD_INSTALLABLE_INTEGRATED_PREVIEW_VERIFIED_NOT_FORMAL_V1 (delta_receipt)

## 工程评价依据（回执摘录）

以下为固定截面内的归档自述，非本次独立复验或授权。缺项未核实，不按零推算。历史回执按当时范围解读，不覆盖后续合法决议；同轮不同回执分列。
- current · 5af2572a79a4122820cb2e4f00d1dfc9c419d688:.handoff/checkpoints/DF6-W14-OFFLINE-KIT-FIRST-PLAN-019/integration-receipt.json · SHA-256 7af231758b41d2ab0ef55f00f73e74ef9219ea7360532bfa3246936e977f5fb1 · archive_report_not_independent_verification

## 待对账（发布覆盖不等于完成对账）

- [DF-AEM-002](https://github.com/eleancorleone-png/DistillFlow/blob/5af2572a79a4122820cb2e4f00d1dfc9c419d688/.handoff/checkpoints/DF-AEM-002/integration-receipt.json) · SHA-256 5cebb3c8e23356de0d60e57d3586dd3718a1faadb898a4a1decda07ff44218b8
- [DF-AEM-002-R1](https://github.com/eleancorleone-png/DistillFlow/blob/5af2572a79a4122820cb2e4f00d1dfc9c419d688/.handoff/checkpoints/DF-AEM-002-R1/integration-receipt.json) · SHA-256 9c2da6acbaf966f163da2e5b27d0efbd695b09bfa42bdd8c1cb966349a3a7098
- [DF-AEM-002-R2](https://github.com/eleancorleone-png/DistillFlow/blob/5af2572a79a4122820cb2e4f00d1dfc9c419d688/.handoff/checkpoints/DF-AEM-002-R2/integration-receipt.json) · SHA-256 44de88a638aa0dff8e83e3ac82d3cd634a3061a58a612ff1334f15202f577a06
- [DF-AEM-002-R2.1](https://github.com/eleancorleone-png/DistillFlow/blob/5af2572a79a4122820cb2e4f00d1dfc9c419d688/.handoff/checkpoints/DF-AEM-002-R2.1/integration-receipt.json) · SHA-256 549c9c8f3c6687428f16c81fcf9bfee2f7b9a41ba4ef9da235adbe7e722cc839
- [DF6-PERSONAL-CLOUD-INSTALLABLE-001](https://github.com/eleancorleone-png/DistillFlow/blob/5af2572a79a4122820cb2e4f00d1dfc9c419d688/.handoff/checkpoints/DF6-PERSONAL-CLOUD-INSTALLABLE-001/integration-receipt.json) · SHA-256 ebb94d9e056b347ee97edd5f548ff6b9140c5eb6ae8f68b02b182c2e5630573c
- [DF6-V1-CLOUD-EDIT-TRANSACTION-003](https://github.com/eleancorleone-png/DistillFlow/blob/5af2572a79a4122820cb2e4f00d1dfc9c419d688/.handoff/checkpoints/DF6-V1-CLOUD-EDIT-TRANSACTION-003/integration-receipt.json) · SHA-256 ba5eb94d6e455a552ce802dcbb3358b568f1f33585bd725eeb2bb9ae58912cf7
- [DF6-W07-PERSONAL-PROTECTED-INTEGRATION-057](https://github.com/eleancorleone-png/DistillFlow/blob/5af2572a79a4122820cb2e4f00d1dfc9c419d688/.handoff/checkpoints/DF6-W07-PERSONAL-PROTECTED-INTEGRATION-057/integration-receipt.json) · SHA-256 46a931398addfe12512dd3add55e58ca0fbdf6ea29f0184389a909ae0077821a
- [DF6-W07-V1-CLOUD-INTEGRATION-002](https://github.com/eleancorleone-png/DistillFlow/blob/5af2572a79a4122820cb2e4f00d1dfc9c419d688/.handoff/checkpoints/DF6-W07-V1-CLOUD-INTEGRATION-002/integration-receipt.json) · SHA-256 6d53774fbf15ced8dd7bce7213916bdad70d5867b04a46bd5530ab3075b770b6

## 增量（最多展示二十条；JSON 保留采集结果）

- modified: `.handoff/NEXT_TASK.json`
- modified: `.handoff/STATE.json`
- added: `.handoff/checkpoints/DF6-W14-OFFLINE-KIT-FIRST-PLAN-019/README.md`
- added: `.handoff/checkpoints/DF6-W14-OFFLINE-KIT-FIRST-PLAN-019/continuation-receipt.json`
- added: `.handoff/checkpoints/DF6-W14-OFFLINE-KIT-FIRST-PLAN-019/execution-prompt.md`
- added: `.handoff/checkpoints/DF6-W14-OFFLINE-KIT-FIRST-PLAN-019/independent-review.md`
- added: `.handoff/checkpoints/DF6-W14-OFFLINE-KIT-FIRST-PLAN-019/integration-receipt.json`
- added: `.handoff/checkpoints/DF6-W14-OFFLINE-KIT-FIRST-PLAN-019/next-execution-prompt.md`
- added: `.handoff/checkpoints/DF6-W14-OFFLINE-KIT-FIRST-PLAN-019/test-logs.md`
- modified: `.handoff/governance/prompt-workflow/aem-facts-meta.json`
- modified: `.handoff/governance/prompt-workflow/aem-facts.json`
- modified: `.handoff/governance/prompt-workflow/aem-facts.md`

## 工程候选

- [31ac838c](https://github.com/eleancorleone-png/DistillFlow/commit/31ac838cacb3a1d3cde8ea256638b0f2bfaa145a) · product · object_verified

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

- [.handoff/AGENTS.md](https://github.com/eleancorleone-png/DistillFlow/blob/5af2572a79a4122820cb2e4f00d1dfc9c419d688/.handoff/AGENTS.md) · 5af2572a · fetched
- [.handoff/NEXT_TASK.json](https://github.com/eleancorleone-png/DistillFlow/blob/5af2572a79a4122820cb2e4f00d1dfc9c419d688/.handoff/NEXT_TASK.json) · 5af2572a · fetched
- [.handoff/STATE.json](https://github.com/eleancorleone-png/DistillFlow/blob/5af2572a79a4122820cb2e4f00d1dfc9c419d688/.handoff/STATE.json) · 5af2572a · fetched
- [.handoff/checkpoints/DF6-W14-OFFLINE-KIT-FIRST-PLAN-019/integration-receipt.json](https://github.com/eleancorleone-png/DistillFlow/blob/5af2572a79a4122820cb2e4f00d1dfc9c419d688/.handoff/checkpoints/DF6-W14-OFFLINE-KIT-FIRST-PLAN-019/integration-receipt.json) · 5af2572a · fetched

手机阅读版展示 4/30 条来源。完整来源与哈希见统一入口发布的机器包或本工具 JSON 输出。

## 受影响的判断

