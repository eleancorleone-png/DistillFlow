# Q03-FILE · 文件跨 STOP 身份 · 原机操作卡

**当前只读，判定 HOLD。** 已核对的是[云端工作流](https://github.com/eleancorleone-png/DistillFlow/blob/1f72b86b16c20f840f95fe2a936a7bac5a620061/.github/workflows/df-personal-q03-file-across-stop-cloud-r2.yml)和[作业 49155635471](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49155635471/job/151212396475)，不是原机运行授权。禁止直接复制执行整个云工作流。原机如需编译或采集，须另有本次本线的明确授权、已审过的本机入口和清理范围。

## 现在可做

在已验证的交接目录，使用现有受信的 x64 Python 3.10+，不安装、不提权。只读检查不枚举会话，不产生 ETL，不回传机器名或文件路径。

```powershell
python -I -B passive.py FILE
python -I -B preflight.py FILE
python -I -B preflight.py FILE --template
```

如已有本次对应的脱敏计划，将单条 JSON 经标准输入交给 `python -I -B preflight.py FILE --compare`。未知保留 null；签名、密钥、ETL、真实路径和账户名不得粘入。退出码 0 仅指报告已生成。授权和原件始终另验。

## 对照与准入

- 参照提交：`1f72b86b16c20f840f95fe2a936a7bac5a620061`。完整工作流字节与 Git blob、源码 CRLF SHA-256 在 `pins.json` 的 FILE 项。源码基准 `36e49d9ff841b350799d85090eb5cc4d0f578ad1d9e04abd13c651ffd40ae11e`。编译产物与云端不同不自动判失败，必须另外固定本次构建链、SDK 和文件摘要。
- 参照 Windows build 26100、原生 AMD64、MSVC x64 C++17 和 Windows SDK，advapi32 / ole32 / bcrypt；隔离的本地卷目录，具备稳定卷号和 128 位 FileId，允许同一文件 ReOpenFile，目录不可被替换。平台字段未知或变化需复核，不自动尝试安装、补权限。
- Q02、Q03-FILE、Q03-RT 共用独占时段。建议先做 FILE，再做 RT；本卡不得连带启动 RT。冲突或不确定即停。不得通过按名停止未知会话取得时段。
- 将原机、启动代次、尝试、会话、输入清单、注册根、有效期、撤销、一次消费、执行人、观察者和保管者绑定到本线。同名或摘要不能替代实际权限或受保护原件。仅允许自有新 GUID、一个无敏感标记，不启用内核、系统提供者、全机分析、压力或故意制造丢失。

## 仅在另获授权后的单次顺序

1. 独占目录和会话身份就绪后，启用进程内私有顺序模式 0x20801，最大 2 MiB。注册、启动成功后用同一会话句柄取基准，再启用提供者，写一个标记，显式 FLUSH 一次。
2. 首次注册者只打开配置的原文件名一次，不拼 PID、不枚举。以只读属性、共享读写不共享删除的方式取得句柄，记录 QPC、卷号与 FileId。失败保留错误码，不换路径。保留句柄跨过 STOP。
3. STOP 同句柄一次，注销提供者。成功才从原句柄 ReOpenFile 只读重开，比较身份、两次完整读至 EOF、摘要及路径消费的确切标记。路径消费不能当成直接消费原句柄。
4. 云端 25 秒外层上限；超时只标未知，不依靠终止进程证明已清理。正向证据另需同代次 LogBuffersLost 终值严格大于基准、无回绕，且文件头、受保护的独立读端一致，RealTimeBuffersLost 为零。云端 0→0，只有同一控制器持有身份，未证明独立保管。

## 清理与保留

已成功启动的本次会话只用原句柄 STOP 一次；未取得句柄、碰撞或停止结果未知时不得按名字补停或重试。注销本次提供者，核对句柄、线程及进程终态，独立确认残留状态。证据私有封存并回读后只清理本次已明确授权的临时对象；有疑义则保全、隔离、不释放独占时段。不得照搬云端临时目录自动删除。

保留原始任务授权、单次令牌消费证明（不公开令牌）、编译版本、原始输出与错误码、起止及清理回执、QUERY/FLUSH/STOP、ETL 原字节与卷号/FileId、EOF/摘要、文件头、受保护路径和独立回读。公网仅发布脱敏状态。EventsLost、队列溢出或模拟通知均不替代本线计数。

微软资料：[ControlTraceW](https://learn.microsoft.com/en-us/windows/win32/api/evntrace/nf-evntrace-controltracew) · [日志模式](https://learn.microsoft.com/en-us/windows/win32/etw/logging-mode-constants) · [ReOpenFile](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-reopenfile)
