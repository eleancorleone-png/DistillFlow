# DF-WORKFLOW-CLOSURE-001 · 主控 Chat 复审入口

修复基线 dev-handoff `22110d5b78bf1bc638db7d46772b5098c9e6483d`。独立分支 `fix/df-workflow-closure-001`。工作线 `work/w11-sealed-third-reader-137` @ `f63eaccd1d74cffbbd780ef00f337cb0bdb53a84`。按远端活动与作业识别工作线，未读取 Dot 私人会话或未推送内容。未操作产品分支。归档分支与工作分支是不同代码线，勿把本分支直接并入产品工作线。正式归档生效需要主控核对后在 Owner 授权下接入 dev-handoff。未触发正式验收或新的产品作业。

## 能证实的范围

| 领域 | 结论 | 依据与边界 |
|---|---|---|
| AEM 历史身份 | PASS | Git 原件、双索引、提交对象、工作分支祖先检查、五种反例和 13 项旧待核验义务见 [Windows 日志](windows-tests.txt)。133/134 仍 HOLD，加入候选仅解决关联，保留 needs_reconciliation。 |
| STATE 与 NEXT_TASK | PASS（固定快照） | 在 `3e097d813c55f562711b863b431b38e93a796027` 从证据生成双文件，提交 `02e5334aba4e4b71a2c43dbc2043afbca7b049d4`。重放同一输入返回 NO_CHANGE，后续 check 重算。自动检查已接现有 prepare，写回需 Dot 或归档器调用 sync 并同次提交。线上未合并。 |
| 137 评价与交接 | HOLD | [回顾席](retrospective.md) 与 [改稿席](prompt-review.md) 实读了原作业。[原草稿](draft.md) 和 [修订稿](next-execution-prompt.md) 是这次的回顾材料。未见当轮冷评、自评、改稿轨迹或平台独立凭证。 |
| Dot 自主闭环 | HOLD | [选题依据与排除项](decision.json) 和可重放入口已提供。未观察真实 Dot 调度、当轮会话隔离及新工程动作。工具不启动会话，不由名字推断独立性。 |

### 根因与边界

- 旧任务 105 留在 NEXT_TASK 顶层，成对 current 指向 129，归档导航指向 137，准备项仍称未开始。129 是既有固定产品在托管 Windows 的有界选取验证，132 是另一路原机离线合成生命周期。两者均不证明实时保管。131/133 的 UNKNOWN 不重放，134 的回滚失败不能证明隔离，135 缺普通保管通道。136 原始 WIN87 与纠正版首帧成功分别保留，纠正结果没有退出后回读证据。
- 133/134 的 task_id、目录和回执路径一致。旧 claims 只识别 candidate_commit、product_commit 或嵌套对象，漏掉字符串 candidate。通用失败标成 task_mismatch。历史 latest 索引没有候选，strategy 仅扫描 w07。现在用回执顶层 SHA、work_branch 或 branch、成对索引、内容摘要及 Git 对象，严格拒绝冲突。读取时 Git 分支归属单独验证，AEM 不以浮动分支替代候选。
- 133 实际观察候选 f8eb9afc，首次草稿 6b22d0b5，未启动宿主 80f71690，旧安装版 f093d918。README 的宿主 SHA 不指向观察作业。134 README 和回执均指向 2b184d2f。完整 SHA、回执摘要、工作分支及索引在日志与 STATE.latest_cloud_observer_component、latest_host_isolation_probe。
- 136 有独立评价的文字及 137 提示词，评价称实读作业，允许核验事实，不能核验当时的访问权限、共享上下文、结论暴露或席位轮换。137 原始结果是准备期 HOLD。后续诊断在更早阶段停止，两者分开定位，不能确定同因。接续仅为不触碰账号、真实 ACL、付费或旧作业的离线诊断候选。若同线已有新动作，废止旧候选。
- 选题与评语由模型作专业判断。工具复用模板、消除过期指针、核对依赖和分席材料、过滤历史重复并提供恢复入口。没有后台调度服务。GitHub 归档分为固定证据、双文件、派生包的连续提交，正式交接仍须远端回读。原平台无法证明当轮独立性时保留缺口，禁止补签。无新增费用或需 Owner 日常代办的事项。

## 原始运行定位

行内为 GitHub Actions Run / Job，历史原件按仓库 actions/runs/RUN/job/JOB 读取。见[逐行日志摘录](actions-excerpts.json)，仅含公开必要行。历史产品原件仍在各自 checkpoint。以下均未重跑。

| 工作 | 运行 / 作业 | 范围 |
|---|---|---|
| 原归档 | [50600296305 / 156133467861](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50600296305/job/156133467861) | Ubuntu，PACKET_BLOCKED |
| 129 | 50574458306 / 156053589153、156053588817 | 托管 Windows 与 Linux，按回执 |
| 132 | 50596760586 / 156122454357、156122454379，50596884057 / 156122826756 | 兼容修复回执，原机另见同号历史 checkpoint |
| 133 | 50580548870 / 156072518428 | 托管 Windows，第二组终态 UNKNOWN |
| 134 | 50581869402 / 156076609422 | 托管 Windows，HOLD_ORDINARY_ROLLBACK |
| 136 | 50599423725 / 156130715256，50599601061 / 156131268718，50599611429 / 156131302056 | 托管 Windows，首试、守卫、纠正 |
| 137 | 50600177141 / 156133102986，50600630735 / 156134515719 | 托管 Windows，fixture_provision 与 role_provision |

