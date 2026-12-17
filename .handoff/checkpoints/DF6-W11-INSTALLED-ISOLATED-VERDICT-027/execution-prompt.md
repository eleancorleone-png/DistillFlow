# DF6-W11-INSTALLED-ISOLATED-VERDICT-027 · 让隔离测试的终态与逐项观测一致

在原 DistillFlow V1 修正已装 Windows 公共合成 `half` 事务的一处判定缺口。继承 DF-PROMPT-WORKFLOW-001、有效 A–G、DF-PHILOSOPHY-001、PRD V1.0 FR-11、013-P1 W11、013-P2 `11.decision` 及 Owner 最新云端范围。026 归档 `dad18129654c55bf863011a4c60f7e6a45433bc0`，产品 `191d9a3f47721467d6ffd4937dc491d38811ce7f`（0.22.0，Run 49961657485）。按 C §13 核实归档与本定稿固定回读；核对 AEM 覆盖、实时 dev-handoff、同版 STATE/global_state、NEXT_TASK、AGENTS 与相关增量，保留更新成果。提示词不授新权。

**修正实际判定，不重做测试器。** 191d9a3f 的 `patch_test_policy.run_policy` 正常按观测计算；`patch_transaction._verdict` 已查双臂源码和策略摘要及统计，却未复核观测与标签。017 的 `personal_fixture_cli._fixed_report` 仅保护旧结果建议，不覆盖本次执行和终态回读。此为静态发现，不表示曾有真实误判。

- 复用现有隔离事务、双批准和固定入口。只在固定夹具范围，以 `_half_fixture()` 的同版内置源、候选及冻结策略核对原意图、摘要和两臂回执；不得用回执自带预期、可变索引或重新批准替代。优先共用现有 `_freeze`、`_result` 语义及 017 严格形状约束，不引入反向 CLI 依赖。逐项核对顺序、精确类型、观测、布尔标签及汇总。只有基线 [2,2] 的一过一败与候选 [2,3] 的两过均成立且原检查通过，才可 VERIFIED。不得硬填观测、改旧格式、扩大通用 SDK 或削弱 017。
- 执行中矛盾、缺证、超时或不明不得当作确定 FAIL；保留现有 HOLD、有限隔离补偿及确定失败回退语义，不重试。终态 `fixture-status`、`fixture-recover` 和同事务 `fixture-execute` 重入只读，不重跑、不改写；不可核验的 VERIFIED 返回 HOLD，无交付路径，不冒称已恢复。非终态恢复仅按原授权补偿。原项目不变，始终 release=false。
- 在已有单测及 `tools/check_personal_cloud_half_transaction.py` 补针对性回归：正例用实际受限子进程；新建隔离合成测试中，覆盖摘要和计数正确但观测与标签矛盾、错序、缺项、类型混淆、错绑定及未知，区分首次判定和终态回读。保留有效终态兼容性、无重跑断言和文件不变证据，勿把文件快照当进程遥测。不新增产品注入入口、不改历史证据。只用 GitHub Actions，同提交同包 Windows 普通用户实装与 Linux 非 root 实装、可移植回归；如实记录失败、平台跳过和未验项。

仅是 W11 合成决策的局部改进，不证明独立来源、保管、完整 W04/W06 绑定或 11.live。禁止任意代码、真实项目/模型、外发、原机、付费、OD02、发布及正式验收；U 门、E03/E04、W07–14 正式状态、历史 UNKNOWN 和阶段七不变。按 D 动态分工，遇等效实现直接复用，需越权则局部 HOLD；依 E/G 纠偏并保留证据。按 A 八维自评与新席独立冷评，实质缺陷修正复验，B 依条件；按 C/F 固定回读产品、日志、限制、导航及 AEM，接续最有价值的下一项。
