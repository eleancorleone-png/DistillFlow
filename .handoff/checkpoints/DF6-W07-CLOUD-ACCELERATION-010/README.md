# W07 第十轮：干净隔离安装、监督和退出

继承[第九轮固定归档](../DF6-W07-CLOUD-ACCELERATION-009/README.md)。见[机器回执](integration-receipt.json)、[依赖及许可](DEPENDENCIES.md)、[八维自评与独立复核](self-assessment.md)。

## 实质增量与边界

- **FILE**：使用安装后的固定镜像启动独立 Python 证明进程；健康检查执行 Ed25519 验签和文件身份核对，所属进程显式回收，失败、取消或意外退出保持不放行。旧 R3 writer 只编译链接，未启动。不同 OS 信任主体、受保护目录、生产秘密与树级强隔离均非本轮候选的已验特性。
- **Q01**：受限 SQLite 专用 VFS 和借用工厂连接到有确定资源所有者的一次读事务。SQLITE_BUSY 不销毁保留的句柄；取回借出语句后只重试本地析构，不重试原事务。未编造或绑定 q15/q16 私有工厂。
- **Q02**：独立 v2 签名把同一启动周期、PID、Read/OpEnd 的进程启动键与半开存活时间窗绑定；拒绝用 v1 证明 v2 启动键（保留旧入口），拒绝同 PID 不同进程。仅合成样本、公开协议反例和普通文件返回范围；未验证真实 ETL 或真实授权。
- **RT**：隔离管道要求明确健康与 release，经取消、异常退出及 EOF 时守住终态记录序列。工作进程退出和复查状态不等于真实 ETW 自然排空或正向丢失。
- **Q04**：固定三源与后置确认切面，最终同时复核独立的四库状态，暂不主张跨此前五库的九库全局快照。缺失、过期、矛盾保持 UNKNOWN/HOLD，不写、不登记、不重试。

## 干净接续入口

复制本轮[统一回放目录](../DF6-W07-CLOUD-ACCELERATION-002/offline-replay/)，在可信临时工作区中以 dev、file、offline-replay 为兄弟。用 `python -B -I -S .\offline-replay\candidate_lifecycle_r10.py --exercise` 完成安装、状态/活性、受监督运行、卸载及受控失败。单项命令见[使用说明](../DF6-W07-CLOUD-ACCELERATION-002/offline-replay/README.md)。启动是前台一次性，角色停止与回收由拥有者接口执行；不注册 SCM、不驻留、无任意 PID 操作。

## 继续工作的界限

| 类别 | 明确剩余工作 |
|---|---|
| A · 可在云端加深 | 服务托管器、真实角色隔离封装及更广 ETL 谱系仅在有确认的接口与合法样本时推进；本轮的前台候选不代替这些。 |
| B · 原机确认 | 已持有真实对象、实际 slot、现场运行权限与 DB/VFS、生产 listener、保护端原件和现场角色对应关系。 |
| C · 单独授权 | 访问真实保护源/原件、真实 ETW 与 STOP、装生产身份与信任根、实际登记、部署与切槽。未知历史尝试不得重试。 |
| D · 独立签发 | 依原冻结标准取得独立观察、FILE/RT 各自真实正向丢失与 RT 自然排空、Q01 实际 DB 身份及独立终态、Q02 真实 ETL 证据、Q04 权威历史和当前来源。 |

本轮没有触及原机，没有现场部署或采集，正式验收新增关闭 0 项。

## 固定源码与实跑结果

- DEV `4e3f52bf42eb5937e1ce83a6a65053f67e905704`、FILE `6aef190d8f832f229b231334d44ac149b7f9cd1c`、CI `b6bcb3fc468cdc7e50d0207d9bbda0c265e27a03`；统一清单 SHA256 `a836dbb588c6dde4e53854dca00566f5bf09bd8e8c81468f10969761f57011dc`。
- [Windows 49416044677](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49416044677)，作业 152103726963 的 23/23 步成功。原工具重建及回读的 R9 ZIP 仍精确匹配 `2d7ab74a2da07554d48a0b39ba8a93d2aba1adc190c87a16d2671b14acfa27ec`，拒绝覆盖。R10 实际安装 142 输入的隔离源码镜像，FILE 正常单次验签 12 次并回收，Q04 正常健康仍 UNKNOWN/HOLD；缺依赖、半安装、未托管文件、半卸载隔离均现场测试。Linux 同镜像和 CLI 生命周期亦已运行。
- R10 两平台统一回放均为 22 个 passed 键，计数相加 301，不是去重用例；R9 原始回执为 19 个键，计数相加 275，README 已勘误且原始 JSON 不变。专项构建、FILE 原生桥、Q01 SQLite、Q02 CNG/XPRESS 与 RT 新 8 个监督场景另列于回执。
