# W07 · 两个固定源码版本，一次离线复现

本目录是启动器，不是生产部署。它运行合成文件、账本和对账夹具，不接受用户数据、真实原件、槽、授权或 ETW 参数。既不安装工具，也不修改系统配置。

## Windows 原机

1. 读取本目录同提交的 `sources.json`。在已授权的本地普通账户和短路径工作目录内放置三个同级目录：
   - `offline-replay/`：从经核对的交付提交完整复制本目录，保留清单。
   - `file/`：DistillFlow 的独立干净 Git 检出，HEAD 精确对应清单的 `file.commit`。
   - `dev/`：另一个独立干净 Git 检出，HEAD 精确对应清单的 `dev.commit`，**不是后续发布清单的提交**。不要把两个分支合并或覆盖原工作区。
2. 已有 Git、x64 CPython 3.10+（标准库 SQLite 3.37+）、x64 PowerShell 7.3+ 和 Node.js 18+，均在受信 PATH 的绝对目录中（Windows 使用原生 .exe）。两个 Git 检出的提交、目录树及清单所列文件需已在本地，缺失的目录树不联网补取。沿用 FILE 复现说明中的普通本地 ASCII 临时目录条件；完整说明以 `file/personal/w07-q03-file-greenfield-r1/REPLAY-FILE-OFFLINE.md` 为准。
3. 从 `offline-replay` 目录运行：

   ```powershell
   python -B -I -S .\replay.py
   ```

只在 Linux 上使用 `python3 -B -I -S replay.py --linux-fixtures`。Linux 不运行原生 Windows 句柄交接，不能替代原机测试。两个平台都不会调用生产采集入口。Q04 仅执行既有临时 SQLite 合成事务和本地对账，Q01/Q02/RT 仅验证合成输入。

成功要求退出码为 0，标准输出 JSON 为 `status=passed_synthetic_only`、`acceptance=false`，并逐项给出通过数量及源码提交。`Q01:window` 和 `Q02:events` 分别是时钟窗口、事件投影增量，保留原 `Q01`、`Q02` 两组回归；`Q01:observation` 检查既有 Q1WTEST1 观测封套和终态对象约束。`Q02:source` 检查合成读事件与返回区间，`Q04:prereg` 只做登记前比对，必须保留 `UNKNOWN/HOLD` 且未登记。RT 运行固定 JS 适配器夹具（`rt_cross_language=false`）；不要求安装编译器，也不代表完成 C++ 跨语言检查。不同组的测试方法、断言与夹具不要相加。

第七轮保留原分组。新增 `Q02:stream` 从合成缓冲流核对来源，不声称解析了完整 ETL。`Q04:registration` 只核对合成就绪读件，要求 `UNKNOWN/HOLD`、未登记、不重试，不打开 AEM 私有库。FILE 终态组必须实际通过 E2 合成绑定和保留未决状态的反例；不代表真实保管端注册。

第八轮新增 `FILE:terminal-proof`，独立于 FILE 内层启动器，由统一入口直接核对终态与独立回读证明，必须保持 `HOLD_UNCOMMISSIONED`、未绑定受保护提供方、不重试、未验收。同一命令还运行 `Q02:container`（合成 ETL 容器）及 `Q04:persistent`（临时 SQLite 存储重新打开后的只读核对）。两组不得报告验收，后者同时要求 `UNKNOWN/HOLD`、未登记、无重试。测试没有读取实际私人归档。

失败时查看 `failed_stage`：`dependency:*` 指向已有运行工具或版本，`scratch` 指向临时目录，`manifest:file` 表示内层 FILE 清单与外层固定输入不一致，`identity` 指向检出，`input` 指向固定文件，`manifest` 指向清单或版本，具体组名指向首次失败的测试。停止并排查该组，不能自动重放。输出仅用于现有私有 AEM。源文件均按 LF 核验，固定输入字节被复制到一次性目录执行。正常结束或异常时尝试清除本次临时目录；强制退出后，确认无子进程残留再清理本次 `df2-*` 目录。不会修改两个源码检出，无需生产回滚。

## GitHub 托管 Windows 专项

现有 `w07-r4-windows-replay.yml` 的 stage 步骤在核验清单后调用 `python -B -I -S ./offline-replay/replay.py --stage-hosted-native`。此模式仅供该仓库指定分支首次 push 运行的 GitHub 托管 Windows x64 作业使用，不是原机命令。它核对两个检出的提交、树、文件及 FILE 内层摘要，将验证过的 DEV、FILE 字节作为同一镜像一次性放到新目录 `r6-native/` 下的 `dev/` 和 `file/`。已有目标、文件变动或摘要不符时退出失败，不覆盖、不降级为从原检出启动。输出 `staged_synthetic_sources_only` 只说明源码已就绪，`executed=false`。

托管原生专项按本轮工作流选择，清单列出源码不代表每轮都执行全部历史专项。未改项按对应回执回查，不把历史结果记成本轮运行。专项使用托管环境已有的 x64 MSVC、Windows SDK；Q01 SQLite 另需 CI 在独立步骤提供 `sqlite-amalgamation-3500400.zip`（SHA256 `1d3049dd0f830a025a53105fc79fd2ab9431aea99e137809d064d8ee8356b032`）。其入口还校验两份源码的 SHA3-256。复现器本身不下载、不安装；普通离线入口不需要该 ZIP 或编译器。

