> DF-AEM 发布：覆盖 `81dd2c81c7ebf76e8913ab5cb0eacd1806b44d9d`；工具 `6f597877308498224ffb74e97264086f1e2ec2f5`。 [发布记录](https://github.com/eleancorleone-png/DistillFlow/commits/dev-handoff/.handoff/governance/prompt-workflow/aem-facts-meta.json) · [当前分支](https://github.com/eleancorleone-png/DistillFlow/tree/dev-handoff)。
> 静态包仅覆盖所示提交；核实更新与失败后再用于当前判断。

# DF-AEM-002 · 工程事实包

- 固定事实截面：[81dd2c81c7ebf76e8913ab5cb0eacd1806b44d9d](https://github.com/eleancorleone-png/DistillFlow/commit/81dd2c81c7ebf76e8913ab5cb0eacd1806b44d9d)
- 新鲜度：fixed_historical_or_explicit；增量：compared；阶段：independent_first
- 这是证据，不是建议或运行授权。用作当前材料前核对 dev-handoff 的 STATE/NEXT_TASK。

## 当前状态与相关回执

```json
{
  "task_id": "DF6-W06-INSTALLED-EDIT-INTENT-CLARIFICATION-021",
  "status": "INSTALLED_W06_EDIT_INTENT_CLARIFICATION_VERIFIED",
  "formal_W07_acceptance_delta": 0,
  "scope": "strict installed Windows original-task W06 clarification prior to FILE at prepare and preview only"
}
```

### 当前工程回执（归档自述）


```json
{
  "task_id": "DF6-W06-INSTALLED-EDIT-INTENT-CLARIFICATION-021",
  "status": "INSTALLED_W06_EDIT_INTENT_CLARIFICATION_VERIFIED",
  "formal_W07_acceptance_delta": 0,
  "candidate": {
    "commit": "ae8fa1f5bcb623718e623f31e23ec93d4f8494ed",
    "branch": "work/w06-installed-edit-intent-clarification-021"
  },
  "verification": {
    "run": 49947757290,
    "jobs": [
      153951644096,
      153951644533,
      153951644577,
      153952137194
    ],
    "attempt": 1,
    "windows_pass": 533,
    "linux_actual_pass": 389,
    "linux_platform_skip": 144,
    "linux_nonroot": true,
    "ordinary_windows_token": {
      "builtin_administrators_sid_present": false,
      "builtin_users_sid_present": true,
      "is_user_an_admin": false,
      "sid_matches_ephemeral_account": true,
      "token_elevation": 0
    },
    "cleanup": [],
    "real_installed_ab": {
      "baseline_installed_conflict_prepare_and_preview": "PASSED_BEFORE_CORRECTION",
      "bundle_sha256": "17c51dfcb6bd76291864d230357ca716c9740480530730b39b668bac36f32999",
      "candidate_commit": "ae8fa1f5bcb623718e623f31e23ec93d4f8494ed",
      "effect_boundary_calls_for_clarification": 0,
      "fixed_old_catalogue_preview_pin": "88538680fcc68ac6feadd1ca0e4b4325111d2b6e1e5af263e96a5b7dc24c18c9",
      "formal_acceptance": false,
      "historical_bundle_sha256": "9b5b0ee8e1cc7cba914e5c8edcf87f84569b59019f9652fcde386cf4f9f1517d",
      "historical_commit": "1ab554a65ecdcaccf7cabbeba8e517db70160df2",
      "multi_byte_and_overflow_cases": [
        "ambiguous_utf8_crlf",
        "literal_reversed_repeated",
        "truncated_nine_issues"
      ],
      "native_file_receipt_sha256": {
        "helper.py": "c4a3677f136af0b5b7bb279476b4a2bdb1454ec3dfe6dcb38db042785c5b281c",
        "main.py": "e2bdcc8cceffd65c6ac9b9ff795fb6c476484e61bf747f4289c0824c4efd6554"
      },
      "new_corrected_flow_prepares_and_previews": true,
      "new_prepare_folder_absent": true,
      "new_preview_neither_created_nor_overwritten": true,
      "old_preview_remained_byte_identical": true,
      "ordinary_identity": "OUTER_HARNESS",
      "owner_machine": "not_run",
      "precondition_denials_before_clarification": true,
      "provider_dispatch": false,
      "release": false,
      "scope": "PUBLIC_SYNTHETIC_WINDOWS_ONLY",
      "shared_old_native_spec": true,
      "status": "INSTALLED_W06_EDIT_INTENT_CLARIFICATION_PASS",
      "unchanged_compatible_preview_sha256": {
        "bom_preserved_opaque": "106690bd0cfb4854d92ae889e424dce62e6553d002096bb45eda7f20a637911d",
        "clear_structured_pair": "823fb0fdd77b803c85b833240971a7ccbf16f966a033887ce59c233b352d0af9",
        "mixed_unknown_opaque": "fe9cb2b8bae5a11ae24011501e0208bafa04748ec1fb8f168cd8e489fde2fde6",
        "plain_chinese": "e6bc4777a65431cc7f5e33368e8df99d375ca77252c356696fac1ec62fb07769"
      }
    },
    "windows_native_comparison_exercised_linux": false,
    "no_system_telemetry_claim": true
  },
  "work": {
    "base": "1ab554a65ecdcaccf7cabbeba8e517db70160df2",
    "scope": "existing installed Windows prepare and preview only; strict W06 rule, not general task classifier",
    "actual_reuse": [
      "W06 Source.capture and render_intent(auto), byte-equal direct and original offsets",
      "R32 manifest and existing declared catalogue shape before preview outcome",
      "existing R36 static target/required checks",
      "untouched CodeEdit API and history reconcile/UNKNOWN",
      "actual old exact digest-verified ordinary 0.17.0 installation"
    ],
    "unchanged": [
      "send",
      "reconcile",
      "CodeEdit direct API",
      "016 fixed fixture equality and approvals",
      "plain/mixed text bytes"
    ]
  }
}
```
- [DF-AEM-002-R1](https://github.com/eleancorleone-png/DistillFlow/blob/81dd2c81c7ebf76e8913ab5cb0eacd1806b44d9d/.handoff/checkpoints/DF-AEM-002-R1/integration-receipt.json) · IMPLEMENTATION_AND_FIXED_EVIDENCE_VERIFIED_PHONE_PUBLICATION_PENDING_AT_THIS_CUT (delta_receipt)
- [DF-AEM-002-R2](https://github.com/eleancorleone-png/DistillFlow/blob/81dd2c81c7ebf76e8913ab5cb0eacd1806b44d9d/.handoff/checkpoints/DF-AEM-002-R2/integration-receipt.json) · IMPLEMENTED_AND_INDEPENDENTLY_VERIFIED_AT_FIXED_SOURCE_PHONE_PUBLICATION_PENDING_AT_THIS_CUT (delta_receipt)
- [DF-AEM-002](https://github.com/eleancorleone-png/DistillFlow/blob/81dd2c81c7ebf76e8913ab5cb0eacd1806b44d9d/.handoff/checkpoints/DF-AEM-002/integration-receipt.json) · INTEGRATED_FIXED_READBACK_VERIFIED (delta_receipt)
- [DF6-PERSONAL-CLOUD-INSTALLABLE-001](https://github.com/eleancorleone-png/DistillFlow/blob/81dd2c81c7ebf76e8913ab5cb0eacd1806b44d9d/.handoff/checkpoints/DF6-PERSONAL-CLOUD-INSTALLABLE-001/integration-receipt.json) · 见原文 (delta_receipt)
- [DF6-V1-CLOUD-EDIT-TRANSACTION-003](https://github.com/eleancorleone-png/DistillFlow/blob/81dd2c81c7ebf76e8913ab5cb0eacd1806b44d9d/.handoff/checkpoints/DF6-V1-CLOUD-EDIT-TRANSACTION-003/integration-receipt.json) · CLOUD_INSTALLED_SYNTHETIC_EDIT_TRANSACTION_VERIFIED_NOT_FORMAL (delta_receipt)
- [DF6-W07-PERSONAL-PROTECTED-INTEGRATION-057](https://github.com/eleancorleone-png/DistillFlow/blob/81dd2c81c7ebf76e8913ab5cb0eacd1806b44d9d/.handoff/checkpoints/DF6-W07-PERSONAL-PROTECTED-INTEGRATION-057/integration-receipt.json) · SDK_OPT_IN_PROTECTED_PATH_LAB_VERIFIED_NATIVE_ADMISSION_HOLD (delta_receipt)
- [DF6-W07-V1-CLOUD-INTEGRATION-002](https://github.com/eleancorleone-png/DistillFlow/blob/81dd2c81c7ebf76e8913ab5cb0eacd1806b44d9d/.handoff/checkpoints/DF6-W07-V1-CLOUD-INTEGRATION-002/integration-receipt.json) · CLOUD_INSTALLABLE_INTEGRATED_PREVIEW_VERIFIED_NOT_FORMAL_V1 (delta_receipt)

## 工程评价依据（回执摘录）

以下为固定截面内的归档自述，非本次独立复验或授权。缺项未核实，不按零推算。历史回执按当时范围解读，不覆盖后续合法决议；同轮不同回执分列。
- current · 81dd2c81c7ebf76e8913ab5cb0eacd1806b44d9d:.handoff/checkpoints/DF6-W06-INSTALLED-EDIT-INTENT-CLARIFICATION-021/integration-receipt.json · SHA-256 dcce11b3219e7aaaf1a6f49c1ad66701020516106705bbb9c4e27895f1a2ba67 · archive_report_not_independent_verification

## 待对账（发布覆盖不等于完成对账）

- [DF-AEM-002](https://github.com/eleancorleone-png/DistillFlow/blob/81dd2c81c7ebf76e8913ab5cb0eacd1806b44d9d/.handoff/checkpoints/DF-AEM-002/integration-receipt.json) · SHA-256 5cebb3c8e23356de0d60e57d3586dd3718a1faadb898a4a1decda07ff44218b8
- [DF-AEM-002-R1](https://github.com/eleancorleone-png/DistillFlow/blob/81dd2c81c7ebf76e8913ab5cb0eacd1806b44d9d/.handoff/checkpoints/DF-AEM-002-R1/integration-receipt.json) · SHA-256 9c2da6acbaf966f163da2e5b27d0efbd695b09bfa42bdd8c1cb966349a3a7098
- [DF-AEM-002-R2](https://github.com/eleancorleone-png/DistillFlow/blob/81dd2c81c7ebf76e8913ab5cb0eacd1806b44d9d/.handoff/checkpoints/DF-AEM-002-R2/integration-receipt.json) · SHA-256 44de88a638aa0dff8e83e3ac82d3cd634a3061a58a612ff1334f15202f577a06
- [DF-AEM-002-R2.1](https://github.com/eleancorleone-png/DistillFlow/blob/81dd2c81c7ebf76e8913ab5cb0eacd1806b44d9d/.handoff/checkpoints/DF-AEM-002-R2.1/integration-receipt.json) · SHA-256 549c9c8f3c6687428f16c81fcf9bfee2f7b9a41ba4ef9da235adbe7e722cc839
- [DF6-PERSONAL-CLOUD-INSTALLABLE-001](https://github.com/eleancorleone-png/DistillFlow/blob/81dd2c81c7ebf76e8913ab5cb0eacd1806b44d9d/.handoff/checkpoints/DF6-PERSONAL-CLOUD-INSTALLABLE-001/integration-receipt.json) · SHA-256 ebb94d9e056b347ee97edd5f548ff6b9140c5eb6ae8f68b02b182c2e5630573c
- [DF6-V1-CLOUD-EDIT-TRANSACTION-003](https://github.com/eleancorleone-png/DistillFlow/blob/81dd2c81c7ebf76e8913ab5cb0eacd1806b44d9d/.handoff/checkpoints/DF6-V1-CLOUD-EDIT-TRANSACTION-003/integration-receipt.json) · SHA-256 ba5eb94d6e455a552ce802dcbb3358b568f1f33585bd725eeb2bb9ae58912cf7
- [DF6-W07-PERSONAL-PROTECTED-INTEGRATION-057](https://github.com/eleancorleone-png/DistillFlow/blob/81dd2c81c7ebf76e8913ab5cb0eacd1806b44d9d/.handoff/checkpoints/DF6-W07-PERSONAL-PROTECTED-INTEGRATION-057/integration-receipt.json) · SHA-256 46a931398addfe12512dd3add55e58ca0fbdf6ea29f0184389a909ae0077821a
- [DF6-W07-V1-CLOUD-INTEGRATION-002](https://github.com/eleancorleone-png/DistillFlow/blob/81dd2c81c7ebf76e8913ab5cb0eacd1806b44d9d/.handoff/checkpoints/DF6-W07-V1-CLOUD-INTEGRATION-002/integration-receipt.json) · SHA-256 6d53774fbf15ced8dd7bce7213916bdad70d5867b04a46bd5530ab3075b770b6

## 增量（最多展示二十条；JSON 保留采集结果）

- modified: `.handoff/NEXT_TASK.json`
- modified: `.handoff/STATE.json`
- added: `.handoff/checkpoints/DF6-W06-INSTALLED-EDIT-INTENT-CLARIFICATION-021/README.md`
- added: `.handoff/checkpoints/DF6-W06-INSTALLED-EDIT-INTENT-CLARIFICATION-021/continuation-receipt.json`
- added: `.handoff/checkpoints/DF6-W06-INSTALLED-EDIT-INTENT-CLARIFICATION-021/execution-prompt.md`
- added: `.handoff/checkpoints/DF6-W06-INSTALLED-EDIT-INTENT-CLARIFICATION-021/independent-review.md`
- added: `.handoff/checkpoints/DF6-W06-INSTALLED-EDIT-INTENT-CLARIFICATION-021/integration-receipt.json`
- added: `.handoff/checkpoints/DF6-W06-INSTALLED-EDIT-INTENT-CLARIFICATION-021/next-execution-prompt.md`
- added: `.handoff/checkpoints/DF6-W06-INSTALLED-EDIT-INTENT-CLARIFICATION-021/test-logs.md`
- modified: `.handoff/governance/prompt-workflow/aem-facts-meta.json`
- modified: `.handoff/governance/prompt-workflow/aem-facts.json`
- modified: `.handoff/governance/prompt-workflow/aem-facts.md`

## 工程候选

- [ae8fa1f5](https://github.com/eleancorleone-png/DistillFlow/commit/ae8fa1f5bcb623718e623f31e23ec93d4f8494ed) · product · object_verified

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

- [.handoff/AGENTS.md](https://github.com/eleancorleone-png/DistillFlow/blob/81dd2c81c7ebf76e8913ab5cb0eacd1806b44d9d/.handoff/AGENTS.md) · 81dd2c81 · fetched
- [.handoff/NEXT_TASK.json](https://github.com/eleancorleone-png/DistillFlow/blob/81dd2c81c7ebf76e8913ab5cb0eacd1806b44d9d/.handoff/NEXT_TASK.json) · 81dd2c81 · fetched
- [.handoff/STATE.json](https://github.com/eleancorleone-png/DistillFlow/blob/81dd2c81c7ebf76e8913ab5cb0eacd1806b44d9d/.handoff/STATE.json) · 81dd2c81 · fetched
- [.handoff/checkpoints/DF6-W06-INSTALLED-EDIT-INTENT-CLARIFICATION-021/integration-receipt.json](https://github.com/eleancorleone-png/DistillFlow/blob/81dd2c81c7ebf76e8913ab5cb0eacd1806b44d9d/.handoff/checkpoints/DF6-W06-INSTALLED-EDIT-INTENT-CLARIFICATION-021/integration-receipt.json) · 81dd2c81 · fetched

手机阅读版展示 4/30 条来源。完整来源与哈希见统一入口发布的机器包或本工具 JSON 输出。

## 受影响的判断

