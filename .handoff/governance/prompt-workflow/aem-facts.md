> DF-AEM 发布：覆盖 `2211648df26d94d3b46e5ac6ca80cf9bd8bd384f`；工具 `c14ea1ed8cebe2d919561dc40175fb1e02953086`。 [发布记录](https://github.com/eleancorleone-png/DistillFlow/commits/dev-handoff/.handoff/governance/prompt-workflow/aem-facts-meta.json) · [当前分支](https://github.com/eleancorleone-png/DistillFlow/tree/dev-handoff)。
> 静态包仅覆盖所示提交；核实更新与失败后再用于当前判断。

# DF-AEM-002 · 工程事实包

- 固定事实截面：[2211648df26d94d3b46e5ac6ca80cf9bd8bd384f](https://github.com/eleancorleone-png/DistillFlow/commit/2211648df26d94d3b46e5ac6ca80cf9bd8bd384f)
- 新鲜度：fixed_historical_or_explicit；增量：compared；阶段：independent_first
- 这是证据，不是建议或运行授权。用作当前材料前核对 dev-handoff 的 STATE/NEXT_TASK。

## 当前状态与相关回执

```json
{
  "task_id": "DF6-W14-ORDINARY-WINDOWS-FIXED-OFFLINE-KIT-156",
  "status": "HOLD_CHECKOUT_ACL_WITH_WINDOWS_ORDINARY_KIT_CASES_VERIFIED",
  "formal_acceptance_delta": 0
}
```

### 当前工程回执（归档自述）


```json
{
  "task_id": "DF6-W14-ORDINARY-WINDOWS-FIXED-OFFLINE-KIT-156",
  "status": "HOLD_CHECKOUT_ACL_WITH_WINDOWS_ORDINARY_KIT_CASES_VERIFIED",
  "formal_acceptance_delta": 0,
  "verification": {
    "candidate": "b87727d9a832859e130a7c1701dcc7ded5d5b67f",
    "run_id": 50892886374,
    "job_id": 157093393716,
    "attempt": 1,
    "case": {
      "active_after_cleanup": 0,
      "init_status": "WORKSPACE_READY",
      "inner_sha256": "c899fde598dcc5609d60ea62f9f678e90ed095da08be097f3aa9f86ab3761982",
      "install_status": "FILES_INSTALLED_NOT_EXECUTED",
      "installer_sha256": "792a3b7ab82e3d42f7c81b57c2a135f55a38cd9f21c55b578aee0a7122cace32",
      "members": 4,
      "native_job_total": 7,
      "natural_active_zero": true,
      "ordinary_sid": true,
      "outer_sha256": "04543f78ac650a00dc8056acf060e04cee19711e6d60bbc3e7e9ee41a2eb07d2",
      "status": "PASS_FIXED_KIT_ORDINARY_WINDOWS_OBSERVED",
      "verify_scope": "PINNED_PACKAGE_TREE_AT_CHECK_TIME",
      "verify_status": "INSTALLED_TREE_MATCH",
      "worker_exit": 0,
      "wrong_pin": {
        "reason": "VERIFY_INSTALLED_ARCHIVE",
        "status": "HOLD"
      },
      "wrong_pin_exit": 2,
      "wrong_pin_no_write": true
    },
    "cleanup": {
      "schema": "DF153-CLEANUP-1",
      "overall": "HOLD",
      "resources": {
        "direct_process": {
          "status": "VERIFIED",
          "reason": "READBACK_CONFIRMED"
        },
        "process_handle": {
          "status": "VERIFIED",
          "reason": "DISPOSE_COMPLETED"
        },
        "checkout_acl": {
          "status": "HOLD",
          "reason": "RESTORE_MISMATCH"
        },
        "profile": {
          "status": "VERIFIED",
          "reason": "READBACK_CONFIRMED"
        },
        "local_account": {
          "status": "VERIFIED",
          "reason": "READBACK_CONFIRMED"
        },
        "fixture_root": {
          "status": "VERIFIED",
          "reason": "READBACK_CONFIRMED"
        },
        "password_buffer": {
          "status": "VERIFIED",
          "reason": "READBACK_CONFIRMED"
        },
        "credential_handle": {
          "status": "VERIFIED",
          "reason": "DISPOSE_COMPLETED"
        },
        "runner_identity_handle": {
          "status": "VERIFIED",
          "reason": "DISPOSE_COMPLETED"
        }
      }
    },
    "transport_removed": true,
    "exit": 1,
    "final": "HOLD_CHECKOUT_ACL_RESTORE_MISMATCH",
    "failure_cause": "UNKNOWN"
  }
}
```
- [DF-AEM-002-R1](https://github.com/eleancorleone-png/DistillFlow/blob/2211648df26d94d3b46e5ac6ca80cf9bd8bd384f/.handoff/checkpoints/DF-AEM-002-R1/integration-receipt.json) · IMPLEMENTATION_AND_FIXED_EVIDENCE_VERIFIED_PHONE_PUBLICATION_PENDING_AT_THIS_CUT (delta_receipt)
- [DF-AEM-002-R2](https://github.com/eleancorleone-png/DistillFlow/blob/2211648df26d94d3b46e5ac6ca80cf9bd8bd384f/.handoff/checkpoints/DF-AEM-002-R2/integration-receipt.json) · IMPLEMENTED_AND_INDEPENDENTLY_VERIFIED_AT_FIXED_SOURCE_PHONE_PUBLICATION_PENDING_AT_THIS_CUT (delta_receipt)
- [DF-AEM-002](https://github.com/eleancorleone-png/DistillFlow/blob/2211648df26d94d3b46e5ac6ca80cf9bd8bd384f/.handoff/checkpoints/DF-AEM-002/integration-receipt.json) · INTEGRATED_FIXED_READBACK_VERIFIED (delta_receipt)
- [DF6-PERSONAL-CLOUD-INSTALLABLE-001](https://github.com/eleancorleone-png/DistillFlow/blob/2211648df26d94d3b46e5ac6ca80cf9bd8bd384f/.handoff/checkpoints/DF6-PERSONAL-CLOUD-INSTALLABLE-001/integration-receipt.json) · 见原文 (delta_receipt)
- [DF6-V1-CLOUD-EDIT-TRANSACTION-003](https://github.com/eleancorleone-png/DistillFlow/blob/2211648df26d94d3b46e5ac6ca80cf9bd8bd384f/.handoff/checkpoints/DF6-V1-CLOUD-EDIT-TRANSACTION-003/integration-receipt.json) · CLOUD_INSTALLED_SYNTHETIC_EDIT_TRANSACTION_VERIFIED_NOT_FORMAL (delta_receipt)
- [DF6-V1-DUAL-CLOUD-REUSE-133](https://github.com/eleancorleone-png/DistillFlow/blob/2211648df26d94d3b46e5ac6ca80cf9bd8bd384f/.handoff/checkpoints/DF6-V1-DUAL-CLOUD-REUSE-133/integration-receipt.json) · HOLD_NATIVE_COMPONENT_INCREMENT_ONLY (delta_receipt)
- [DF6-W06-W10-INSTALLED-REFERENCE-REQUEST-DRYRUN-052](https://github.com/eleancorleone-png/DistillFlow/blob/2211648df26d94d3b46e5ac6ca80cf9bd8bd384f/.handoff/checkpoints/DF6-W06-W10-INSTALLED-REFERENCE-REQUEST-DRYRUN-052/integration-receipt.json) · INSTALLED_FIXED_NATIVE_UNSENT_REFERENCE_REQUEST_VERIFIED (delta_receipt)
- [DF6-W07-PERSONAL-PROTECTED-INTEGRATION-057](https://github.com/eleancorleone-png/DistillFlow/blob/2211648df26d94d3b46e5ac6ca80cf9bd8bd384f/.handoff/checkpoints/DF6-W07-PERSONAL-PROTECTED-INTEGRATION-057/integration-receipt.json) · SDK_OPT_IN_PROTECTED_PATH_LAB_VERIFIED_NATIVE_ADMISSION_HOLD (delta_receipt)
- [DF6-W07-V1-CLOUD-INTEGRATION-002](https://github.com/eleancorleone-png/DistillFlow/blob/2211648df26d94d3b46e5ac6ca80cf9bd8bd384f/.handoff/checkpoints/DF6-W07-V1-CLOUD-INTEGRATION-002/integration-receipt.json) · CLOUD_INSTALLABLE_INTEGRATED_PREVIEW_VERIFIED_NOT_FORMAL_V1 (delta_receipt)
- [DF6-W09-CORRECTED-ONE-SYNTHETIC-MODEL-HANDOFF-116](https://github.com/eleancorleone-png/DistillFlow/blob/2211648df26d94d3b46e5ac6ca80cf9bd8bd384f/.handoff/checkpoints/DF6-W09-CORRECTED-ONE-SYNTHETIC-MODEL-HANDOFF-116/integration-receipt.json) · PASS_BOUNDED_ONE_SHOT_NATIVE_MODEL_RESEARCH (delta_receipt)
- [DF6-W09-HOST-SELECTION-CONFIG-WITNESS-129](https://github.com/eleancorleone-png/DistillFlow/blob/2211648df26d94d3b46e5ac6ca80cf9bd8bd384f/.handoff/checkpoints/DF6-W09-HOST-SELECTION-CONFIG-WITNESS-129/integration-receipt.json) · PASS_BOUNDED_HOSTED_MCPB_OPERATOR_SELECTION_CONFIGURATION (delta_receipt)

## 工程评价依据（回执摘录）

以下为固定截面内的归档自述，非本次独立复验或授权。缺项未核实，不按零推算。历史回执按当时范围解读，不覆盖后续合法决议；同轮不同回执分列。
- current · 2211648df26d94d3b46e5ac6ca80cf9bd8bd384f:.handoff/checkpoints/DF6-W14-ORDINARY-WINDOWS-FIXED-OFFLINE-KIT-156/integration-receipt.json · SHA-256 c6ff1ed5009a02ffa33264793afb420bcc5be6ba0ab243de8a59c927df49ce79 · archive_report_not_independent_verification

## 待对账（发布覆盖不等于完成对账）

- [DF-AEM-002](https://github.com/eleancorleone-png/DistillFlow/blob/2211648df26d94d3b46e5ac6ca80cf9bd8bd384f/.handoff/checkpoints/DF-AEM-002/integration-receipt.json) · SHA-256 5cebb3c8e23356de0d60e57d3586dd3718a1faadb898a4a1decda07ff44218b8
- [DF-AEM-002-R1](https://github.com/eleancorleone-png/DistillFlow/blob/2211648df26d94d3b46e5ac6ca80cf9bd8bd384f/.handoff/checkpoints/DF-AEM-002-R1/integration-receipt.json) · SHA-256 9c2da6acbaf966f163da2e5b27d0efbd695b09bfa42bdd8c1cb966349a3a7098
- [DF-AEM-002-R2](https://github.com/eleancorleone-png/DistillFlow/blob/2211648df26d94d3b46e5ac6ca80cf9bd8bd384f/.handoff/checkpoints/DF-AEM-002-R2/integration-receipt.json) · SHA-256 44de88a638aa0dff8e83e3ac82d3cd634a3061a58a612ff1334f15202f577a06
- [DF-AEM-002-R2.1](https://github.com/eleancorleone-png/DistillFlow/blob/2211648df26d94d3b46e5ac6ca80cf9bd8bd384f/.handoff/checkpoints/DF-AEM-002-R2.1/integration-receipt.json) · SHA-256 549c9c8f3c6687428f16c81fcf9bfee2f7b9a41ba4ef9da235adbe7e722cc839
- [DF6-PERSONAL-CLOUD-INSTALLABLE-001](https://github.com/eleancorleone-png/DistillFlow/blob/2211648df26d94d3b46e5ac6ca80cf9bd8bd384f/.handoff/checkpoints/DF6-PERSONAL-CLOUD-INSTALLABLE-001/integration-receipt.json) · SHA-256 ebb94d9e056b347ee97edd5f548ff6b9140c5eb6ae8f68b02b182c2e5630573c
- [DF6-V1-CLOUD-EDIT-TRANSACTION-003](https://github.com/eleancorleone-png/DistillFlow/blob/2211648df26d94d3b46e5ac6ca80cf9bd8bd384f/.handoff/checkpoints/DF6-V1-CLOUD-EDIT-TRANSACTION-003/integration-receipt.json) · SHA-256 ba5eb94d6e455a552ce802dcbb3358b568f1f33585bd725eeb2bb9ae58912cf7
- [DF6-V1-DUAL-CLOUD-REUSE-133](https://github.com/eleancorleone-png/DistillFlow/blob/2211648df26d94d3b46e5ac6ca80cf9bd8bd384f/.handoff/checkpoints/DF6-V1-DUAL-CLOUD-REUSE-133/integration-receipt.json) · SHA-256 d6f1323cec8aa19bf46c9198c67ae2a9400e7a4c81e59ea081c56a3a8557abbc
- [DF6-W06-W10-INSTALLED-REFERENCE-REQUEST-DRYRUN-052](https://github.com/eleancorleone-png/DistillFlow/blob/2211648df26d94d3b46e5ac6ca80cf9bd8bd384f/.handoff/checkpoints/DF6-W06-W10-INSTALLED-REFERENCE-REQUEST-DRYRUN-052/integration-receipt.json) · SHA-256 b3e0a1a5ce16e284667ced581e4d32ba8da33fdd06c689e97f3594c107b68f80
- [DF6-W07-PERSONAL-PROTECTED-INTEGRATION-057](https://github.com/eleancorleone-png/DistillFlow/blob/2211648df26d94d3b46e5ac6ca80cf9bd8bd384f/.handoff/checkpoints/DF6-W07-PERSONAL-PROTECTED-INTEGRATION-057/integration-receipt.json) · SHA-256 46a931398addfe12512dd3add55e58ca0fbdf6ea29f0184389a909ae0077821a
- [DF6-W07-V1-CLOUD-INTEGRATION-002](https://github.com/eleancorleone-png/DistillFlow/blob/2211648df26d94d3b46e5ac6ca80cf9bd8bd384f/.handoff/checkpoints/DF6-W07-V1-CLOUD-INTEGRATION-002/integration-receipt.json) · SHA-256 6d53774fbf15ced8dd7bce7213916bdad70d5867b04a46bd5530ab3075b770b6
- [DF6-W09-CORRECTED-ONE-SYNTHETIC-MODEL-HANDOFF-116](https://github.com/eleancorleone-png/DistillFlow/blob/2211648df26d94d3b46e5ac6ca80cf9bd8bd384f/.handoff/checkpoints/DF6-W09-CORRECTED-ONE-SYNTHETIC-MODEL-HANDOFF-116/integration-receipt.json) · SHA-256 02156511328336598563a07b18ba19a690aea6117b6e56cd217f4a065061b8d0
- [DF6-W09-HOST-SELECTION-CONFIG-WITNESS-129](https://github.com/eleancorleone-png/DistillFlow/blob/2211648df26d94d3b46e5ac6ca80cf9bd8bd384f/.handoff/checkpoints/DF6-W09-HOST-SELECTION-CONFIG-WITNESS-129/integration-receipt.json) · SHA-256 56aa93c872503aa4cc35ac017c7b723755f9a63d9a6334e88ae862702210a618
- [DF6-W09-LOCAL-HOST-ISOLATION-WITNESS-134](https://github.com/eleancorleone-png/DistillFlow/blob/2211648df26d94d3b46e5ac6ca80cf9bd8bd384f/.handoff/checkpoints/DF6-W09-LOCAL-HOST-ISOLATION-WITNESS-134/integration-receipt.json) · SHA-256 ce5768b172e8faa1de0b460914d05049c1fbec4727287c8601cc4892c7072475
- [DF6-W09-ONE-SYNTHETIC-MODEL-HANDOFF-114](https://github.com/eleancorleone-png/DistillFlow/blob/2211648df26d94d3b46e5ac6ca80cf9bd8bd384f/.handoff/checkpoints/DF6-W09-ONE-SYNTHETIC-MODEL-HANDOFF-114/integration-receipt.json) · SHA-256 3d7de915ac65d7c5ddee8cd62bf51277970f8f0b4f0f031e5ead45fee316680c
- [DF6-W09-W11-HOSTED-CUSTODY-ADMISSION-143](https://github.com/eleancorleone-png/DistillFlow/blob/2211648df26d94d3b46e5ac6ca80cf9bd8bd384f/.handoff/checkpoints/DF6-W09-W11-HOSTED-CUSTODY-ADMISSION-143/integration-receipt.json) · SHA-256 dd80c0d710f25b5daf4af5f4faa134aef17a316ac4a0b86dc7ae380ecb2bdfae
- [DF6-W11-LOCAL-FIRST-BYTE-CUSTODY-136](https://github.com/eleancorleone-png/DistillFlow/blob/2211648df26d94d3b46e5ac6ca80cf9bd8bd384f/.handoff/checkpoints/DF6-W11-LOCAL-FIRST-BYTE-CUSTODY-136/integration-receipt.json) · SHA-256 42149269ccd4e4c6b4db47377bd45b8124d67621af1b38229f0343aec9ad360c
- [DF6-W11-LOCAL-OCCURRENCE-OBSERVATION-WITNESS-131](https://github.com/eleancorleone-png/DistillFlow/blob/2211648df26d94d3b46e5ac6ca80cf9bd8bd384f/.handoff/checkpoints/DF6-W11-LOCAL-OCCURRENCE-OBSERVATION-WITNESS-131/integration-receipt.json) · SHA-256 a58bf6416ff5c6df62eef6a766f180f10cf49cab7eb19cca5829318c58a7183a
- [DF6-W13-INSTALLED-VERIFIED-OUTCOME-SHADOW-COMPARISON-040](https://github.com/eleancorleone-png/DistillFlow/blob/2211648df26d94d3b46e5ac6ca80cf9bd8bd384f/.handoff/checkpoints/DF6-W13-INSTALLED-VERIFIED-OUTCOME-SHADOW-COMPARISON-040/integration-receipt.json) · SHA-256 d440ad7e6096dbb7e988269bbc0e90b51583aa5ae01c31b7422470b9b1e538f2
- [DF6-W14-NONPUBLISHING-KIT-PIN-REGRESSION-115](https://github.com/eleancorleone-png/DistillFlow/blob/2211648df26d94d3b46e5ac6ca80cf9bd8bd384f/.handoff/checkpoints/DF6-W14-NONPUBLISHING-KIT-PIN-REGRESSION-115/integration-receipt.json) · SHA-256 f0fbbea7adb6d789a6a1d3e5bd5d55f7e6553b0077287c4a4df99abf923a0ace
- [DF6-W14-REAL-SYNTHETIC-LIFECYCLE-PREP-130](https://github.com/eleancorleone-png/DistillFlow/blob/2211648df26d94d3b46e5ac6ca80cf9bd8bd384f/.handoff/checkpoints/DF6-W14-REAL-SYNTHETIC-LIFECYCLE-PREP-130/integration-receipt.json) · SHA-256 2ad8e0ea267c0b6c390e56a28e0bd3b94550ef9b22bfb957fb2e04a0400ed2eb

## 增量（最多展示二十条；JSON 保留采集结果）

- modified: `.handoff/NEXT_TASK.json`
- modified: `.handoff/STATE.json`
- added: `.handoff/checkpoints/DF6-W14-ORDINARY-WINDOWS-FIXED-OFFLINE-KIT-156/README.md`
- added: `.handoff/checkpoints/DF6-W14-ORDINARY-WINDOWS-FIXED-OFFLINE-KIT-156/actions-excerpts.json`
- added: `.handoff/checkpoints/DF6-W14-ORDINARY-WINDOWS-FIXED-OFFLINE-KIT-156/decision.json`
- added: `.handoff/checkpoints/DF6-W14-ORDINARY-WINDOWS-FIXED-OFFLINE-KIT-156/independent-work-evaluation.md`
- added: `.handoff/checkpoints/DF6-W14-ORDINARY-WINDOWS-FIXED-OFFLINE-KIT-156/integration-receipt.json`
- added: `.handoff/checkpoints/DF6-W14-ORDINARY-WINDOWS-FIXED-OFFLINE-KIT-156/next-execution-draft.md`
- added: `.handoff/checkpoints/DF6-W14-ORDINARY-WINDOWS-FIXED-OFFLINE-KIT-156/next-execution-prompt.md`
- added: `.handoff/checkpoints/DF6-W14-ORDINARY-WINDOWS-FIXED-OFFLINE-KIT-156/next-prompt-review.md`
- added: `.handoff/checkpoints/DF6-W14-ORDINARY-WINDOWS-FIXED-OFFLINE-KIT-156/self-evaluation.md`
- modified: `.handoff/governance/prompt-workflow/aem-facts-meta.json`
- modified: `.handoff/governance/prompt-workflow/aem-facts.json`
- modified: `.handoff/governance/prompt-workflow/aem-facts.md`

## 工程候选

- [b87727d9](https://github.com/eleancorleone-png/DistillFlow/commit/b87727d9a832859e130a7c1701dcc7ded5d5b67f) · candidate · object_verified
- [f8eb9afc](https://github.com/eleancorleone-png/DistillFlow/commit/f8eb9afc690530ff8a97847e8b024edc3b63a791) · candidate · object_verified
- [2b184d2f](https://github.com/eleancorleone-png/DistillFlow/commit/2b184d2f07346095675067e74f9dac3612c8bd95) · candidate · object_verified

## 治理引用核验

- [A 1.0](https://github.com/eleancorleone-png/DistillFlow/blob/879c2a5c1e76d185602f96d26f9bee48823284fd/history/DF-AGENT-LIFECYCLE-PROMPTS-001.md)
- [B 1.0](https://github.com/eleancorleone-png/DistillFlow/blob/879c2a5c1e76d185602f96d26f9bee48823284fd/history/DF-AGENT-LIFECYCLE-PROMPTS-001.md)
- [C 2.6](https://github.com/eleancorleone-png/DistillFlow/blob/5f4bb34ee68f677a010913b60c29aa7546556420/.handoff/governance/prompt-generation-policy.md)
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

- [.handoff/AGENTS.md](https://github.com/eleancorleone-png/DistillFlow/blob/2211648df26d94d3b46e5ac6ca80cf9bd8bd384f/.handoff/AGENTS.md) · 2211648d · fetched
- [.handoff/NEXT_TASK.json](https://github.com/eleancorleone-png/DistillFlow/blob/2211648df26d94d3b46e5ac6ca80cf9bd8bd384f/.handoff/NEXT_TASK.json) · 2211648d · fetched
- [.handoff/STATE.json](https://github.com/eleancorleone-png/DistillFlow/blob/2211648df26d94d3b46e5ac6ca80cf9bd8bd384f/.handoff/STATE.json) · 2211648d · fetched
- [.handoff/checkpoints/DF6-W14-ORDINARY-WINDOWS-FIXED-OFFLINE-KIT-156/integration-receipt.json](https://github.com/eleancorleone-png/DistillFlow/blob/2211648df26d94d3b46e5ac6ca80cf9bd8bd384f/.handoff/checkpoints/DF6-W14-ORDINARY-WINDOWS-FIXED-OFFLINE-KIT-156/integration-receipt.json) · 2211648d · fetched

手机阅读版展示 4/45 条来源。完整来源与哈希见统一入口发布的机器包或本工具 JSON 输出。

## 受影响的判断

