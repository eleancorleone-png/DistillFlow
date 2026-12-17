> DF-AEM 发布：覆盖 `4fda1683975026e7a9b05287924a88da5488c74a`；工具 `6f597877308498224ffb74e97264086f1e2ec2f5`。 [发布记录](https://github.com/eleancorleone-png/DistillFlow/commits/dev-handoff/.handoff/governance/prompt-workflow/aem-facts-meta.json) · [当前分支](https://github.com/eleancorleone-png/DistillFlow/tree/dev-handoff)。
> 静态包仅覆盖所示提交；核实更新与失败后再用于当前判断。

# DF-AEM-002 · 工程事实包

- 固定事实截面：[4fda1683975026e7a9b05287924a88da5488c74a](https://github.com/eleancorleone-png/DistillFlow/commit/4fda1683975026e7a9b05287924a88da5488c74a)
- 新鲜度：fixed_historical_or_explicit；增量：compared；阶段：independent_first
- 这是证据，不是建议或运行授权。用作当前材料前核对 dev-handoff 的 STATE/NEXT_TASK。

## 当前状态与相关回执

```json
{
  "task_id": "DF6-W06-INSTALLED-EDIT-INTENT-BINDING-022",
  "status": "INSTALLED_OPTIONAL_EDIT_INTENT_BINDING_VERIFIED",
  "formal_W07_acceptance_delta": 0,
  "scope": "optional retained intent consistency at offline preview only"
}
```

### 当前工程回执（归档自述）


```json
{
  "task_id": "DF6-W06-INSTALLED-EDIT-INTENT-BINDING-022",
  "status": "INSTALLED_OPTIONAL_EDIT_INTENT_BINDING_VERIFIED",
  "formal_W07_acceptance_delta": 0,
  "candidate": {
    "commit": "3d8e1dba9a6acf8223941464a2e76a8d7e664898",
    "branch": "work/w06-installed-edit-intent-binding-022"
  },
  "verification": {},
  "work": {
    "base": "ae8fa1f5bcb623718e623f31e23ec93d4f8494ed",
    "scope": "optional independently retained intent consistency checks at existing installed Windows offline prepare/preview only",
    "shell_policy": "no provider/authorization/fixture/reconcile/direct SDK expansion",
    "old_catalogue_promise": "directory only",
    "real_baseline": {
      "test_only_commit": "c08460aa8118901e9b93340d2e892bb6b6eeb803",
      "run": 49949386024,
      "job": 153957133347,
      "ordinary_token": {
        "builtin_administrators_sid_present": false,
        "builtin_users_sid_present": true,
        "is_user_an_admin": false,
        "sid_matches_ephemeral_account": true,
        "token_elevation": 0
      },
      "results": {
        "bundle_sha256": "17c51dfcb6bd76291864d230357ca716c9740480530730b39b668bac36f32999",
        "candidate_commit": "ae8fa1f5bcb623718e623f31e23ec93d4f8494ed",
        "candidate_label": "distillflow-personal-cloud@0.18.0",
        "catalog_sha256": "39aca879fb47467f3738b52f7f0c7bc52b5c9ba1dcc1b311b04113b59aa1c384",
        "formal_acceptance": false,
        "native_file_receipt_sha256": "01eb0aeef8b5b210cd9d24224468b68333deddba21c9b8a842a2cd1a79ce3c8f",
        "native_old_catalog_pin_independent": true,
        "old_preview_b_status": "PREVIEW",
        "only_spec_task_and_rendered_task_bytes_changed": true,
        "ordinary_windows_token": "VALIDATED_BY_OUTER_HARNESS",
        "original_prepare_response_sha256": "f0b235a8ef7f1a212ede776906503507bc3ef99cae7549c12a9000e708e2ef67",
        "original_spec_source_and_native_store_unchanged": true,
        "preview_a_sha256": "643ca166e01bd5fbec1dd93bf2bed203f5ea2af097d9d7cd22330e441b074306",
        "preview_b_sha256": "c25075f0a73224a5f353fd0ba9529a100d2e686df69019c55e5e235a6c2604ef",
        "provider_dispatch": false,
        "release": false,
        "request_a_sha256": "26a3b84d9935287cfc922578b254b1b68e818b068f74d12f21ebce9c0806102a",
        "request_b_sha256": "024d82385438705d9597809ac4871050c36a0dc5cff02b5dbcf07c350fbd32f3",
        "source_sha256": "1eaf1cc21713ab5447e61ce5337517a900e1c12b96855a5e3281fb6d710d488f",
        "status": "INSTALLED_W06_EDIT_INTENT_BASELINE_CONFIRMED",
        "task_a_sha256": "aa3771c0fea9549b156c58c140db56ce735944d2e9428ad7e49c6b8cebf6f118",
        "task_b_sha256": "1ef0411dcc5b3d700accddd3b507ab55b2d589246b17cf7ec78e0a6c836b5d89"
      }
    },
    "earlier_failures": [
      {
        "run": 49950000692,
        "job": 153959655502,
        "status": "inherited 021 verifier INTENT_INSTALL_NOT_PINNED; continuation to 022 witness not observed"
      },
      {
        "run": 49950176229,
        "job": 153960259103,
        "status": "inherited 021 verifier INTENT_INSTALL_NOT_PINNED; continuation to 022 witness not observed"
      },
      {
        "run": 49950226702,
        "job": 153960449210,
        "status": "inherited 021 verifier INTENT_INSTALL_NOT_PINNED; continuation to 022 witness not observed"
      },
      {
        "run": 49950328855,
        "job": 153960766820,
        "status": "inherited 021 verifier INTENT_INSTALL_NOT_PINNED; continuation to 022 witness not observed"
      }
    ],
    "static_followups": "fixed argv before subcommand, exact alternate JSON escape/decoded delta, allowlist intended test tuples and retained fixed old labels"
  }
}
```
- [DF-AEM-002-R1](https://github.com/eleancorleone-png/DistillFlow/blob/4fda1683975026e7a9b05287924a88da5488c74a/.handoff/checkpoints/DF-AEM-002-R1/integration-receipt.json) · IMPLEMENTATION_AND_FIXED_EVIDENCE_VERIFIED_PHONE_PUBLICATION_PENDING_AT_THIS_CUT (delta_receipt)
- [DF-AEM-002-R2](https://github.com/eleancorleone-png/DistillFlow/blob/4fda1683975026e7a9b05287924a88da5488c74a/.handoff/checkpoints/DF-AEM-002-R2/integration-receipt.json) · IMPLEMENTED_AND_INDEPENDENTLY_VERIFIED_AT_FIXED_SOURCE_PHONE_PUBLICATION_PENDING_AT_THIS_CUT (delta_receipt)
- [DF-AEM-002](https://github.com/eleancorleone-png/DistillFlow/blob/4fda1683975026e7a9b05287924a88da5488c74a/.handoff/checkpoints/DF-AEM-002/integration-receipt.json) · INTEGRATED_FIXED_READBACK_VERIFIED (delta_receipt)
- [DF6-PERSONAL-CLOUD-INSTALLABLE-001](https://github.com/eleancorleone-png/DistillFlow/blob/4fda1683975026e7a9b05287924a88da5488c74a/.handoff/checkpoints/DF6-PERSONAL-CLOUD-INSTALLABLE-001/integration-receipt.json) · 见原文 (delta_receipt)
- [DF6-V1-CLOUD-EDIT-TRANSACTION-003](https://github.com/eleancorleone-png/DistillFlow/blob/4fda1683975026e7a9b05287924a88da5488c74a/.handoff/checkpoints/DF6-V1-CLOUD-EDIT-TRANSACTION-003/integration-receipt.json) · CLOUD_INSTALLED_SYNTHETIC_EDIT_TRANSACTION_VERIFIED_NOT_FORMAL (delta_receipt)
- [DF6-W07-PERSONAL-PROTECTED-INTEGRATION-057](https://github.com/eleancorleone-png/DistillFlow/blob/4fda1683975026e7a9b05287924a88da5488c74a/.handoff/checkpoints/DF6-W07-PERSONAL-PROTECTED-INTEGRATION-057/integration-receipt.json) · SDK_OPT_IN_PROTECTED_PATH_LAB_VERIFIED_NATIVE_ADMISSION_HOLD (delta_receipt)
- [DF6-W07-V1-CLOUD-INTEGRATION-002](https://github.com/eleancorleone-png/DistillFlow/blob/4fda1683975026e7a9b05287924a88da5488c74a/.handoff/checkpoints/DF6-W07-V1-CLOUD-INTEGRATION-002/integration-receipt.json) · CLOUD_INSTALLABLE_INTEGRATED_PREVIEW_VERIFIED_NOT_FORMAL_V1 (delta_receipt)

## 工程评价依据（回执摘录）

以下为固定截面内的归档自述，非本次独立复验或授权。缺项未核实，不按零推算。历史回执按当时范围解读，不覆盖后续合法决议；同轮不同回执分列。
- current · 4fda1683975026e7a9b05287924a88da5488c74a:.handoff/checkpoints/DF6-W06-INSTALLED-EDIT-INTENT-BINDING-022/integration-receipt.json · SHA-256 d80140ec896ecc2a231b1d0ca3595f0a6a9d6d93259e2b06d73e2a8007c34324 · archive_report_not_independent_verification
  超限未展开：verification

## 待对账（发布覆盖不等于完成对账）

- [DF-AEM-002](https://github.com/eleancorleone-png/DistillFlow/blob/4fda1683975026e7a9b05287924a88da5488c74a/.handoff/checkpoints/DF-AEM-002/integration-receipt.json) · SHA-256 5cebb3c8e23356de0d60e57d3586dd3718a1faadb898a4a1decda07ff44218b8
- [DF-AEM-002-R1](https://github.com/eleancorleone-png/DistillFlow/blob/4fda1683975026e7a9b05287924a88da5488c74a/.handoff/checkpoints/DF-AEM-002-R1/integration-receipt.json) · SHA-256 9c2da6acbaf966f163da2e5b27d0efbd695b09bfa42bdd8c1cb966349a3a7098
- [DF-AEM-002-R2](https://github.com/eleancorleone-png/DistillFlow/blob/4fda1683975026e7a9b05287924a88da5488c74a/.handoff/checkpoints/DF-AEM-002-R2/integration-receipt.json) · SHA-256 44de88a638aa0dff8e83e3ac82d3cd634a3061a58a612ff1334f15202f577a06
- [DF-AEM-002-R2.1](https://github.com/eleancorleone-png/DistillFlow/blob/4fda1683975026e7a9b05287924a88da5488c74a/.handoff/checkpoints/DF-AEM-002-R2.1/integration-receipt.json) · SHA-256 549c9c8f3c6687428f16c81fcf9bfee2f7b9a41ba4ef9da235adbe7e722cc839
- [DF6-PERSONAL-CLOUD-INSTALLABLE-001](https://github.com/eleancorleone-png/DistillFlow/blob/4fda1683975026e7a9b05287924a88da5488c74a/.handoff/checkpoints/DF6-PERSONAL-CLOUD-INSTALLABLE-001/integration-receipt.json) · SHA-256 ebb94d9e056b347ee97edd5f548ff6b9140c5eb6ae8f68b02b182c2e5630573c
- [DF6-V1-CLOUD-EDIT-TRANSACTION-003](https://github.com/eleancorleone-png/DistillFlow/blob/4fda1683975026e7a9b05287924a88da5488c74a/.handoff/checkpoints/DF6-V1-CLOUD-EDIT-TRANSACTION-003/integration-receipt.json) · SHA-256 ba5eb94d6e455a552ce802dcbb3358b568f1f33585bd725eeb2bb9ae58912cf7
- [DF6-W07-PERSONAL-PROTECTED-INTEGRATION-057](https://github.com/eleancorleone-png/DistillFlow/blob/4fda1683975026e7a9b05287924a88da5488c74a/.handoff/checkpoints/DF6-W07-PERSONAL-PROTECTED-INTEGRATION-057/integration-receipt.json) · SHA-256 46a931398addfe12512dd3add55e58ca0fbdf6ea29f0184389a909ae0077821a
- [DF6-W07-V1-CLOUD-INTEGRATION-002](https://github.com/eleancorleone-png/DistillFlow/blob/4fda1683975026e7a9b05287924a88da5488c74a/.handoff/checkpoints/DF6-W07-V1-CLOUD-INTEGRATION-002/integration-receipt.json) · SHA-256 6d53774fbf15ced8dd7bce7213916bdad70d5867b04a46bd5530ab3075b770b6

## 增量（最多展示二十条；JSON 保留采集结果）

- modified: `.handoff/NEXT_TASK.json`
- modified: `.handoff/STATE.json`
- added: `.handoff/checkpoints/DF6-W06-INSTALLED-EDIT-INTENT-BINDING-022/README.md`
- added: `.handoff/checkpoints/DF6-W06-INSTALLED-EDIT-INTENT-BINDING-022/continuation-receipt.json`
- added: `.handoff/checkpoints/DF6-W06-INSTALLED-EDIT-INTENT-BINDING-022/execution-prompt.md`
- added: `.handoff/checkpoints/DF6-W06-INSTALLED-EDIT-INTENT-BINDING-022/independent-review.md`
- added: `.handoff/checkpoints/DF6-W06-INSTALLED-EDIT-INTENT-BINDING-022/integration-receipt.json`
- added: `.handoff/checkpoints/DF6-W06-INSTALLED-EDIT-INTENT-BINDING-022/next-execution-prompt.md`
- added: `.handoff/checkpoints/DF6-W06-INSTALLED-EDIT-INTENT-BINDING-022/test-logs.md`
- modified: `.handoff/governance/prompt-workflow/aem-facts-meta.json`
- modified: `.handoff/governance/prompt-workflow/aem-facts.json`
- modified: `.handoff/governance/prompt-workflow/aem-facts.md`

## 工程候选

- [3d8e1dba](https://github.com/eleancorleone-png/DistillFlow/commit/3d8e1dba9a6acf8223941464a2e76a8d7e664898) · product · object_verified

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

- [.handoff/AGENTS.md](https://github.com/eleancorleone-png/DistillFlow/blob/4fda1683975026e7a9b05287924a88da5488c74a/.handoff/AGENTS.md) · 4fda1683 · fetched
- [.handoff/NEXT_TASK.json](https://github.com/eleancorleone-png/DistillFlow/blob/4fda1683975026e7a9b05287924a88da5488c74a/.handoff/NEXT_TASK.json) · 4fda1683 · fetched
- [.handoff/STATE.json](https://github.com/eleancorleone-png/DistillFlow/blob/4fda1683975026e7a9b05287924a88da5488c74a/.handoff/STATE.json) · 4fda1683 · fetched
- [.handoff/checkpoints/DF6-W06-INSTALLED-EDIT-INTENT-BINDING-022/integration-receipt.json](https://github.com/eleancorleone-png/DistillFlow/blob/4fda1683975026e7a9b05287924a88da5488c74a/.handoff/checkpoints/DF6-W06-INSTALLED-EDIT-INTENT-BINDING-022/integration-receipt.json) · 4fda1683 · fetched

手机阅读版展示 4/30 条来源。完整来源与哈希见统一入口发布的机器包或本工具 JSON 输出。

## 受影响的判断

