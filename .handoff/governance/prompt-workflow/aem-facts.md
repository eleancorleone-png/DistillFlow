> DF-AEM 发布：覆盖 `ac8e7b2350172dae35b653a3411aae7d62394b5c`；工具 `6f597877308498224ffb74e97264086f1e2ec2f5`。 [发布记录](https://github.com/eleancorleone-png/DistillFlow/commits/dev-handoff/.handoff/governance/prompt-workflow/aem-facts-meta.json) · [当前分支](https://github.com/eleancorleone-png/DistillFlow/tree/dev-handoff)。
> 静态包仅覆盖所示提交；核实更新与失败后再用于当前判断。

# DF-AEM-002 · 工程事实包

- 固定事实截面：[ac8e7b2350172dae35b653a3411aae7d62394b5c](https://github.com/eleancorleone-png/DistillFlow/commit/ac8e7b2350172dae35b653a3411aae7d62394b5c)
- 新鲜度：fixed_historical_or_explicit；增量：compared；阶段：independent_first
- 这是证据，不是建议或运行授权。用作当前材料前核对 dev-handoff 的 STATE/NEXT_TASK。

## 当前状态与相关回执

```json
{
  "task_id": "DF6-W12-OFFLINE-WORKSPACE-PREVIEW-024",
  "status": "INSTALLED_W12_OFFLINE_WORKSPACE_PREVIEW_VERIFIED",
  "formal_W07_acceptance_delta": 0,
  "scope": "one fixed public synthetic Windows received-input offline interactive workspace; Linux unavailable without listener"
}
```

### 当前工程回执（归档自述）


```json
{
  "task_id": "DF6-W12-OFFLINE-WORKSPACE-PREVIEW-024",
  "status": "INSTALLED_W12_OFFLINE_WORKSPACE_PREVIEW_VERIFIED",
  "actions": {
    "run_id": 49956133387,
    "run_attempt": 1,
    "windows_regression": {
      "job": 153979650659,
      "passed": 33,
      "skipped": 0
    },
    "linux_regression": {
      "job": 153979650506,
      "passed": 33,
      "skipped": 0
    },
    "linux_install": {
      "job": 153979650108,
      "nonroot": true,
      "clean_builds_equal": true,
      "tamper_and_reinstall_denied": true,
      "browser": "not_run",
      "observed_launcher_python_bind_or_spawn": 0
    },
    "windows_install": {
      "job": 153979819354,
      "token": {
        "builtin_administrators_sid_present": false,
        "builtin_users_sid_present": true,
        "is_user_an_admin": false,
        "sid_matches_ephemeral_account": true,
        "token_elevation": 0
      },
      "ephemeral_windows_profile_hive_loaded": true,
      "profile_cleanup": "exact_sid_and_path_removed",
      "cleanup_failures": [],
      "workspace": {
        "A_file_receipt_sha256": "b81b529f884f76c53efe5d20d210034976447898eb3f00280314ef068d9ec577",
        "B_file_receipt_sha256": "9bcce981962520669fe8a2399ccce85fc79bb8b087a12c8c0902956073e5b5f8",
        "actual_preview_sha256": "e891d9620c6bc24c28e1d3bac8c3a05127337f1641084d07558f719b89b534c4",
        "before_approval_no_snapshot": true,
        "browser_sandbox_options": "not_relaxed",
        "bundle_sha256": "5a818dcbce96576927c237694f58022d4642c9a99cdf64ebf3feaee1b77807a4",
        "candidate_commit": "7e8f278679165718953b57aaa481f201423a02fd",
        "driver_banner_version": "0.37.1",
        "driver_cleanup": "SESSION_DELETED_TREE_STOPPED",
        "explicit_start": 1,
        "firefox": "161.0.1",
        "geckodriver": "0.37.1",
        "handoffs_A": {
          "digests": [
            2,
            0
          ],
          "spec_path": [
            1,
            0
          ]
        },
        "no_B_preview": true,
        "package": "distillflow-personal-cloud@0.20.0",
        "phase": "COMPLETE",
        "process_wide_file_telemetry": "not_measured",
        "profile": "PRIVATE_DRIVER_TEMP",
        "request_sha256": "26a3b84d9935287cfc922578b254b1b68e818b068f74d12f21ebce9c0806102a",
        "separate_direct_B_guard_late_calls": 0,
        "source_sha256": "1eaf1cc21713ab5447e61ce5337517a900e1c12b96855a5e3281fb6d710d488f",
        "startup_elapsed_s": 10,
        "status": "INSTALLED_W12_BROWSER_PREVIEW_PASS",
        "stopped_and_released": true,
        "task_only_B": true,
        "transport": "W3C_FIREFOX_HEADLESS",
        "unpaired_and_replay_denied": true,
        "unsent_label": true,
        "visible_approvals": 2,
        "visible_exact_request": true,
        "visible_pair": true
      },
      "installed_021": "INSTALLED_W06_EDIT_INTENT_CLARIFICATION_PASS",
      "installed_022": "INSTALLED_W06_EDIT_INTENT_BINDING_PASS",
      "raw_http_as_browser_evidence": false
    },
    "historical_attempts": [
      {
        "commit": "6edf6ba58a1f48095be82f91d34208c36f1b9e5d",
        "run": 49954596025,
        "windows_job": 153974680202,
        "windows_phase": "BROWSER_START",
        "result": "WORKSPACE_BROWSER_START_TIMEOUTERROR",
        "browser_A_started": false,
        "cleanup_failures": [
          "temporary-fixture-directory"
        ]
      },
      {
        "commit": "5e473e72114a625c37923bc71b497809acb51eea",
        "run": 49955221693,
        "windows_job": 153976780248,
        "windows_phase": "BROWSER_START",
        "result": "WORKSPACE_BROWSER_START_DRIVER_STARTUP_TIMED_OUT",
        "driver": "ChromeDriver 158.0.8127.107",
        "startup_elapsed_s": 60.2,
        "browser_A_started": false,
        "cleanup_failures": []
      }
    ]
  }
}
```
- [DF-AEM-002-R1](https://github.com/eleancorleone-png/DistillFlow/blob/ac8e7b2350172dae35b653a3411aae7d62394b5c/.handoff/checkpoints/DF-AEM-002-R1/integration-receipt.json) · IMPLEMENTATION_AND_FIXED_EVIDENCE_VERIFIED_PHONE_PUBLICATION_PENDING_AT_THIS_CUT (delta_receipt)
- [DF-AEM-002-R2](https://github.com/eleancorleone-png/DistillFlow/blob/ac8e7b2350172dae35b653a3411aae7d62394b5c/.handoff/checkpoints/DF-AEM-002-R2/integration-receipt.json) · IMPLEMENTED_AND_INDEPENDENTLY_VERIFIED_AT_FIXED_SOURCE_PHONE_PUBLICATION_PENDING_AT_THIS_CUT (delta_receipt)
- [DF-AEM-002](https://github.com/eleancorleone-png/DistillFlow/blob/ac8e7b2350172dae35b653a3411aae7d62394b5c/.handoff/checkpoints/DF-AEM-002/integration-receipt.json) · INTEGRATED_FIXED_READBACK_VERIFIED (delta_receipt)
- [DF6-PERSONAL-CLOUD-INSTALLABLE-001](https://github.com/eleancorleone-png/DistillFlow/blob/ac8e7b2350172dae35b653a3411aae7d62394b5c/.handoff/checkpoints/DF6-PERSONAL-CLOUD-INSTALLABLE-001/integration-receipt.json) · 见原文 (delta_receipt)
- [DF6-V1-CLOUD-EDIT-TRANSACTION-003](https://github.com/eleancorleone-png/DistillFlow/blob/ac8e7b2350172dae35b653a3411aae7d62394b5c/.handoff/checkpoints/DF6-V1-CLOUD-EDIT-TRANSACTION-003/integration-receipt.json) · CLOUD_INSTALLED_SYNTHETIC_EDIT_TRANSACTION_VERIFIED_NOT_FORMAL (delta_receipt)
- [DF6-W07-PERSONAL-PROTECTED-INTEGRATION-057](https://github.com/eleancorleone-png/DistillFlow/blob/ac8e7b2350172dae35b653a3411aae7d62394b5c/.handoff/checkpoints/DF6-W07-PERSONAL-PROTECTED-INTEGRATION-057/integration-receipt.json) · SDK_OPT_IN_PROTECTED_PATH_LAB_VERIFIED_NATIVE_ADMISSION_HOLD (delta_receipt)
- [DF6-W07-V1-CLOUD-INTEGRATION-002](https://github.com/eleancorleone-png/DistillFlow/blob/ac8e7b2350172dae35b653a3411aae7d62394b5c/.handoff/checkpoints/DF6-W07-V1-CLOUD-INTEGRATION-002/integration-receipt.json) · CLOUD_INSTALLABLE_INTEGRATED_PREVIEW_VERIFIED_NOT_FORMAL_V1 (delta_receipt)

## 工程评价依据（回执摘录）

以下为固定截面内的归档自述，非本次独立复验或授权。缺项未核实，不按零推算。历史回执按当时范围解读，不覆盖后续合法决议；同轮不同回执分列。
- current · ac8e7b2350172dae35b653a3411aae7d62394b5c:.handoff/checkpoints/DF6-W12-OFFLINE-WORKSPACE-PREVIEW-024/integration-receipt.json · SHA-256 2ce88395f65bbb0ed33a2da2839bdef653d2c37f3beab4101bd200981d589040 · archive_report_not_independent_verification

## 待对账（发布覆盖不等于完成对账）

- [DF-AEM-002](https://github.com/eleancorleone-png/DistillFlow/blob/ac8e7b2350172dae35b653a3411aae7d62394b5c/.handoff/checkpoints/DF-AEM-002/integration-receipt.json) · SHA-256 5cebb3c8e23356de0d60e57d3586dd3718a1faadb898a4a1decda07ff44218b8
- [DF-AEM-002-R1](https://github.com/eleancorleone-png/DistillFlow/blob/ac8e7b2350172dae35b653a3411aae7d62394b5c/.handoff/checkpoints/DF-AEM-002-R1/integration-receipt.json) · SHA-256 9c2da6acbaf966f163da2e5b27d0efbd695b09bfa42bdd8c1cb966349a3a7098
- [DF-AEM-002-R2](https://github.com/eleancorleone-png/DistillFlow/blob/ac8e7b2350172dae35b653a3411aae7d62394b5c/.handoff/checkpoints/DF-AEM-002-R2/integration-receipt.json) · SHA-256 44de88a638aa0dff8e83e3ac82d3cd634a3061a58a612ff1334f15202f577a06
- [DF-AEM-002-R2.1](https://github.com/eleancorleone-png/DistillFlow/blob/ac8e7b2350172dae35b653a3411aae7d62394b5c/.handoff/checkpoints/DF-AEM-002-R2.1/integration-receipt.json) · SHA-256 549c9c8f3c6687428f16c81fcf9bfee2f7b9a41ba4ef9da235adbe7e722cc839
- [DF6-PERSONAL-CLOUD-INSTALLABLE-001](https://github.com/eleancorleone-png/DistillFlow/blob/ac8e7b2350172dae35b653a3411aae7d62394b5c/.handoff/checkpoints/DF6-PERSONAL-CLOUD-INSTALLABLE-001/integration-receipt.json) · SHA-256 ebb94d9e056b347ee97edd5f548ff6b9140c5eb6ae8f68b02b182c2e5630573c
- [DF6-V1-CLOUD-EDIT-TRANSACTION-003](https://github.com/eleancorleone-png/DistillFlow/blob/ac8e7b2350172dae35b653a3411aae7d62394b5c/.handoff/checkpoints/DF6-V1-CLOUD-EDIT-TRANSACTION-003/integration-receipt.json) · SHA-256 ba5eb94d6e455a552ce802dcbb3358b568f1f33585bd725eeb2bb9ae58912cf7
- [DF6-W07-PERSONAL-PROTECTED-INTEGRATION-057](https://github.com/eleancorleone-png/DistillFlow/blob/ac8e7b2350172dae35b653a3411aae7d62394b5c/.handoff/checkpoints/DF6-W07-PERSONAL-PROTECTED-INTEGRATION-057/integration-receipt.json) · SHA-256 46a931398addfe12512dd3add55e58ca0fbdf6ea29f0184389a909ae0077821a
- [DF6-W07-V1-CLOUD-INTEGRATION-002](https://github.com/eleancorleone-png/DistillFlow/blob/ac8e7b2350172dae35b653a3411aae7d62394b5c/.handoff/checkpoints/DF6-W07-V1-CLOUD-INTEGRATION-002/integration-receipt.json) · SHA-256 6d53774fbf15ced8dd7bce7213916bdad70d5867b04a46bd5530ab3075b770b6

## 增量（最多展示二十条；JSON 保留采集结果）

- modified: `.handoff/NEXT_TASK.json`
- modified: `.handoff/STATE.json`
- added: `.handoff/checkpoints/DF6-W12-OFFLINE-WORKSPACE-PREVIEW-024/README.md`
- added: `.handoff/checkpoints/DF6-W12-OFFLINE-WORKSPACE-PREVIEW-024/continuation-receipt.json`
- added: `.handoff/checkpoints/DF6-W12-OFFLINE-WORKSPACE-PREVIEW-024/execution-prompt.md`
- added: `.handoff/checkpoints/DF6-W12-OFFLINE-WORKSPACE-PREVIEW-024/independent-review.md`
- added: `.handoff/checkpoints/DF6-W12-OFFLINE-WORKSPACE-PREVIEW-024/integration-receipt.json`
- added: `.handoff/checkpoints/DF6-W12-OFFLINE-WORKSPACE-PREVIEW-024/next-execution-prompt.md`
- added: `.handoff/checkpoints/DF6-W12-OFFLINE-WORKSPACE-PREVIEW-024/test-logs.md`
- modified: `.handoff/governance/prompt-workflow/aem-facts-meta.json`
- modified: `.handoff/governance/prompt-workflow/aem-facts.json`
- modified: `.handoff/governance/prompt-workflow/aem-facts.md`

## 工程候选

- [7e8f2786](https://github.com/eleancorleone-png/DistillFlow/commit/7e8f278679165718953b57aaa481f201423a02fd) · product · object_verified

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

- [.handoff/AGENTS.md](https://github.com/eleancorleone-png/DistillFlow/blob/ac8e7b2350172dae35b653a3411aae7d62394b5c/.handoff/AGENTS.md) · ac8e7b23 · fetched
- [.handoff/NEXT_TASK.json](https://github.com/eleancorleone-png/DistillFlow/blob/ac8e7b2350172dae35b653a3411aae7d62394b5c/.handoff/NEXT_TASK.json) · ac8e7b23 · fetched
- [.handoff/STATE.json](https://github.com/eleancorleone-png/DistillFlow/blob/ac8e7b2350172dae35b653a3411aae7d62394b5c/.handoff/STATE.json) · ac8e7b23 · fetched
- [.handoff/checkpoints/DF6-W12-OFFLINE-WORKSPACE-PREVIEW-024/integration-receipt.json](https://github.com/eleancorleone-png/DistillFlow/blob/ac8e7b2350172dae35b653a3411aae7d62394b5c/.handoff/checkpoints/DF6-W12-OFFLINE-WORKSPACE-PREVIEW-024/integration-receipt.json) · ac8e7b23 · fetched

手机阅读版展示 4/30 条来源。完整来源与哈希见统一入口发布的机器包或本工具 JSON 输出。

## 受影响的判断

