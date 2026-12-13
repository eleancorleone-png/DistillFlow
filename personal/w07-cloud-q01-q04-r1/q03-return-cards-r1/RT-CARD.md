# Q03-RT · 实时终态观察 · 原机操作卡

**当前只读，判定 HOLD。** 已核对的是[云端工作流](https://github.com/eleancorleone-png/DistillFlow/blob/bfe009c5f1fe7e3df2522c9f48b77fa1329e2360/.github/workflows/df-personal-q03-rt-terminal-observer-cloud-r1.yml)和[作业 49156248948](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49156248948/job/151214373028)，不是原机运行授权。禁止直接复制执行整个云工作流。原机如需编译或采集，须另有本次本线的明确授权、已审过的本机入口和清理范围。

## 现在可做

在已验证的交接目录，使用现有受信的 x64 Python 3.10+，不安装、不提权。只读检查不枚举会话，不产生 ETL，不回传机器名或文件路径。

```powershell
python -I -B passive.py RT
python -I -B preflight.py RT
python -I -B preflight.py RT --template
```

如已有本次对应的脱敏计划，将单条 JSON 经标准输入交给 `python -I -B preflight.py RT --compare`。未知保留 null；签名、密钥、ETL、真实路径和账户名不得粘入。退出码 0 仅指报告已生成。授权和原件始终另验。

## 对照与准入

- 参照提交：`bfe009c5f1fe7e3df2522c9f48b77fa1329e2360`。完整工作流字节与 Git blob、源码 CRLF SHA-256 在 `pins.json` 的 RT 项。源码基准 `a78d744ae10d8a46d360ca0730f4576c2e5e88694f66b824c808c8aa586519d2`。编译产物与云端不同不自动判失败，必须另外固定本次构建链、SDK 和文件摘要。
- 参照 Windows build 26100、原生 AMD64、MSVC x64 C++17 和 Windows SDK，advapi32 / ole32；有权控制本次自有实时用户会话及查询本次子进程和线程，Python 支持继承句柄白名单和 QPC。平台字段未知或变化需复核，不自动尝试安装、补权限。
- Q02、Q03-FILE、Q03-RT 共用独占时段。等待其他采集线明确已释放；不借用 FILE 的凭据、回执、启动状态或任务身份。冲突或不确定即停。不得通过按名停止未知会话取得时段。
- 将原机、启动代次、尝试、会话、输入清单、注册根、有效期、撤销、一次消费、执行人、观察者和保管者绑定到本线。同名或摘要不能替代实际权限或受保护原件。仅允许自有新 GUID、一个无敏感标记，不启用内核、系统提供者、全机分析、压力或故意制造丢失。

## 仅在另获授权后的单次顺序

1. 仅本次受控实时会话，请求模式 0x100、零文件偏移、无文件目标。核对 QUERY 原始输出，保存所有返回位，禁止掩码。云端返回 0x400100 / 2170 / 空槽；不符合旧严格要求，若原机同样不符，严格路径停止，不为通过而规范化。
2. 同代次绑定控制进程、消费线程、标记挑战和观察端。预分配四个信号位，目标句柄权限仅限等待、有限查询。观察端确认两对象存活后才允许一次标记；回调等待上限 8 秒。观察端再次确认两对象存活，回 ACK，控制器才进入正常停止路径。超时只清理，不重复发送。
3. 记录 STOP 进入、返回、ProcessTrace 自然返回和 CloseTrace；自然返回可能在 STOP 调用中。观察端对两个对象分别读取内核终态与退出码。优先使用握手和局部序号，跨线程相差不超过 1 个 QPC tick 不推断先后。等待、IPC 通知和回调末尾钩子不证明实际回调已退出。异常取消不是自然排空。
4. 云端协调端等待预算 47 秒，不当作内核硬超时。严格要求独立双流从准备、挑战和回调到排空、封存一致，RealTimeBuffersLost 终值严格大于基准且无回绕。云端 0→0；同账户观察进程不是独立保管方。

## 清理与保留

已成功启动的本次会话只用原句柄 STOP 一次；未取得句柄、碰撞或停止结果未知时不得按名字补停或重试。注销本次提供者，核对句柄、线程及进程终态，独立确认残留状态。证据私有封存并回读后只清理本次已明确授权的临时对象；有疑义则保全、隔离、不释放独占时段。不得照搬云端临时目录自动删除。

保留原始任务授权、单次令牌消费证明（不公开令牌）、编译版本、原始输出与错误码、起止及清理回执、QUERY/STOP、请求与原始模式和偏移、两端原始序列及频率、线程和进程终态、排空与封存。公网仅发布脱敏状态。EventsLost、队列溢出或模拟通知均不替代本线计数。

微软资料：[ControlTraceW](https://learn.microsoft.com/en-us/windows/win32/api/evntrace/nf-evntrace-controltracew) · [日志模式](https://learn.microsoft.com/en-us/windows/win32/etw/logging-mode-constants) · [ProcessTrace](https://learn.microsoft.com/en-us/windows/win32/api/evntrace/nf-evntrace-processtrace) · [QPC](https://learn.microsoft.com/en-us/windows/win32/sysinfo/acquiring-high-resolution-time-stamps)
