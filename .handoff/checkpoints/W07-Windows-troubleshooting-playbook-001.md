# DistillFlow W07：Windows 排障与复用手册 001

2026-12-09 · 适用于 W07 的原生 Windows 测量链。这里记录可复用经验，不是运行验收回执。**W07 正式验收未完成。**

## 先做什么

1. 原机先做范围明确的只读检查：确认 Windows build、SDK/编译器、已有组件、原始证据和实际运行身份。发现缺部署就停止重复预检；发现已有独立核验的产物就复用，不重编。
2. Windows 特有问题先读 Microsoft Learn、对应 SDK 和微软官方示例。文档没有承诺的行为记为待真机验证。第三方项目只有在许可证、版本、兼容性及验收要求都满足时复用，并固定提交。
3. 维护四个不同状态：源码复审、原生编译/链接、隔离专项测试、真实环境资格测试。保存归属、原始输入摘要、命令参数、退出码、诊断和产物摘要。没有留存参数或日志，独立复审只认产物，不反推编译过程。

## 复用卡片

| 再次遇到的症状 | 优先检查与复用办法 | 已确认 / 不可推断 |
|---|---|---|
| Windows 严格编译报 C3861 / `_countof` 找不到 | 检查实际编译单元的 CRT 头依赖；Q02 以明确的 `stdlib.h` 输入保持冻结源码内容及 `/W4 /WX`，再核对三个角色的 PE 导入。 | 三个本机二进制均已独立复审；最低权限、启动和停止能力未证明。 |
| Windows 对象存在，但怎么也接不上其他进程 | 先读 COFF 区分定义与外部引用；别把编译对象等同已链接程序。Q01 应把计划内存、密钥和令牌留在其归属进程，跨进程只传受认证的一次性标识与回执。 | G6a 六个目标文件及 G7b 新目标文件已复核；跨进程真实交接和发送尚未证明。 |
| ETW 报拒绝访问或无法证明可靠停止 | 检查实际会话模式、精确会话权限、提供者权限及文件目录权限。不要用纯缓冲测试推断顺序落盘权限；不要扩大到系统级组来过关。只对已确认归属的一次会话做停止和结果核验；进程退出不等于会话结束。 | [微软 EventAccessControl](https://learn.microsoft.com/en-us/windows/win32/api/evntcons/nf-evntcons-eventaccesscontrol)、[StartTraceW](https://learn.microsoft.com/en-us/windows/win32/api/evntrace/nf-evntrace-starttracew)、[ControlTraceW](https://learn.microsoft.com/en-us/windows/win32/api/evntrace/nf-evntrace-controltracew)。Q02 尚无真实 FileIO 或最小权限独立停止回执。 |
| ETW 接收已启动，但没有真实 READY；实时组、文件组状态可能混用 | 不把 `ProcessTrace` 进入或线程存在当作就绪。区分实时与落盘模式；只在独立的真实回调得到验证后表明就绪；未确认时停止且不写入，不加未纳入测试的预热事件。 | [微软 BufferCallback](https://learn.microsoft.com/en-us/windows/win32/api/evntrace/nc-evntrace-pevent_trace_buffer_callbackw)、[ProcessTrace](https://learn.microsoft.com/en-us/windows/win32/api/evntrace/nf-evntrace-processtrace)。RT14 已通过定向静态复审；未证明空会话会先产生回调。 |
| 确实出现缺失或溢出，完整 END 又签不出来 | 分开记录原生事件/缓冲丢失、采集器队列溢出、未观测区间和完整结束回执。继续保留可独立核验的原始计数；不能用缺 END 推断零丢失，也不能把缺口算成完整。 | FILE R11 已通过编译和定向静态复审；真实丢失与不完整窗口的取证仍待验证。 |
| SQLite 路径一致，但账本是否独立无法证明 | 核对同一连接实际持有的主库及回滚日志文件对象，不能按路径等同。观察端还需拒绝写权限或可继承的句柄，并核对真实文件身份；相同对象不代表独立角色。 | 独立复审核对了实际句柄路径；原机空文件权限专项 2 项接受、8 项拒绝，**不代表独立进程或真实事务已验证**。[微软 NtQueryObject](https://learn.microsoft.com/en-us/windows/win32/api/winternl/nf-winternl-ntqueryobject) 可能变更或移除，不可用时停用观察，不放宽条件；[CompareObjectHandles](https://learn.microsoft.com/en-us/windows/win32/api/handleapi/nf-handleapi-compareobjecthandles) 只比较内核对象身份。 |

## 后续归档模板

每个已处理的难点追加一张卡：**症状 → 适用版本/模式 → 官方出处 → 排查顺序 → 最小修法 → 独立证据/回归 → 仍未验证或停止条件 → 对应提交**。公开只保存脱敏摘要和摘要值，不上传原始日志、机器标识、账户、私钥或本机路径。若解法尚未在真实环境验证，明确写成候选；不要覆盖历史卡或减弱验收条件。

相关独立检查点：[Q01 G7b](./W07-Q01-g7b-native-host-d88702af.json) · [Q02 D3](./W07-Q02-d3-native-linked-1bf1b708.json) · [Q03 RT14](./W07-Q03-rt14-start-admission-3a5cba8e.json) · [Q03 FILE R11](./W07-Q03-file-r11-terminal-1c06dbc0.json) · [Q04 R06](./W07-Q04-custody-r06-0f4682c7.json)
