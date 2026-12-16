# DF6-V1-CLOUD-EDIT-TRANSACTION-003 · 已安装编程流程（独立复审修订）

只在原仓 `eleancorleone-png/DistillFlow` 工作。从 `f0fb1593e2859dec32df28a3a24c052cdbcb22e8` 与 [四项成功的云端运行](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49921090911)起步，固定提交、运行与归档摘要；若接续时有合法更新，只核验增量，不覆盖。独立分支使用 `work/v1-cloud-edit-transaction-003`。记录实际模型、思考强度和工作环境，未知就标未核实；优先不额外付费资源。读取受控 A–F、PRD V1.0、013-P1 及云端范围记录，原机只在最终 V1 成品落地时使用；R51 工程同样云端接续，不进入历史原机工作。

本轮唯一目标：普通用户从验证后安装的包跑通一条固定公开合成用例。`prepare/preview` 已可用，保留现成入口；同时先核对如已有同等产品实测则复用，不重做。只补已安装产品实际缺的入口，复用 `PatchTransaction.preview/execute/status/recover`、`patch_test_policy`、现有测试与状态库。导入固定公开合成提案，优先复用 `test_patch_transaction.py::test_verified_and_repeat_status_only` 的 `half` 场景，与本次请求、已批准源文件字节及固定测试策略绑定；展示经现有逻辑复核的差异，由操作者分别显式提供应用与测试批准摘要后，才在一次性隔离事务副本应用并运行固定合成测试。普通 PREVIEW 不等于 PROPOSAL_READY；不可伪造模型回执、生成自批准或把 CI 合成批准冒充独立授权，不开放任意命令、输入代码路径、模型或网络交易。若必要条件不可合规复用，保留限制并提出最小替代，不另建引擎。

验收：缺失或错误批准不创事务、不变源文件；原 SHA-256 前后一致；基线至少一项真通过和一项真失败，候选全部通过；新进程只读回读同一事务 VERIFIED、release=false，不重复应用或跑测试。由产品外的 CI 检查器独立核对并归档源、固定提交、run/attempt、包和 fixture 摘要、intent 摘要及两阶段判定。重跑原四项适用产品回归（Linux 归档安装、Windows staged、实际普通用户安装运行、Windows 全原生回归）。如当前实证重新转红，先处理第一个未在途解决的 Windows 阻塞，暂停该新增入口，不以管理员/跳过/降标准换绿。禁止真实模型/真实数据、OD02、额外费用、部署发布、降低安全约束、正式 W07/W08/V1 状态变更。按 A 做独立评价，按 C 生成、独立冷复审、归档并回读后续提示词。

冷审修订：只复用 half 夹具与预期，不复制原单测 `invoke(args, plan)` 把 plan 摘要直接回填 execute 的捷径；安装路径必须由独立操作者明确提供双批准。无批准、错摘要或越界不得创建事务或写入。禁止联网指产品执行阶段，Runner 可以从公开原仓检出固定提交。
