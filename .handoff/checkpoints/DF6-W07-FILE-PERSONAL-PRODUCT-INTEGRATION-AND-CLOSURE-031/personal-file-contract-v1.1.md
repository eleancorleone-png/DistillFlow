# DF.W07.FILE.PERSONAL.LOCAL-CUSTODY/1.1

本版适用于经授权的 Windows 单机普通 FILE 产品保管和完整取回。继承 R30 的 P1–P7，包括显式准入、事务效果、UNKNOWN/HOLD、恢复边界和独立验证。依据 Owner R31 §0、§5–6、§11 与治理 E 规定落地，不改变 PRD V1.0 本身或追认历史。

|新增或澄清|现行要求|
|---|---|
|P8 产品调用与结果|必须由 DistillFlow 已有包的工作区/命令/结果路径进入，自动调用固定 R30 本地交付引擎。用户明示新任务并批准绑定项目、原件摘要和字节数；真实本机权限不能由历史 fixture 冒充。正式输出可追溯同任务收据；完整取回必须读回实际字节并校验，不使用输出预览或 CLI 形状冒充。|
|P9 本地可核验效果与拒绝|产品响应的结果状态、任务/项目、完整字节数及摘要须可用独立读回复核。未知、绑定冲突、未授权、跨项目或未登记者不得打开源或生成效果。已交付可只读对账和重新取回，不重新派发。已知恢复只读，可信本地最新状态假设不变。|
|P10 计量分层|实际 Token（输入/输出/缓存）、真实成本、失败/重试归属和本地资源观测继续是 V1 的产品需求；未派发模型时该调用的模型计量为 NOT_APPLICABLE，不产生假成本；无观测时 UNKNOWN 或未测，不把逻辑字节数解释为物理 I/O。普通 FILE custody 不承诺 ETW 计量：未观察的覆盖 UNKNOWN、LogBuffersLost=null、measurement_qualified=false。|
|P11 验收边界|独立核对固定版本、原机产品入口、新任务正常保管、完整取回、错误边界、竞争或丢回复复核及已知恢复保持只读。旧 ETW 正丢失/STOP/受保护 ETL 验收不再作为此 FILE 产品交付的门槛，按历史/增强范围保留，绝不宣布通过。整套 V1 的真实运行 Token 验收另行核实，合成 Ledger/Meter 不可当作实际 Provider 证据。|

本轮提出的替代是**产品效用的范围明示**：保留数据准确性、项目边界、即时结果和真实计量需求；不强制为证明普通文件保管而人为制造 ETW 正丢失或部署独立锚。无合格 native 来源，不得输出 0 或 FULL。不得误把同机复核当不同信任域；连续库被未披露写回旧快照的 R30 反例仍成立。

[上一版 1.0](../DF6-W07-FILE-PERSONAL-CONTRACT-REDESIGN-AND-CLOSURE-030/personal-file-contract-v1.md) · [固定旧计量语义](https://github.com/eleancorleone-png/DistillFlow/blob/3daba4eecdbe63f28aa1fcb8b94016ad41ec866e/.handoff/evidence/recovered/DF6-W07-MEASUREMENT-DESIGN-REMEDIATION-R3.yaml#L1461-L1470)

## PRD 依据及未被撤销的要求

依据 2026-12-03《DistillFlow PRD V1.0 — 正式需求基线（产品决策已确认）》§05 FR-03/05/10/12/13、§06 DEV-04/06、§07 NFR-02/08/09、§15 变更记录。FR-05 保存/恢复原始内容；FR-12/13 要求文件管理、隔离、最小权限、操作留痕、备份与恢复。DEV-04/06 是真实结果和可恢复项目连续性。FR-03/10 直接要求真实或校准的 Token、实际调用开销、失败成本及资源计量；原 PRD 没有规定用 ETW、正丢失或特定 STOP 证明普通 FILE。NFR 留痕和预算约束仍保留，由适用产品子系统分别验收。一次原件取回不等于全项目灾难恢复通过。
