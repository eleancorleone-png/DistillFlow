# Q02 四路线：技术判断、成本与适用范围

对照 [R3 原始 Q02 能力与证据](https://github.com/eleancorleone-png/DistillFlow/blob/3daba4eecdbe63f28aa1fcb8b94016ad41ec866e/.handoff/evidence/recovered/DF6-W07-MEASUREMENT-DESIGN-REMEDIATION-R3.yaml#L1449-L1459) · [R14 冻结矩阵](https://github.com/eleancorleone-png/DistillFlow/blob/ac3ace5b2202d36663d77ad1d16fce7c73a5636f/.handoff/checkpoints/DF6-W07-FULL-ENGINEERING-ASSET-AUDIT-001/frozen-acceptance-matrix.json) · [原生准入](https://github.com/eleancorleone-png/DistillFlow/blob/f74c584bed15b6259b030a6570d183619418c433/.handoff/checkpoints/W07-Formal-First-20261212/Q02-one-shot-admission-R1.json#L23-L48)。

| 路线 | 结论与可实现边界 | 成本、残余风险及上下游 |
|---|---|---|
| A：Windows 原契约 | 仍 HOLD_NOT_ARMABLE。Sequential 大小停机可能抢先于唯一显式 STOP；Circular/BUFFERING 容量不是累计作用且能覆写；NEWFILE 每文件轮换；PREALLOCATE 是预留占用；TrackLog 缓冲池和速率不构成所有真实作用点的合计上界。必须另外控制实际原生写者/所有作用点、留出收尾预算并独立保全同代真实 STOP 和持有原件。这个组合目前没验证，不能说所有 Windows 设计永远不可能。 | 高工程、授权与验证成本。保持原内核观测能力和原始记录证据；合法 F0 仅可作独立只读校准。未知已停止、正在停止、或失去响应都不授权另一次操作。 |
| B：Windows 等价替代 | 只为选定实际进程，候选可取严格派生事件与独立签证，但若仍声称原 Kernel-File/ETL，换采集层就不能等价。以受保护的全写者封闭域、明确保护时间及无损保全构造等价证明，须把记录器及收尾全部纳入且无绕过原路径；目前没有现成已受信全路径。受保护官方可部署策略或驱动级边界仅为研究，不装驱动、不放宽系统。 | 若必须保留系统外进程与同一 ETL，成本仍高；不同保护架构还需独立角色、真实等价证据、版本化接续。不能虚构一个凭文件阈值和进程退出便能合格的候选。 |
| C：Windows Personal | **推荐进入版本化评审及隔离建设。** 真实产品范围改为绑定本应用的允许读取，独立持有同一操作的实际返回和完成证据。以短范围单读取、逻辑预算、受保护终态与未知不重试替代全系统旧采集实现。原机最小 ReadFile 候选可执行，在隔离普通文件上实证短读及丢回执，不声称完整生产角色或同一 ETL。 | 较低的实现和部署成本，保留 Windows 单机。范围实质收窄：其它进程、设备级和整机观察不能宣称通过。以明确覆盖、预留预算、过窗 HOLD 与受保护证据弥补；仍需生产角色、复核及原生授权/版本生效链。 |
| D：Linux 原生 | 可用 tracefs/eBPF 做辅助／以后单独合格档案，但不能供出 Windows Kernel-File、原 ETL 或同代 Windows STOP。syscall 返回量不含 Windows 对象代次、实际返回字节和原始证据；可消费 ring 的容量会再利用，cgroup io.max 是限速、RLIMIT_FSIZE 是大小，不是总作用。新鲜、无人消费的 BPF 环在取得所有权后可限定该环成功预留字节，但不能限定拒绝、运行时间、终态、或其它效果。 | 需更多平台、权限沙盒、映射、时钟关系、崩溃处理及双系统维护，不能自动和 FILE/RT 的 Windows 同槽语义拼接。适合语义负例及单独方向研究，不建议作为 W07 首选落地。 |

**B 的可验证能力点：** 受信文件系统中介有官方的作用前／作用后回调，可在其负责的作用点拒绝并关联完成。这可用于研究比应用自报更强的独立 Windows 观察；它不天然覆盖 ETW 写者、其它卷／路径、缓存及所有收尾，也不产生旧要求的同一 ETL。须签名的受保护部署、可证明的全写者图、合法系统资格和独立终态；R19 未尝试装载或实测。对 V1 Personal 的复杂度高于 C。参见 [Microsoft pre-operation 回调](https://learn.microsoft.com/en-us/windows-hardware/drivers/ifs/writing-preoperation-callback-routines) 和 [完成语义](https://learn.microsoft.com/en-us/windows-hardware/drivers/ifs/completing-an-i-o-operation-in-a-preoperation-callback-routine)。

官方依据：[Windows ETW 模式](https://learn.microsoft.com/en-us/windows/win32/etw/logging-mode-constants) · [Windows STOP/FLUSH](https://learn.microsoft.com/en-us/windows/win32/api/evntrace/nf-evntrace-controltracew) · [Windows StartTrace 和孤立会话](https://learn.microsoft.com/en-us/windows/win32/api/evntrace/nf-evntrace-starttracew) · [ReadFile 实际返回参数](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-readfile) · [内核 BPF ringbuf](https://docs.kernel.org/bpf/ringbuf.html) · [ftrace 与时钟](https://docs.kernel.org/trace/ftrace.html) · [cgroup v2 I/O](https://docs.kernel.org/admin-guide/cgroup-v2.html#io-interface-files) · [Linux syscall tracepoint 定义](https://github.com/torvalds/linux/blob/master/include/trace/events/syscalls.h)。

## 逐条旧门槛的产品合理性

- **L01 / F0**：预封存真实可校准样本的真实性要保留。在不采集 ETW 的 Personal 应用模式中应独立定义同类校准，不可从无适格旧样本推断可开启生产或用样本倒充验收。
- **L02**：预防失控资源与不可确定终态是安全目标。物理累计字节需精确定义并能在效果前控制，不能从 M6、F0 2 MiB 输入或普通工件数字移植。对于没有自主广域观察、只产生有界本进程读取的 Personal 路径，建议使用显式应用字节、单尝试、保护日志与失败后不重试；不是取消必要限额。原始 ETW 一次 STOP 是原实现的必要证明，不是每种应用读的产品目标。
- **L03**：真实返回、同对象绑定和独立原始证明必须保留。特定 ETL、Read15/OpEnd24 是原来证明系统外活动的具体证据形式；C 必须明写不覆盖该类系统活动。
- **L04–L07**：进程／线程、对象和作用代次、先后、来源、时钟域、覆盖缺口和复用拒绝是必要保证。C 采用保留句柄和独立可信单尝试生命线，限定经确认的单钟域和顺序。无法关联其它来源时保持未知，不能只比较名称、PID 或绝对时间。未证明跨进程可信源／恢复时不可正式验收。
- 对预算的企业增强（例如全主机、多进程、多卷甚至物理 I/O）可另设档案；没有证据时不笼统宣布它们都属于企业、也不在旧条款悄悄删除。独立观察和防重执行不是企业可选项。
