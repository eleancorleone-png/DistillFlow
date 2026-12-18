# 068 固定测试证据

[Actions 50265940333 / attempt 1](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50265940333/attempts/1) 精确产品 `0c383ff44a0fabbf604c5a8810e41e24d5d7ed85`，五项通过。

- Windows 普通用户实装与历史 Firefox：155038307480；回归 155035859980：728 通过。
- Linux 非 root 实装：155035859579；回归 155035859977：575 通过、153 项平台跳过。旧 035 固定历史中继 155048347603：1799 B，无新增跨运行器传输。
- Windows `child_receipt.reference_051.supplemental_controlled_installed_module.final_approval_expiry_068` 与 Linux 对应 051 实装标记一致：`{"approval_audit_unchanged":true,"approval_clock_checks":1,"broker_reads":1,"delivered":false,"global_gate_reached":true,"read_observation":"RECORDED"}`。固定合成钟只控制最后投影；正常交付仍为 true。不是生产审批、外部撤销或正式资格证据。
- 包 `distillflow-personal-cloud@0.60.0`：87 文件，1,005,167 B，SHA-256 `8ec93e8785a6db76bb75e6227aa7aa68429b5dfadb3b4d316018af95c1b96988`。未公开。
- 本轮此提交没有失败重跑；Linux 平台跳过如实保留。
