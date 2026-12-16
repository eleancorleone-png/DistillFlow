> DF-AEM 发布：覆盖 `2eec353acec6c9d698e61183b3b46a490a9fb617`；工具 `6f597877308498224ffb74e97264086f1e2ec2f5`。 [发布记录](https://github.com/eleancorleone-png/DistillFlow/commits/dev-handoff/.handoff/governance/prompt-workflow/aem-facts-meta.json) · [当前分支](https://github.com/eleancorleone-png/DistillFlow/tree/dev-handoff)。
> 静态包仅覆盖所示提交；核实更新与失败后再用于当前判断。

# DF-AEM-002 · 工程事实包

- 固定事实截面：[2eec353acec6c9d698e61183b3b46a490a9fb617](https://github.com/eleancorleone-png/DistillFlow/commit/2eec353acec6c9d698e61183b3b46a490a9fb617)
- 新鲜度：fixed_historical_or_explicit；增量：compared；阶段：independent_first
- 这是证据，不是建议或运行授权。用作当前材料前核对 dev-handoff 的 STATE/NEXT_TASK。

## 当前状态与相关回执

```json
{
  "task_id": "DF6-W08-SYNTHETIC-REVOCATION-RESTART-006",
  "status": "INSTALLED_W08_SYNTHETIC_RESTART_CONTINUITY_VERIFIED",
  "formal_W07_acceptance_delta": 0,
  "scope": "Installed same-project synthetic restart archive review only; follow-up W09/W11 engineering can proceed in parallel; no real runtime, cross-project or formal transition"
}
```

### 当前工程回执（归档自述）


```json
{
  "task_id": "DF6-W08-SYNTHETIC-REVOCATION-RESTART-006",
  "status": "INSTALLED_W08_SYNTHETIC_RESTART_CONTINUITY_VERIFIED",
  "candidate": {
    "commit": "609c6d6406e43bc214b04f6821d941156b1e3477",
    "branch": "work/w08-synthetic-revocation-restart-006"
  },
  "verification": {
    "run_id": 49928449512,
    "attempt": 1,
    "jobs": [
      153885343821,
      153885344420,
      153885344607,
      153885601980
    ],
    "windows_regression": {
      "pass": 464,
      "skip": 0
    },
    "linux_regression": {
      "pass": 320,
      "skip": 144
    },
    "windows_ordinary_token": {
      "builtin_administrators_sid_present": false,
      "builtin_users_sid_present": true,
      "is_user_an_admin": false,
      "sid_matches_ephemeral_account": true,
      "token_elevation": 0
    },
    "windows": {
      "status": "INSTALLED_SYNTHETIC_RESTART_PASS",
      "bundle_sha256": "0a5dcd34d29071361f3b26bffbf6a7b55a2dafdf16eff7a2e8a6a15b878399ea",
      "candidate_commit": "609c6d6406e43bc214b04f6821d941156b1e3477",
      "cleared": {
        "cache": {
          "new_derivation_denied": true,
          "old_reference_denied": true
        },
        "index": {
          "new_derivation_denied": true,
          "old_reference_denied": true
        },
        "ref": {
          "new_derivation_denied": true,
          "old_reference_denied": true
        }
      },
      "lost_ack_unknown": {
        "cache": {
          "new_derivation_denied": true,
          "old_reference_denied": true
        },
        "index": {
          "new_derivation_denied": true,
          "old_reference_denied": true
        },
        "ref": {
          "new_derivation_denied": true,
          "old_reference_denied": true
        }
      },
      "validated_current_routes": [
        "cache",
        "index",
        "ref",
        "restore"
      ],
      "additional_refusals": [
        "epoch-drift",
        "missing",
        "unreadable",
        "wrong-actor",
        "wrong-authority",
        "wrong-purpose",
        "wrong_external_binding"
      ],
      "synthetic_external_keeper": true,
      "real_cross_project": false,
      "formal_w08": false,
      "global_rollback_proven": false
    },
    "linux": {
      "status": "INSTALLED_SYNTHETIC_RESTART_PASS",
      "bundle_sha256": "0a5dcd34d29071361f3b26bffbf6a7b55a2dafdf16eff7a2e8a6a15b878399ea",
      "candidate_commit": "609c6d6406e43bc214b04f6821d941156b1e3477",
      "cleared": {
        "cache": {
          "new_derivation_denied": true,
          "old_reference_denied": true
        },
        "index": {
          "new_derivation_denied": true,
          "old_reference_denied": true
        },
        "ref": {
          "new_derivation_denied": true,
          "old_reference_denied": true
        }
      },
      "lost_ack_unknown": {
        "cache": {
          "new_derivation_denied": true,
          "old_reference_denied": true
        },
        "index": {
          "new_derivation_denied": true,
          "old_reference_denied": true
        },
        "ref": {
          "new_derivation_denied": true,
          "old_reference_denied": true
        }
      },
      "validated_current_routes": [
        "cache",
        "index",
        "ref",
        "restore"
      ],
      "additional_refusals": [
        "epoch-drift",
        "missing",
        "unreadable",
        "wrong-actor",
        "wrong-authority",
        "wrong-purpose",
        "wrong_external_binding"
      ],
      "synthetic_external_keeper": true,
      "real_cross_project": false,
      "formal_w08": false,
      "global_rollback_proven": false
    },
    "preserves_rt_and_prior_product_checks": true
  },
  "work": {
    "actual_calls": [
      "W02 State.backup_project",
      "W02 recovery.preview_backup",
      "W02 FixtureAuthority"
    ],
    "archive_scope": "single_project_read_only_preview",
    "same_domain_rollback": false,
    "keeper_side_cas": false,
    "serialized_fixture_writer_precondition": true
  },
  "engineering_delta": {
    "formal_W07_acceptance_delta": 0,
    "formal_W08_acceptance_delta": 0,
    "whole_V1_delivered": false,
    "real_cross_project": false,
    "whole_keeper_rollback_proven": false
  }
}
```
- [DF-AEM-002-R1](https://github.com/eleancorleone-png/DistillFlow/blob/2eec353acec6c9d698e61183b3b46a490a9fb617/.handoff/checkpoints/DF-AEM-002-R1/integration-receipt.json) · IMPLEMENTATION_AND_FIXED_EVIDENCE_VERIFIED_PHONE_PUBLICATION_PENDING_AT_THIS_CUT (delta_receipt)
- [DF-AEM-002-R2](https://github.com/eleancorleone-png/DistillFlow/blob/2eec353acec6c9d698e61183b3b46a490a9fb617/.handoff/checkpoints/DF-AEM-002-R2/integration-receipt.json) · IMPLEMENTED_AND_INDEPENDENTLY_VERIFIED_AT_FIXED_SOURCE_PHONE_PUBLICATION_PENDING_AT_THIS_CUT (delta_receipt)
- [DF-AEM-002](https://github.com/eleancorleone-png/DistillFlow/blob/2eec353acec6c9d698e61183b3b46a490a9fb617/.handoff/checkpoints/DF-AEM-002/integration-receipt.json) · INTEGRATED_FIXED_READBACK_VERIFIED (delta_receipt)
- [DF6-PERSONAL-CLOUD-INSTALLABLE-001](https://github.com/eleancorleone-png/DistillFlow/blob/2eec353acec6c9d698e61183b3b46a490a9fb617/.handoff/checkpoints/DF6-PERSONAL-CLOUD-INSTALLABLE-001/integration-receipt.json) · 见原文 (delta_receipt)
- [DF6-V1-CLOUD-EDIT-TRANSACTION-003](https://github.com/eleancorleone-png/DistillFlow/blob/2eec353acec6c9d698e61183b3b46a490a9fb617/.handoff/checkpoints/DF6-V1-CLOUD-EDIT-TRANSACTION-003/integration-receipt.json) · CLOUD_INSTALLED_SYNTHETIC_EDIT_TRANSACTION_VERIFIED_NOT_FORMAL (delta_receipt)
- [DF6-W07-PERSONAL-PROTECTED-INTEGRATION-057](https://github.com/eleancorleone-png/DistillFlow/blob/2eec353acec6c9d698e61183b3b46a490a9fb617/.handoff/checkpoints/DF6-W07-PERSONAL-PROTECTED-INTEGRATION-057/integration-receipt.json) · SDK_OPT_IN_PROTECTED_PATH_LAB_VERIFIED_NATIVE_ADMISSION_HOLD (delta_receipt)
- [DF6-W07-V1-CLOUD-INTEGRATION-002](https://github.com/eleancorleone-png/DistillFlow/blob/2eec353acec6c9d698e61183b3b46a490a9fb617/.handoff/checkpoints/DF6-W07-V1-CLOUD-INTEGRATION-002/integration-receipt.json) · CLOUD_INSTALLABLE_INTEGRATED_PREVIEW_VERIFIED_NOT_FORMAL_V1 (delta_receipt)

## 工程评价依据（回执摘录）

以下为固定截面内的归档自述，非本次独立复验或授权。缺项未核实，不按零推算。历史回执按当时范围解读，不覆盖后续合法决议；同轮不同回执分列。
- current · 2eec353acec6c9d698e61183b3b46a490a9fb617:.handoff/checkpoints/DF6-W08-SYNTHETIC-REVOCATION-RESTART-006/integration-receipt.json · SHA-256 7c04a91f76ba80c28a9c539cafc1d31c2e50aeb2076ef11adaf2c0406d8a2d4b · archive_report_not_independent_verification

## 待对账（发布覆盖不等于完成对账）

- [DF-AEM-002](https://github.com/eleancorleone-png/DistillFlow/blob/2eec353acec6c9d698e61183b3b46a490a9fb617/.handoff/checkpoints/DF-AEM-002/integration-receipt.json) · SHA-256 5cebb3c8e23356de0d60e57d3586dd3718a1faadb898a4a1decda07ff44218b8
- [DF-AEM-002-R1](https://github.com/eleancorleone-png/DistillFlow/blob/2eec353acec6c9d698e61183b3b46a490a9fb617/.handoff/checkpoints/DF-AEM-002-R1/integration-receipt.json) · SHA-256 9c2da6acbaf966f163da2e5b27d0efbd695b09bfa42bdd8c1cb966349a3a7098
- [DF-AEM-002-R2](https://github.com/eleancorleone-png/DistillFlow/blob/2eec353acec6c9d698e61183b3b46a490a9fb617/.handoff/checkpoints/DF-AEM-002-R2/integration-receipt.json) · SHA-256 44de88a638aa0dff8e83e3ac82d3cd634a3061a58a612ff1334f15202f577a06
- [DF-AEM-002-R2.1](https://github.com/eleancorleone-png/DistillFlow/blob/2eec353acec6c9d698e61183b3b46a490a9fb617/.handoff/checkpoints/DF-AEM-002-R2.1/integration-receipt.json) · SHA-256 549c9c8f3c6687428f16c81fcf9bfee2f7b9a41ba4ef9da235adbe7e722cc839
- [DF6-PERSONAL-CLOUD-INSTALLABLE-001](https://github.com/eleancorleone-png/DistillFlow/blob/2eec353acec6c9d698e61183b3b46a490a9fb617/.handoff/checkpoints/DF6-PERSONAL-CLOUD-INSTALLABLE-001/integration-receipt.json) · SHA-256 ebb94d9e056b347ee97edd5f548ff6b9140c5eb6ae8f68b02b182c2e5630573c
- [DF6-V1-CLOUD-EDIT-TRANSACTION-003](https://github.com/eleancorleone-png/DistillFlow/blob/2eec353acec6c9d698e61183b3b46a490a9fb617/.handoff/checkpoints/DF6-V1-CLOUD-EDIT-TRANSACTION-003/integration-receipt.json) · SHA-256 ba5eb94d6e455a552ce802dcbb3358b568f1f33585bd725eeb2bb9ae58912cf7
- [DF6-W07-PERSONAL-PROTECTED-INTEGRATION-057](https://github.com/eleancorleone-png/DistillFlow/blob/2eec353acec6c9d698e61183b3b46a490a9fb617/.handoff/checkpoints/DF6-W07-PERSONAL-PROTECTED-INTEGRATION-057/integration-receipt.json) · SHA-256 46a931398addfe12512dd3add55e58ca0fbdf6ea29f0184389a909ae0077821a
- [DF6-W07-V1-CLOUD-INTEGRATION-002](https://github.com/eleancorleone-png/DistillFlow/blob/2eec353acec6c9d698e61183b3b46a490a9fb617/.handoff/checkpoints/DF6-W07-V1-CLOUD-INTEGRATION-002/integration-receipt.json) · SHA-256 6d53774fbf15ced8dd7bce7213916bdad70d5867b04a46bd5530ab3075b770b6

## 增量（最多展示二十条；JSON 保留采集结果）

- added: `.github/workflows/aem-archive-prepare.yml`
- modified: `.handoff/NEXT_TASK.json`
- modified: `.handoff/STATE.json`
- added: `.handoff/checkpoints/DF6-W08-SYNTHETIC-REVOCATION-RESTART-006/README.md`
- added: `.handoff/checkpoints/DF6-W08-SYNTHETIC-REVOCATION-RESTART-006/execution-prompt.md`
- added: `.handoff/checkpoints/DF6-W08-SYNTHETIC-REVOCATION-RESTART-006/independent-review.md`
- added: `.handoff/checkpoints/DF6-W08-SYNTHETIC-REVOCATION-RESTART-006/integration-receipt.json`
- added: `.handoff/checkpoints/DF6-W08-SYNTHETIC-REVOCATION-RESTART-006/test-logs.md`
- modified: `.handoff/governance/prompt-workflow/README.md`
- modified: `.handoff/governance/prompt-workflow/aem-facts-meta.json`
- modified: `.handoff/governance/prompt-workflow/aem-facts.json`
- modified: `.handoff/governance/prompt-workflow/aem-facts.md`
- added: `tools/aem_refresh/driver.py`
- added: `tools/aem_refresh/export.py`

## 工程候选

- [609c6d64](https://github.com/eleancorleone-png/DistillFlow/commit/609c6d6406e43bc214b04f6821d941156b1e3477) · product · object_verified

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

- [.handoff/AGENTS.md](https://github.com/eleancorleone-png/DistillFlow/blob/2eec353acec6c9d698e61183b3b46a490a9fb617/.handoff/AGENTS.md) · 2eec353a · fetched
- [.handoff/NEXT_TASK.json](https://github.com/eleancorleone-png/DistillFlow/blob/2eec353acec6c9d698e61183b3b46a490a9fb617/.handoff/NEXT_TASK.json) · 2eec353a · fetched
- [.handoff/STATE.json](https://github.com/eleancorleone-png/DistillFlow/blob/2eec353acec6c9d698e61183b3b46a490a9fb617/.handoff/STATE.json) · 2eec353a · fetched
- [.handoff/checkpoints/DF6-W08-SYNTHETIC-REVOCATION-RESTART-006/integration-receipt.json](https://github.com/eleancorleone-png/DistillFlow/blob/2eec353acec6c9d698e61183b3b46a490a9fb617/.handoff/checkpoints/DF6-W08-SYNTHETIC-REVOCATION-RESTART-006/integration-receipt.json) · 2eec353a · fetched

手机阅读版展示 4/30 条来源。完整来源与哈希见统一入口发布的机器包或本工具 JSON 输出。

## 受影响的判断

