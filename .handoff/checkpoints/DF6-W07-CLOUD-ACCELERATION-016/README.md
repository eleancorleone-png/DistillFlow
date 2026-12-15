# W07 R16：本轮交付与正式边界

沿用 [R14 冻结矩阵与免重建清单](../DF6-W07-FULL-ENGINEERING-ASSET-AUDIT-001/README.md) 及 [R15](../DF6-W07-CLOUD-ACCELERATION-015/README.md)。本轮只整改候选及固定验证流程；没有改冻结契约、重做审计、新建槽、跑正式 NC05、重试旧案、部署真实角色、启动真实采集或访问 Owner 原机。**正式验收新增关闭 0 项。**

| 工作线 | 实质工程增量 | 仍未证明 |
|---|---|---|
| Q04 provider | 控制端在已有 guard 的六个读点核验被借持的进程、线程、SQLite 主库同一打开对象、FileID、连接与事务态。保留静态、强制独立的 authority loan 入口及用时保护栅栏；没有运行时查找或默认允许。 | 真实独立且认证的 authority loan、拒绝和退役、实际用时保护栅栏、server snapshot/retire；executor 的登记持有/复查、保管读 lease 持有/复查和 registrar 根需实际适格实现与绑定。 |
| Q04 发布图 | 核对确切、各自独立的角色对象/符号闭包；观察候选加入对原持有 Job 与三个进程引用、创建身份、过期及一次终态的核验。 | **没有三角色无测试桩可发布的正向链接**。已在托管 Windows 实证的无入口观察组件链接不等于独立观察者启动、合格 W.arm/保管或产品发布。controller 和 executor 负链分别是不同图，不相加计缺口。 |
| Q02 作用前边界 | 在复用 R15 producer 前，给已知普通运行工件发放一次本地写预算；把数据、受控回执和传递投影计入，耗尽、重复、失败都不改走 Python 旁路。 | 受控数是 9,631 B；Linux 测试还预留 326 B OpenSSL 临时 DER。非文件系统/设备总流量或真实 ETW 全产物上限。不能从按文件大小停止、环形保留或轮换推导原合同硬上限。见 [Microsoft 模式原文](https://learn.microsoft.com/en-us/windows/win32/etw/logging-mode-constants)。 |
| Q02 恢复与终态 | 区分还未耐久绑定、本地对象已绑定、STOP 意图无回执、普通文件已关闭未终态、含单独隔离回执的终态。七处 owner 退出切点后仅做读回；沿用既有 CAL STOP 返回分类。 | [MORE_DATA 等 API 返回](https://learn.microsoft.com/en-us/windows/win32/api/evntrace/nf-evntrace-controltracew#return-value) 刻画的是可能的实际作用，不是冻结终态。真实 P2/C1/D3/S1、重启后受保护同代手柄和日志耐久性、独立回执未证；缺尾和响应丢失不允许重复 STOP。 |
| FILE | 明确拒绝非精确匹配的 broker 角色回执；E1 对照绑定角色和根世代。新增在保持 R15 正值与旧 exit 22 的前提下对 BR003 读态、BR004 签名格式和 R9 持有校验、R15 载荷做只读关联。 | 可复用正式接入骨架，不是实际 BR004 DLL 已联通或角色完成部署。独立保护端、对象连续、当前授权源/独立签发和保护回读、同代真实正损失均需实证。BR003 两个读面不是原子跨角色事务；实际对象与密钥独立性由入口提供者证明。仍 HELD。 |
| Q01 | 未重做 VFS。核对公开 D1 五个静态边界、历史 G16 符号记录与现有候选实际 ABI；保留真实临时 DB 隔离回归。 | 现用私有 q15/q16、真实 G16 装载/写入器与 guard、获准的实际 ACK/独立物理计量缺合格输入。可访问公开源码不足以继续精确绑定这些口，未猜 ABI、未发包。 |
| RT | 在现有原始比较加独立关联的 START 返回标号及 QUERY 进入/返回标号，拒绝晚到/错位/错代，原始 0x400100 与 0x100 不归一。 | 标号不是成功 StartTrace 或实际同代活句柄的证明。实际入口、独立观察、真实自然排空及正 RealTimeBuffersLost 仍未取得。旧回归和两个合法 STOP/ProcessTrace 重叠序保留。 |

## Q04 历史裁决建议

[可核实的 A/B/C 全文](q04-history-resolution.md) · [机器可读专项回执](q04-history-resolution.json)

- **A 优先**：原始证据不必集中于某一既定文件，只要独立、权威、同谱系同切面、覆盖完整且零悬项的替代组合能够证明原主张。现没有新增合格来源，因此旧案保持 UNKNOWN/HOLD。
- **推荐 B＋C**：若 A 无法使用，单独为明确的未来范围建立资格，而不是追认旧案。必须能用独立证据界定旧权限、在途与目标作用点的全集，证明持续撤销、无可用旧租约/排队动作、旧新作用双向不干涉且防回滚。当前只通过隔离反例检查，不具备正式采用或运行资格。
- **最小批准事项**：在独立隔离证据齐备后，仅针对 W07 个人版 Q04 前瞻范围，批准以该独立资格档案替换“先解旧案”这一前瞻入场要求，并明确仍按原安全、证据及执行许可。本轮未变更契约，也不建议现在批准运行。无界外部旧作用风险未排除时继续 HOLD。

[实际回归](regression-results.json) · [固定输入与作业](integration-receipt.json) · [工程增量](engineering-delta.json) · [剩余缺口](remaining-engineering-gaps.json) · [冷复审](independent-review.json) · [原机接续](original-host-resume-plan.md) · [八维评价](self-assessment.md)


## 固定构建与实证

- DEV `8c1985083a6890fe8b27f048388d29a4e90cb73b`，FILE `9614e958635f96224b3afe80d98f85e420347082`，CI `31355f1fc8e06c7f87e26a5ad1a5b9c3a46f9440`。固定清单 **232 项**（DEV 177、FILE 55），SHA256 `0fbcaecd1493ca8607aac83ed2d8f71bb36856be36ed853b21481ed0005b30c5`。
- 首跑 [49522567673](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49522567673) 24/25，唯一失败是归档工作流误改复用脚本名，非产品源缺陷；后继只还原一行路径，再用完全相同源码/清单整套重跑。
- [最终标准托管 Windows 作业](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49523314088/job/152468248194) 结论：**success**。本地及托管回归分别记录，固定最终两平台的 31 个统一分组逐项一致（保留 R15 的 28 组），不是去重用例数。
- [重建入口](../DF6-W07-CLOUD-ACCELERATION-002/offline-replay/)：固定 dev/ 与 file/ 作为并排目录，使用 `candidate_pack_r16.py --export` 后 `--check`。仅源码 ZIP；SHA256 `f631e9046819d94aebdc5dc4d22b42299cb635e34e5c6b2dc102be640be73872`。可用构件及过期日期见机器回执，不是安装包或合格发布角色。
