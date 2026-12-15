# Q02：现有 ETW 模式不能单独证明冻结硬界

目前仍为 **HOLD_NOT_ARMABLE**。R16/R17 的 9,631 B 是限定普通工件累计字节预算，不能转记为采集源的作用前总量。R18 不再复测该预算来冒充突破。

| 候选机制 | 具体限制及冻结兼容性 |
|---|---|
| Sequential 文件大小和预分配 | 大小到达时可在预定同代 STOP 前停止；预分配确定占用，不证明工作负载在显式 STOP 前不会耗尽。两者不能独立满足现有准入。 |
| Circular、内存环与 NEWFILE | 循环会覆写或逐出旧证据，容量限制不是累计写出；轮换只是逐文件限额。不能凭最终文件长度或内存快照证明总作用边界。 |
| 最大缓冲池、节流、事后计数 | 池限定当前缓冲资源，不限定互斥期间的累计刷新。时间/速率和最终观察的写入不能倒推作用前的完整上界。 |
| STOP API 结果与只读恢复 | API 失败码可能在效果已发生后返回（如停止时的 `ERROR_MORE_DATA`）；进行中、无运行实例、失去回执均不是可安全重发的证据。保留现有同代未知处理。 |

依据 [Microsoft ETW 模式](https://learn.microsoft.com/en-us/windows/win32/etw/logging-mode-constants)、[EVENT_TRACE_PROPERTIES](https://learn.microsoft.com/en-us/windows/win32/api/evntrace/ns-evntrace-event_trace_properties) 和 [ControlTraceW](https://learn.microsoft.com/en-us/windows/win32/api/evntrace/nf-evntrace-controltracew#return-value)。

**优先验证的替代设计方向，不是资格证明：** 在精确许可的 P2/C1/D3/S1 接线及现有留置槽中预先绑定同代控制者和原句柄；建立对所有冻结相关原生输出及收尾预留的保护边界，独立验证总额和终态，然后做不激活的故障验证。若仅有记录器外部可观测数据、限额只能被动截断或不能控制真实记录器的全部作用，则该设计还不兼容。若冻结条款明确要求原生同一 ETL 与明确同代 STOP，进程内新写入器或提前触发大小停机都不能直接替代。

**最小下一步：** 从既有合法精确来源核对实际 P2/C1/D3/S1 保护边界及全部作用点，再判断能否可证地满足累计边界和持久终态。不重新搜索全历史。F0 只可在合格预封存原件上做独立只读资格校准，不是替代采集或正式验收。未触碰实际槽，未开始 ETW，未发送 STOP 或重复历史动作。
