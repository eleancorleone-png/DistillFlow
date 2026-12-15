# Q04 历史处置：保留旧案，只审未来资格（R16 提案，未生效）

**结论：不必证明每次开发尝试都成功。** 按现行规则，原谱系仍必须能证明适用范围内没有未决作用。失败但有权威终态的尝试可以对账，不等于从未尝试。现有材料没有证明曾经存在一份遗失的 NC05 原件，也没有证明从未发生作用。三项计数（尝试、效果、未决）均为未知，旧案保持 `UNKNOWN/HOLD`；不得重试、重登记、清理、换标识重放或追认。

推荐有合格新来源时优先走 A；当前并行推进 **B 的技术论证 + C 的限定条款提案**。B 能否真正隔离，尚须独立证明。本轮只能把提案交 Owner 审议，不能据此激活任何入口。所有引用的固定版本、行号和 SHA-256 见[机器回执](./q04-history-resolution.json)。

## 1. 欠缺的事实与当前风险不是同一件事

- [R15 核实范围](https://github.com/eleancorleone-png/DistillFlow/blob/8b01a05e38f56a9e2c9c1f19b3f63ec66f5c97dc/.handoff/checkpoints/DF6-W07-CLOUD-ACCELERATION-015/q04-history-check.json#L112-L132)及 [R14 分类](https://github.com/eleancorleone-png/DistillFlow/blob/8b01a05e38f56a9e2c9c1f19b3f63ec66f5c97dc/.handoff/checkpoints/DF6-W07-FULL-ENGINEERING-ASSET-AUDIT-001/lanes/Q04.json#L3165-L3262)：不同批次的启动、回滚、未启动、托管夹具各自有效，但不能拼成跨批次零作用证明。R16 没有收到新的合格原始来源，未再扫描旧档，未访问受保护材料。
- **历史事实**：缺失时间线、原对象、原终态，只能导致旧范围不可认证；不能预设已出险，也不能预设安全。**现实风险**：若旧租约仍可用、恢复可重启任务、旧句柄仍能写、队列会延迟交付、不同名称指向同一效果或未来角色可改旧证据，就可能造成重复作用、混淆归属或破坏独立性。这些风险目前均未实证消除。若历史效果可能涉及不能隔离的外部义务，换环境也无济于事。
- [R3 原要求](https://github.com/eleancorleone-png/DistillFlow/blob/8b01a05e38f56a9e2c9c1f19b3f63ec66f5c97dc/.handoff/evidence/recovered/DF6-W07-MEASUREMENT-DESIGN-REMEDIATION-R3.yaml#L1472-L1481)是登记、观察、保管、防篡改、独立封存和计量解析的独立性。[个人版入场规则](https://github.com/eleancorleone-png/DistillFlow/blob/8b01a05e38f56a9e2c9c1f19b3f63ec66f5c97dc/.handoff/checkpoints/W07-personal-commissioning-admission-R1-20261212.json#L41-L58)及[同谱系裁决](https://github.com/eleancorleone-png/DistillFlow/blob/8b01a05e38f56a9e2c9c1f19b3f63ec66f5c97dc/.handoff/checkpoints/W07-Q04-HISTORY-CUT-DECISION-20261214.json#L5-L50)加入针对未知结果的保护，没有依据把某个历史文件名说成 V1 目标。公开条款不能代表已逐页核验私有 V3；变更前须核对适用的控制原文。

## 2. A：原规则内可行，证据未到

可替代的是文件载体，不是其承担的证明。不同合法独立原始记录若能联合证成[原来源契约](https://github.com/eleancorleone-png/DistillFlow/blob/8b01a05e38f56a9e2c9c1f19b3f63ec66f5c97dc/.handoff/checkpoints/W07-Q04-FIRST-REGISTRATION-GAPS-R4B-20261214/prior_source_contract.json#L32-L95)的全部事实，可按现有路径审查：同一 owner/host/operation，跨启动、版本、登记世代和存储，覆盖最早可能请求（含 PENDING 前），具备原始持久受理记录、独立抗回滚最新头、鲜活挑战与同步撤销切面。还须完整覆盖、零未决，且二选一：

1. 权威证明没有请求、没有效果；或
2. 确有尝试时，回验选定原尝试：原持有对象、世代、实际 OS 终态、原处置、保管与独立观察一致，其他尝试均已对清。

[R4b 一致性规则](https://github.com/eleancorleone-png/DistillFlow/blob/8b01a05e38f56a9e2c9c1f19b3f63ec66f5c97dc/.handoff/checkpoints/W07-Q04-SPLIT-CLOSURE-AND-JOINED-READ-20261214/owner-action-card.json#L38-L53)不接受重建的过去、空库、局部搜索、仅摘要相符、Owner 声明或未来封存倒填；对账本身从不授予当次权限。无新来源时停放旧案，不重复搜索。

## 3. B：安全上有条件成立，现行只准离线研究

证明对象从“过去发生了什么”改为“无论过去发生了哪些可能的作用，它们都不能影响或被未来范围重放”。只有在**不知道完整轨迹却能独立界定全部可能影响的保守上界**时，这两者才能分离。需要覆盖以下反例，不能仅由实验未复现来排除：

1. **旧能力和效果全集**：由不受候选控制的来源界定所有可能旧执行者、代理、排队任务、恢复镜像、存储、写目标、别名、授权和外部效果。按实际对象与业务效果键判定，而非新版本号、路径、账户或数据库名。上界不能成立、出现不可逆且可能重复的共同效果，B 即不可用。
2. **独立验证隔离已生效且可持续**：旧能力在所有作用点被持续拒绝，撤销世代和拒绝下限不能与旧备份一同回滚；核对旧写句柄、子进程、延迟 I/O、队列与租约已失效或静止。仅进程退出、空 Job 通知或发出取消请求不够，参见微软 [Job Objects](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects) 与 [CancelIoEx](https://learn.microsoft.com/en-us/windows/win32/fileio/cancelioex-func)。这不是授予清理、撤销、停进程或改策略的许可。
3. **双向不干涉**：旧域不能写入、驱动或冒充未来域；未来域不能读用旧授权、复用旧目标、重发同一操作或破坏旧案和保管链。共享上游代理、跨域可写路径、共同外部效果须排除或以可复核的强制分区证明切断。仅新增候选、换主机或换标识均不足。未来范围的独立证据从它的首个可能请求开始，不能把旧案当作新范围的空历史。
4. **失效规则**：在首次受理前、使用时及终态保管全过程保持受保护的拒绝边界；恢复、撤销漂移、迟到作用、证据断链或新发现旧风险均暂停未来作用，仅按既有权限保全和只读核对。不得在重新命名后反复申请同一不明操作。独立复核和 Owner 决定不能消除未知历史事实。

### 可执行增量与反证范围

[离线比较器](../W07-Q04-FIRST-REGISTRATION-GAPS-R4B-20261214/future_isolation_r16.py)复用 R4b 的 `preparation.inspect`、规范散列和拒绝结构。只处理合成投影，以分离的复审摘要绑定旧 UNKNOWN 包、未来范围、清单、撤销及挑战。对两次观察求旧域和未来域的传递影响闭包，检查间接共享效果、共同代理、未分类资源、旧活动、世代下限回退、跨切面与清单漂移。即使无反例，最强返回仍是 `HOLD_SYNTHETIC_DISJOINT_MODEL_ONLY`。它不签发、不登记、不写旧账、不产生 R4b 阴性证明。

[测试](../W07-Q04-FIRST-REGISTRATION-GAPS-R4B-20261214/test_future_isolation_r16.py)含循环图、跨域双向路径、同效果异名、确认时迟到的写权限或回滚等。不能由两次采样推出持续隔离，不能靠摘要验证凭据、来源完整性、真实权限和时间。模型中节点、边数、测试时钟及世代值只是有限合成输入约束，不是新增冻结条件。真实隔离执行与独立证明均未成立。

## 4. C：需要一次窄范围正式裁决，不是审批旧案通过

现行[裁决](https://github.com/eleancorleone-png/DistillFlow/blob/8b01a05e38f56a9e2c9c1f19b3f63ec66f5c97dc/.handoff/checkpoints/W07-Q04-HISTORY-CUT-DECISION-20261214.json#L5-L50)只允许独立实验，且[登记顺序](https://github.com/eleancorleone-png/DistillFlow/blob/8b01a05e38f56a9e2c9c1f19b3f63ec66f5c97dc/.handoff/checkpoints/W07-Q04-GENUINE-SOURCE-FIRST-CAPTURE-R2-20261214/source-intake.json#L71-L104)以历史对清为先决条件。若希望 B 可用于**未来个人版资格**，须明确变更 [current_scope_authority_and_history](https://github.com/eleancorleone-png/DistillFlow/blob/8b01a05e38f56a9e2c9c1f19b3f63ec66f5c97dc/.handoff/checkpoints/W07-Q04-ACCEPTANCE-CLOSEOUT-CHECK-20261214/gate-matrix.json#L20-L40) 在该新范围的入场依据及其对未来证据的承认方式（R14 定位 [Q04-L01](https://github.com/eleancorleone-png/DistillFlow/blob/8b01a05e38f56a9e2c9c1f19b3f63ec66f5c97dc/.handoff/checkpoints/DF6-W07-FULL-ENGINEERING-ASSET-AUDIT-001/frozen-acceptance-matrix.json#L1520-L1538)、[Q04-L08](https://github.com/eleancorleone-png/DistillFlow/blob/8b01a05e38f56a9e2c9c1f19b3f63ec66f5c97dc/.handoff/checkpoints/DF6-W07-FULL-ENGINEERING-ASSET-AUDIT-001/frozen-acceptance-matrix.json#L2140-L2158)，这些编号本身不是契约）。建议新设版本化附款，而不是改写旧案或松动原核验器：

> 仅针对列明边界、摘要和有效期的未来个人版 Q04 资格评估，本附款不得改变旧案 UNKNOWN/HOLD、复用其操作或权限；旧案仅能依原 A 路径凭合格独立证据另行裁决。若独立复核已证明 B 的风险全集可界定、持续封锁及双向不干涉生效，且新范围自身从首个可能受理起满足完整原始证据要求，可单独审议新范围的入场与后续资格，不再以旧范围历史对清作为该未来范围的唯一前提。不成立或发生漂移即保持 HOLD。此附款不确认任何旧终态，也不授予实际操作权限。

需保留原始裁决及独立技术复审、适用原文比对、提案摘要和 Owner 明示决定。当前**只能审议原则，不能批准技术条件已成立**。不得把“研究获准”解释为正式修订。此建议仅影响 W07 个人版 Q04 的前瞻资格承认；不建议修改 V1 功能、安全目标、其他工作线或未来独立验收要求。若适用原文禁止该例外，须先解决明确冲突，不能自动生效。

## 5. 仍不可省略

依[当前顺序](https://github.com/eleancorleone-png/DistillFlow/blob/8b01a05e38f56a9e2c9c1f19b3f63ec66f5c97dc/.handoff/checkpoints/W07-Q04-ACCEPTANCE-CLOSEOUT-CHECK-20261214/contract-source-review.json#L4-L11)与[原有角色及限额](https://github.com/eleancorleone-png/DistillFlow/blob/8b01a05e38f56a9e2c9c1f19b3f63ec66f5c97dc/.handoff/checkpoints/W07-Q04-SPLIT-CLOSURE-AND-JOINED-READ-20261214/owner-action-card.json#L54-L123)：闭合无测试桩提供层及受审发布映像；完成 A 或正式批准的 C 加独立 B 实证及新范围自身的历史义务；真实独立角色、受保护登记、配置、撤销、精确对象、K.ready/W.arm 与一次性授权；另批[普通账户无编译 NC05](https://github.com/eleancorleone-png/DistillFlow/blob/8b01a05e38f56a9e2c9c1f19b3f63ec66f5c97dc/.handoff/checkpoints/Q04-NC05-only-owner-disposition-R1-20261213.json#L18-L37)三代、12 槽、9 对象、独立原终态及清理；之后再单独审批冻结 11 命令 Candidate、[全编译树写入约束](https://github.com/eleancorleone-png/DistillFlow/blob/8b01a05e38f56a9e2c9c1f19b3f63ec66f5c97dc/.handoff/checkpoints/W07-personal-commissioning-admission-R1-20261212.json#L77-L105)、原机集成、独立复审和 Owner 终裁。B 若不成立且 A 证据不足，保持限制，不能以签字或新实验掩盖同一风险。
