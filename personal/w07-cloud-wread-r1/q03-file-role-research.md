# Q03 FILE：跨账号只读验证的最小方案（研究；未执行）

基线：`592850b564693c875bd77b595009b8b2afd45621`。现有 [Windows 夹具](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49167028392/job/151248835663) 已证明同账号跨进程持有只读对象，真实 ETL、独立账号正向入口和正向丢失均未验证。

下一步仅用固定合成文件：在已有获准普通账号可用的隔离环境中，验证已注册的不同 SID、未提权以及受持有进程/主令牌约束。若平台和过程访问权限明确允许，可从持续持有的同一对象获取独立只读打开实例，并只向获准进程交付一个不可继承的只读句柄。观察端不靠路径重新找文件。核对 FileId、字节、摘要、EOF 与游标，同时缺登记和错误 SID 必须在阅读前拒绝；不将同账号、管理员默认令牌或账号名替换算作证据。

涉及实际测试账户、角色或权限的步骤须另有明确授权和真实条件。本轮未创建账户、改权限、启用采集或接触原机。GitHub 标准 Windows runner 默认管理员，不能证明有预登记普通读者。不同 SID 也不等于不同宿主管理员、保管或恢复控制域。本轮 `HOLD_UNPROVISIONED`。

RT：官方定义原始额外位 `0x00400000` 为 `EVENT_TRACE_STOP_ON_HYBRID_SHUTDOWN`。文档还说明，两个混合关机位都未指定时，ETW 会按调用者是否处于 Session 0 选择默认值；现有回执没记录会话身份，不能确认本次具体原因，不能据此掩码或通过冻结配置。零偏移实验已完成，不重复。没有启动 FILE、RT 或正向丢失测试。

依据：[GitHub hosted runner](https://docs.github.com/en/actions/reference/runners/github-hosted-runners#administrative-privileges) · [CreateProcessWithLogonW](https://learn.microsoft.com/windows/win32/api/winbase/nf-winbase-createprocesswithlogonw) · [ReOpenFile](https://learn.microsoft.com/windows/win32/api/winbase/nf-winbase-reopenfile) · [DuplicateHandle](https://learn.microsoft.com/windows/win32/api/handleapi/nf-handleapi-duplicatehandle) · [ETW 模式](https://learn.microsoft.com/windows/win32/etw/logging-mode-constants)
