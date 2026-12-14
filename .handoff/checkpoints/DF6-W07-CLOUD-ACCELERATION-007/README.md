# W07 第七轮：产品接口接线与隔离复现

[托管 Windows 运行](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49407910503) · [本轮自评](./self-assessment.md)

继续使用[第六轮](../DF6-W07-CLOUD-ACCELERATION-006/README.md)的固定依赖、隔离 runner 及统一回放。实际运行、源码固定值和复审以[结构化回执](./integration-receipt.json)为准。

## 原机最小接续

1. 另建隔离工作目录，使用回执内的 DEV、FILE 固定提交作为兄弟目录 `dev/`、`file/`，复制[统一回放目录](../DF6-W07-CLOUD-ACCELERATION-002/offline-replay/)作为 `offline-replay/`。核对清单 SHA256；不修改现场 checkout、账户、设备或任何真实槽。
2. 在 `offline-replay/` 执行 `python -B -I -S .\replay.py`。Python、Node、PowerShell 版本与目录约定见既有入口。原生专项命令需要 x64 MSVC 命令行；Q01 需要预备同一官方 SQLite 3.50.4 ZIP 并复核 SHA256，RT 专项复用原编译回放脚本 `--lifecycle-fixture`。不在原机默认脚本联网取依赖。
3. 预期仅为合成链通过，正式状态仍 HOLD／UNKNOWN；由回执确认当前实际通过的环境和测试。失败保留脱敏阶段输出和候选临时目录，核实原因后可重测隔离夹具；真实原尝试状态未知时只做获准的原尝试对账，不重试。回滚仅删除本轮隔离 checkout、编译映像及临时测试目录。
4. 后续原机动作有独立边界：先获当前专项授权并确认真角色、独立观察端及同代次对象；只在授权范围内复现真实链。签发验收必须使用原件及冻结契约规定的独立、受保护证据；托管 Windows 不升级为原机或验收。

原机和发布状态均不因云端归档改变：本轮原机未执行、未部署、未验收。

### RT 原生候选接口

`TerminalLifecycle` 由串行控制器调用，不从回调线程调用，也不启动 ETW。传入本次 listener 会话/代次/尝试、原 worker/context 组合和独立提供的关闭/发布端口；控制器分别上报 STOP_ENTER、STOP_RETURN、ProcessTrace 返回。本候选在两个成功返回之外仍等真实线程对象完成与精确上下文匹配；非零错误、错误代次、marker 缺失、损失计数越界、关闭或送达未知均不重复推进。正式接线还需要真正的进程返回与回调尾序列来源、具授权的同次 STOP、独立观察及保护端。此处 Windows 工作流只执行事件/线程与已知输出的测试替身，不调用采集 API。

API 生命周期参考：[Microsoft ProcessTrace](https://learn.microsoft.com/en-us/windows/win32/api/evntrace/nf-evntrace-processtrace) · [Microsoft ControlTraceW](https://learn.microsoft.com/en-us/windows/win32/api/evntrace/nf-evntrace-controltracew)。

## 剩余边界：仍不只是原机复现

| 分类 | 下一步 |
|---|---|
| A · 仍能云端开发 | FILE：补真正 R3 原生持有端到 Python/受保护 R1 的 ABI 绑定与同次证明（不把测试替身当生产）；Q01：用真实 q15/q16 工厂契约接专用 VFS、D2 与受保护终态来源，不用历史 D1 声明代理私有 ABI；Q02：显式限定支持的 ETL 文件头、缓冲类型和压缩输送接口，接可信会话/时钟/身份数据；RT：接真实 listener/consumer 角色及 BufferCallback 尾部记录与独立终态端；Q04：实现受保护提供方和授权/撤销的真实来源适配，保持权威历史不可用时 UNKNOWN。 |
| B · 仅原机能复现 | 真文件/槽、独占持有、准确 DB/VFS 实例、ETL 原件、真实 listener、已登记权限沙箱与实际身份绑定。托管的临时文件、Windows 上的模拟回调，以及模拟授权均不能替代。 |
| C · 另需专项授权 | 真实采集或拥有会话的 STOP、读取受保护材料、登记或部署真实主体及权限、启用生产信任关系或切槽。不从本轮云端授权推定。 |
| D · 独立签发 | 按个人版冻结契约对真实原件及同次终态进行原机独立复核和签发，含 FILE/RT 的原生正向丢失与 Q04 的权威历史及当前信任。 |

### 本轮接通范围

- **FILE**：在借用原锚期间组合同次 QUERY、STOP、归一化头和外部核验摘要，再与 E2 独立保管读回及 BR003/004 关联；R1 在调用核验端的前后均钉住整帧。缺失、异代次、突变三类不离开 HELD。独立角色、实际 R3 原生 writer、受保护终态未绑定。
- **Q01**：将历史 D1 的五个公开声明和原有同开对象校验接进真正的 SQLite 临时事务；比较借用者、保管对象、DB、代次、栅栏与语句生命周期。拒绝等值换行与重新运行；不证明私有工厂 ABI、生产 VFS 或权威终态。
- **Q02**：两侧独立定界、投影，并复用 Read/OpEnd 关联；修复回读摘要错归封存侧，缺尾、压缩、系统首缓冲和未知类型失败关闭。真实短读来自普通测试文件，不是 ETL 证据。
- **RT**：在一条候选路径上连接已保留的 Win32 worker、明确 STOP 返回和消费者退出通知，随后关闭和单次发布。编造计数或线程退出都不能证明自然排空或真实丢失。
- **Q04**：历史原尝试先核对，失败关闭的只读接线分开读取登记、授权、保管和观察记录，两次核对同一当前切面；无真实提供方、登记、消费或重试。Q04 CNG 和 Q01 时钟的未改专项沿用第六轮证据，不在本轮重复运行。

固定源码：DEV `8260a7458496c989a9abf99f9b25c4ff089f68a9`；[FILE `db75a9c4a0af3098a09d2c62334d27bc6572da2b`](https://github.com/eleancorleone-png/DistillFlow/blob/db75a9c4a0af3098a09d2c62334d27bc6572da2b/personal/w07-q03-file-greenfield-r1/file-r3-e2-r1-receipt.json)；工作流 `64e43eec5eae4d4f003cb2d9aef9c5bba97325df`。统一清单 SHA256 `c89f7655cadbd5810989475f11dbe837956e51b17e9e612fb0e3aa9552fb027b`（DEV 80、FILE 24）。

Linux 与托管 Windows 的统一回放均通过。Windows 作业 14/14 步成功；FILE 51 及三组 PowerShell，Q01 6+6+3 并单列实际 SQLite 事务、Q02 7+7+8+8 并单列 1024 字节短读、RT 50 并单列 MSVC 编译/链接/运行的 13 个生命周期情境、Q04 49+7+9。Windows 数据只证明隔离候选编译/执行，不代表部署或验收。