- `r6-native/dev`：Q01 沿用 SQLite 入口，增加 D2 窗口与终态候选，未部署产品工厂。Q02 的普通文件短读与合成事件、容器组合，不是实际采集。RT 沿用 `replay-compiled-frame.py`，保留 `--worker-fixture`、`--lifecycle-fixture`，新增 `--tail-fixture` 对接回调尾部；不监听生产会话。
- `r6-native/file`：x64 MSVC 开发环境执行 `python -B -I -S personal\w07-q03-file-greenfield-r1\run_file_native_bridge.py`。桥接器、补丁、历史 writer 及头文件仅由外层清单钉住，独立于 FILE 的便携启动器和内层依赖清单。仅处理临时源码副本和隔离夹具；不运行真实采集。

专项失败查对应步骤的退出码和 JSON，不得将普通复现或源码就绪当作专项已通过。镜像随一次性 runner 清除，不向原机复制托管构建目录。

## 仅集成人员使用

完成两个分支的源码评审和提交后，按上面布局，先核对两个 HEAD，再在包目录运行 `python -B -I -S freeze_sources.py`，将生成的 `sources.json` 连同启动器一并发布到后续交付提交。生成器按 UTF-8、LF 写出清单；如 Git 检出转换为 CRLF，先还原 LF 再与 `manifest_lf_sha256` 比对。生成器核对 FILE 内层清单列出的每个便携依赖及其摘要，另对统一入口单独调用的终态证明组和固定的原生专项输入核验 Git blob 和 SHA256，不自动重写内层清单；缺项或摘要变化时须先在 FILE 分支确认并提交。生成器不运行测试；原机不要用它消除版本不匹配。清单锁定的是复现输入，不是运行授权或签名信任根。

失败日志：将首次输出 JSON 与进程退出码保留在私有 AEM，不发布本机路径或完整栈。子进程非零退出或超时时，`diagnostics` 保留两路输出的字节数、SHA-256、已识别的 unittest 方法名和异常类别提示；不输出原始 stderr/stdout、运行命令或任意异常消息。提示不是根因结论。若需要进一步排查，先审查失败组对应的固定源码，不自动重跑。FILE 组已在内部运行共享租约和原件托管测试，不重复计数。

## R9 候选验证

统一回放加入 FILE 已持有双来源的授权/撤销和独立保管回读、Q02 签名来源、Q04 签名来源，所有键与角色均是隔离测试用途。回放不安装信任根、不替换任何生产端。原生专项仍从同一固定双镜像执行；RT 的工作进程所有权与独立尾回读可用原入口追加 `--owner-fixture`。Q01 专用 VFS 探针仍用相同固定 SQLite 3.50.4 ZIP 和现有 MSVC 入口。

## R10 隔离生命周期

复制本轮最终归档中同一目录的 `candidate_lifecycle_r10.py`、`replay.py` 和 `sources.json`，保持既有的固定 DEV、FILE 兄弟检出。使用可信普通临时目录，不用真实槽、ACL 或生产安装路径。

- `python -B -I -S .\candidate_lifecycle_r10.py --exercise`：在新隔离工作区实际安装固定镜像、运行 FILE 的拥有者监管与 Q04 只读健康检查、验证故障回滚并卸载。
- 独立动作是 `--install`、`--status`、`--health`、`--start`、`--uninstall`，只影响相邻的固定 `r10-isolated-workspace`。前台 `--start` 自己分配、监督、停止并回收角色，不留下后台服务；停止与取消由拥有者 API 完成，不按 PID 杀外部进程。
- 安装不覆盖；依赖缺失及输入变化不发布。卸载只移除核验通过的受控镜像；不识别的文件、目录或链接不删除。删除失败时隔离目录标记为 QUARANTINED，需确认后才清理，不自动重试。

Windows 差异：R9 源码 ZIP 的原工具、原暂存输入、原 SHA 在本轮独立步骤复验；这不是 R10 安装或正式原机部署。

## 第十一轮入口

使用最终归档同一目录的 candidate_lifecycle_r10.py、candidate_lifecycle_r11.py、candidate_pack_r11.py、replay.py 和 sources.json，以及固定 DEV/FILE 检出。普通可信临时工作区运行 `python -B -I -S .\candidate_lifecycle_r11.py --exercise`；也可单独用 --install、--status、--health、--start 与 --uninstall。启动为一次性前台流程，按拥有者进程停止，不跨 PID，也不在原机注册服务。

用 `python -B -I -S .\candidate_pack_r11.py --export` 与 `--check` 离线重建候选输入包。包内无生产角色、第三方 ETL 或 Git 元数据，不能直接代替两个 Git 检出。需要可信、支持同卷硬链接的临时目录；失败检查目标，不覆盖已有包。

SCM 只在精确托管 Windows 专项实跑。公开 PerfView 样本在托管 Windows 和独立 Linux 专项读取；普通 replay 只运行合成回归，不取网络样本、不操作 SCM。

## 第十二轮入口

同一可信临时根下保留固定 DEV 和 FILE 的 Git 检出与统一回放目录三个兄弟。把本轮同目录的 candidate_lifecycle_r10.py、candidate_lifecycle_r12.py、candidate_pack_r12.py、replay.py、sources.json 一起复制。R12 生命周期 `--exercise` 是本地前台演练，不装生产服务；源码包 `--export` / `--check` 仅用于重建与校验，不替代原 Git 检出。普通 replay 不取公开原始 ETL、不操作 SCM。

原生业务托管与编译后的测试包使用精确 GitHub Actions 工作流。该 Windows 服务仅在标准公开托管隔离环境中由 runner 创建、操作和回收；不把 CLI 当作原机生产安装授权。测试包用实际 bundle-manifest.json 绑定来源与每个输入，并需要外部 x64 Python、Node 和 Microsoft VC++ 运行时；测试数据与源码不含真实凭据。