## 测试与复查

本次代码测试均为本地 Windows，Run ID 与 Job ID 不适用。未运行新云端或 Linux 作业，未验证真实原机生命周期、部署、模型调用或产品验收。完整命令、版本和输出见 [windows-tests.txt](windows-tests.txt)。Python 3.11 使用 jsonschema 4.23.0 与 PyYAML 6.0.2 测试依赖。最初环境缺 jsonschema，补齐隔离依赖后复测。第一次变异测试把对 133 的请求提前返回，未实际变异；已改为明确选取上一包的待核验原件并重测。没有改旧测试预期。

- 从仓库根运行 `python -B -S .handoff/checkpoints/DF-WORKFLOW-CLOSURE-001/verify.py 60d5c387da94f12a32ec2b14734bedcc31c779a5`，需完整 Git 镜像及工作引用。回读真实快照，并仅在内存中注入五项异常。AEM 持续保留 19 项待核验，13 项上期记录的原始固定点、摘要均不变。
- 同步命令为 `python -B .handoff/governance/prompt-workflow/handoff.py sync 3e097d813c55f562711b863b431b38e93a796027 .handoff/checkpoints/DF-WORKFLOW-CLOSURE-001/decision.json`。只在该来源的隔离干净工作树执行。复审使用 check 及上述只读 verify.py 即可。入口与缺席规则见 [提示词流程](../../governance/prompt-workflow/README.md#round-sync)。
- AEM 使用 `python -B -S tools/aem_refresh/driver.py .handoff/model-tools/df-aem-001/r1 prepare --git-dir . --expected-head BASE --source SOURCE --tool TOOL`。BASE 见首段，SOURCE 与 TOOL 见 [派生清单](../../governance/prompt-workflow/aem-facts-meta.json)。清单中的 dev-handoff 地址指正式目标，修复分支上的产物只覆盖其 SOURCE。
- `git diff 22110d5b...HEAD` 复核全量差异，`git log --reverse 22110d5b..HEAD` 复核父链。材料提交 3e097d81，双文件 02e5334a，最终固定工具 60d5c387。派生包提交只含下列三个派生文件，最终提交以远端本分支固定点为准。

## 修改明细

下表 A 表示 .handoff/model-tools/df-aem-001/r1，P 表示 .handoff/governance/prompt-workflow，C 表示本 checkpoint。

| 路径 | 内容及原因 | 兼容性 |
|---|---|---|
| A/aem002_delta.py | 严格解析标量候选、分支别名、纠正回执及执行状态 | 兼容原对象格式 |
| A/aem002_history.py | 展开已绑定历史候选，拒绝错绑 | 保留原遍历预算 |
| A/aem002_evidence.py | 标明 corrected-integration-receipt 证据类型 | 新增识别 |
| A/aem002.py | 区分错任务和非法候选诊断 | 失败仍阻断 |
| A/strategy.py | 双索引内容与状态漂移检查 | 旧快照可读 |
| A/test_aem002_binding.py | 字段冲突与准备门回归 | 新增测试 |
| .handoff/STATE.json | 本轮执行、证据摘要及全局导航 | 保留历史与正式门 |
| .handoff/NEXT_TASK.json | 分离执行结果和未启动候选 | 保留成对字段 |
| .handoff/AGENTS.md | 标明真实入口与开工证据 | 沿用 C |
| P/handoff.py | 固定输入、选题过滤、同步和只读接续 | 不替代现有模板 |
| P/test_handoff.py | 验证错席、缺项、过期及重放 | 新增测试 |
| P/workflow.json | 注册原流程入口 | 增量字段 |
| P/README.md | 参数、归档与失败恢复 | 沿用既有归档器 |
| .handoff/model-tools/v1/source/df_tool_registry/README.md | 更新调用指南 | 兼容原索引 |
| .github/workflows/aem-archive-prepare.yml | 固定新工具和交接检查，避免继续调用旧解析器 | 原分支和触发条件 |
| P/aem-facts.json | 重建机器事实和待核验集合 | 派生包 |
| P/aem-facts.md | 同一固定点的可读摘要 | 派生包 |
| P/aem-facts-meta.json | 绑定上述字节与旧覆盖点 | 派生包 |
| C/actions-excerpts.json | 公开原始作业行 | 新增摘录 |
| C/decision.json | 汇集真实依据、候选取舍和未核实项 | 新增轮末输入 |
| C/retrospective.md | 事后评价与局限 | 非历史补签 |
| C/draft.md | 保留起草席原稿 | 新增 |
| C/prompt-review.md | 留存另一席独立修订意见 | 新增 |
| C/next-execution-prompt.md | 可接续候选原文 | 未派发 |
| C/verify.py | 复现关联、连续性、冲突与状态门 | 只读 |
| C/windows-tests.txt | 本地测试原始输出 | 新增 |
| C/workflows.md | 按实际触发与用途清点 | 未禁用历史分支 |
| C/README.md | 复审导航与兼容清单 | 新增 |

aem002_pending.py 与 aem002_refresh.py 原有保留义务、发布前检查和回读接口继续使用。详见[工作流明细](workflows.md)。
