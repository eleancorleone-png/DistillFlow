# W07 第十一轮：原生 SCM、角色边界与公开 ETL

继承[第十轮](../DF6-W07-CLOUD-ACCELERATION-010/README.md)。[结构化回执](integration-receipt.json) · [依赖与许可](DEPENDENCIES.md) · [独立冷复审与八维自评](self-assessment.md)。

## 实质增量

- **Windows 服务**：用 Windows SCM API 模拟安装与运维一个真正的可销毁服务对象，不注册生产服务。临时服务使用内置 LocalService 并校验其 SID；前台和 SCM 都核对同次普通 FILE 证明摘要与随机标识，测试来源缺失和内容漂移拒绝；只停止本次创建的对象，等待停稳，关闭自有句柄后再确认删除。候选服务读健康记录，不在服务进程中启动 FILE writer 或零件验签器。
- **FILE**：保留实际独立证明进程，新增在已持有的进程/主令牌上验 SID/UID 等，并拒绝把同主体当隔离角色。明确标记同主体的合成入口与默认要求分开的门槛。LocalService 是隔离 runner 的内置测试角色，不等于现场保管员、核验员主体或 E2 真实原件。
- **Q02**：独立读取公开的微软 PerfView MIT 夹具（真实 ETL）。有界解析两个实际缓冲区、五条自描述 TraceLogging、十个扩展项与六十个字段区间；仅输出结构统计和摘要，不归档原文件、路径、标识或字段值。不是 Kernel-File Read/OpEnd，不证明原机来源。
- **Q04**：将原五库阅读窗口延长到后来四库的最终共同持锁检查，保持身份、终态读回和时钟约束。是可验证的九库重叠读锁窗口，不主张跨库原子事务、真实权威历史、当前授权或生产信任。
- **Q01 与 RT**：Q01 将末次 D2 核对接到同一持有者的真实本地析构；BUSY 只排空，不重新执行业务读。RT 以有界独立进程协调 release、ready、取消、EOF 和超时，对比持久化状态；不运营真实 ETW 或正式 STOP。

## 可独立接续

[回放目录](../DF6-W07-CLOUD-ACCELERATION-002/offline-replay/)中保持两份固定 Git 检出及目录兄弟布局。统一回放使用现有 replay；前台隔离装卸/状态/健康用 R11 生命周期入口重用经 SHA256 核验的 R10 逻辑。前台启动自停止并回收，不在操作者机器注册 SCM。托管 SCM 步骤预审归档、固定分支、标准 Windows、事件及尝试号，测试服务与读路径均固定在自建临时目录，正常删除后清理。若未确认删除，不会在仍可被引用的服务路径上盲删，不按 PID 操纵外部服务。

R11 源码 ZIP 是固定输入镜像，不含 Git 元数据、第三方 ETL、生产端或依赖二进制。核对独立内包摘要；外层 Actions 下载归档使用另一个摘要。上传物到期后仍能用固定检出与同一入口重建。详见机器回执与[依赖说明](DEPENDENCIES.md)。

## 剩余工作

| 类别 | 具体边界 |
|---|---|
| A · 可继续云端实现 | 测试 SCM 还不是托管 FILE/RT 生产角色的服务组合。可做多服务职责的隔离沙箱，但需先确定受保护依赖/密钥加载契约；可继续扩展有合法输入的 ETL 谱系，当前只收窄到这个公共结构及原合成范围。Q01 私有工厂不可凭现有诊断 ABI 推断。 |
| B · 必须原机 | 实际槽、原件及锚点、生产数据库实例、真实 listener 及其观察时序、持有 Windows 身份与 ACL 只能回原机确认。 |
| C · 须另授权 | 接真实持有者和生产身份、密钥和受保护来源，注册、采集、STOP、部署、切槽。现有授权不包含。未知历史不得擅自重试。 |
| D · 需真实独立证据 | FILE 与 RT 分别达到冻结正向损失门槛以及 RT 自然排空，独立受保护观察、Q01 同库同次终态、Q02 真来源与事件/回读、Q04 真实权威历史与当次授权各自独立签发。 |

原机未执行、未采集，未生产部署，正式验收关闭 0 项。

## 固定与实跑证据

- FILE `b030c717e62d0ffa2e43b6eb7264013f210aa19e`，最终 DEV `ed90baaa0ed29be6557236329e76bf74f9d1056c`；统一清单 SHA256 `e48402563cfbdf612d3be8c54650c1abd888eb676a13f14d658e2a038e85ea88`。105 DEV、44 FILE；Linux 最终统一回放 25 个分组，分组计数相加 320 不是独立去重用例。首次 Windows 统一回放的 25 个分组相同；两轮间只有 RT 两份源变更。
- 原生 SCM [先导作业](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49418266302) 7/7，仅验证早期入口。随后[集成实跑](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49418944236) 19/20：SCM 三案均实际启动服务；健康可查询、停止、删毕；缺失和漂移分别得到 Windows 1066/57105、1066/57106 并卸载。LocalService 对 owner-only 普通测试文件读拒绝。FILE 同主体拒绝、Q01 SQLite、公共 ETL、Q04 及旧 RT 分支成功；新 RT 监督编译后实际退出 1，原始失败记录完整保留。
- RT 改为规范化路径及固定独立子进程的有界标准流，重现结果在[定向 Windows 复测](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49419803668) **12/12**：四个 RT 原生入口均成功，上级监督七种状态核对通过；初次内层具体错误未能由旧日志证明，不补推。现有 Win32 管道和写入记录由测试子进程使用，不是 ETW 采集。
- [最终源码包（GitHub Actions 构件）](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49419803668/artifacts/16824325417) · 内包 SHA256 `751c710e0487c181c4f1cf11a364da4a9eb0f677f6d26d4d269fda741ef16b93`；外层 Actions SHA256 `fb850a265cb350e5d7dc8c064c928e371a0a84f46e3061e13457612fabc2f261`。包在两平台复读通过，14 天构件留存到 2026-12-28；到期后按固定 refs 与入口重建。首轮旧包保留作历史，不作为当前入口。
