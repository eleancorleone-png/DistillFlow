# DistillFlow model tool discovery
```
python -I -B discover_tools.py --registry /absolute/path/to/catalog --capability artifact
python -I -B discover_tools.py --registry /absolute/path/to/catalog --capability progress --include-candidates
```
Each query reads current *.tool.json files and verifies the listed package SHA-256. To register a tool, place its frozen ZIP and one manifest (see catalog examples) into the known private catalog; stage elsewhere and atomically replace the manifest when updating. For removals, remove the manifest. Use one active descriptor per ID: duplicates result in CONFLICT instead of auto-upgrading. No background process is needed. The model sees added or removed entries the next time it queries. This does not automatically discover unregistered tools, sync GitHub, or install anything.

Keep catalog under trusted project custody; a package hash matches the descriptor, not provenance. Do not run against mixed-trust or concurrently modified directories other than atomic manifest publication. A verified package is retrievable, not proof that the tool can run in the current environment; verify runtime and authority separately. The reader does not execute, install or authorize any tools. CLI exit 0 means JSON delivered; inspect status per result. Candidate entries do not represent DistillFlow V1 or completed integrations.

## 维护与发现入口（条款 C v2.3）

- 优先使用本注册表和 [AEM 当前项目入口](https://github.com/eleancorleone-png/DistillFlow/blob/aem/repository-index/AEM-INDEX.md) 定位现有工具；先核对实际运行环境、版本和调用能力，不因注册记录存在就推定已安装、可用或获授权。
- 同一工程轮次新增、更新、替换或退役可复用工具时，更新已有指南或条目：固定源码/包摘要、发现与调用方式、环境/依赖、输入输出/副作用、权限和预算、验证证据、失败与回退方式、当前状态及是否可动用。仅在确有复用价值、现有工具无法覆盖时建设；不另起竞争性目录。
- Codex、Work、原生子代理、Webhook/API 等工程资源可在 [现行条款 C](../../../../governance/prompt-generation-policy.md) 的常设授权内调度。外部 API 的实际支出占既有累计 100 元额度，不在此注册表记账，不公开凭据或私人端点。
- 可复用入口示例（尚非工具注册表已登记项）：[Q03-RT 离线复核 CLI 及固定运行说明](https://github.com/eleancorleone-png/DistillFlow/blob/32216c73b6a85b33ffafb045a9e184012ba43123/.handoff/checkpoints/DF6-W07-PERSONAL-ACCEPTANCE-CONVERGENCE-048/offline-review-integration.json)。它只读已导出的可信本地证据，不启动模型或正式验收，不证明独立保管。

- **Q03-RT Personal 观察与原件保管候选**：[固定源码 5089b8ff5eba](https://github.com/eleancorleone-png/DistillFlow/tree/5089b8ff5eba7dddc5a9ea80e503914fd30c8d0e)；[部署与命令](../../../../checkpoints/DF6-W07-Q03-RT-OBSERVER-AND-CUSTODY-BUILD-050/observer-deployment.md)。由候选不能控制的观察账户对一个外部固定登记执行 `init` / `observe` / `read`；仅合法保护目录及固定本地 SDK 公开样本。经原机 Windows 合成验证，尚未作为合格采集端安装或完成正式验收，不是通用监听器、可放行凭证或工具 manifest。R48 离线 CLI 仍独立处理旧格式，不得冒充新候选独立证据。

- **W07 Personal 保管原件的读发与用量对账（R52）**：[固定产品候选 3faa67ff20cd](https://github.com/eleancorleone-png/DistillFlow/commit/3faa67ff20cdd0418ddb9d7879d2eccddb412230)。复用现有 R38 `context_evidence_cli`、R36 `edit_cli reconcile` 与 R39 `PreparedTurn.reconcile_context`；不需新增工具或账本。对账回执冲突时不得显示可用总额，丢失审阅件不得据此重发；受控只读历史对账不是正式物理计量或账单。

- **DF-PROMPT-WORKFLOW-001 V1.1 / DF-AEM-STRATEGY-001**（2026-12-16）：[统一入口和命令](../../../../governance/prompt-workflow/README.md) · [AEM 只读程序](../../../df-aem-001/r1/strategy.py) · [回执](../../../../checkpoints/DF-AEM-STRATEGY-001/receipt.json)。通过本次归档提交固定版本。W07 公开增量、治理引用、候选和提案分层取证；可选离线决策检查和十题初筛。仅候选工具，非注册表 manifest。Python 标准库，交叉校验另需 jsonschema 4.x。未证明模型质量、部署、独立性或授权。无付费推理调用、无私有外发、无自动派发。

- **Q04 Personal 终态回执只读 SDK（R53）**：[固定候选及使用边界](https://github.com/eleancorleone-png/DistillFlow/blob/249129c1b57a0bec1e69387924476e08b9c880bb/Q04_PERSONAL_RECEIPT_REVIEW.md)。`distillflow.verify.review_retained_q04_terminal` 复用原 R1 未改验证器；`reconcile_q04` 核对独立留存的登记、撤销、授权及终态原件。后者是未采用的前瞻复核配置。隔离测试不证明角色、物理账本或正式资格；无任何签发、登记、重试、部署或运行能力。

- **DF-AEM-002**：[同一 Workflow 的统一入口](../../../../governance/prompt-workflow/README.md) · [手机公开事实包](../../../../governance/prompt-workflow/aem-facts.md) · [源码](../../../df-aem-001/r1/aem002.py)。Python 标准库；现有 check.py CLI 另用 jsonschema。固定证据、候选、治理与增量核验可单独复跑；不调用模型，不上传私有原件、不替代战略判断或产品验收。公开包有固定截面而非实时服务，后续须核对 GitHub 增量；无自动派发。

- **DF-AEM-002-R1**：[Workflow 与稳定手机入口](../../../../governance/prompt-workflow/README.md) · [刷新及验证程序](../../../df-aem-001/r1/aem002_refresh.py) · [工程归档](../../../../checkpoints/DF-AEM-002-R1/)。按文档角色、固定候选和历史关联组织证据，适用章程全文不会因名字被遮蔽。完成实质工程归档时调用刷新步骤；无独立后台轮询，无模型开支，不能冒充实际验收或运行授权。


**DF-AEM-002-R2 增量（沿用原入口）**：[Workflow 用法](../../../../governance/prompt-workflow/README.md#r2授权核验待对账继承独立评价事实)。`aem002.py` 对原决议和当前投影交叉核验，并在覆盖推进后保留待对账回执；完整模式提供带来源的客观评价事实。刷新仍使用 `aem002_refresh.py prepare|freshness`，不设监听器；不发布有关键矛盾的包，不提供执行授权。五截面回放使用 `replay_aem002_r2.py` 和固定 Git 对象，不使用付费模型。

**DF-AEM-002-R2.1 对账兼容（沿用原入口）**：[工程归档](../../../../checkpoints/DF-AEM-002-R2.1/) · [核验代码](../../../df-aem-001/r1/aem002_pending.py)。旧 R2 仅在原回执、源提交、报告路径及两份原件摘要均匹配时，才可根据该固定报告逐项布尔检查核验其 11 组、111 项断言。新回执用 `verification.report` 显式登记报告，报告生成器输出逐组 `passed`；历史特例不适用于新报告。仍需真实独立复核原件、两个导航中一致的固定登记及零 W07 正式增量；运行 `aem002.py` 收集、`aem002_refresh.py prepare|freshness` 发布前复验。无独立登记继续待核，工具对账不代表产品验收。

- **DistillFlow Windows Role Kit v0.1（候选工具）**：[固定源码、用法和验证记录](https://github.com/eleancorleone-png/DistillFlow/tree/752a0b49046f64bb0bdc523a2dae4c8d7ca6dcd1/.handoff/model-tools/windows-role-kit/v0.1/)。64 位 Windows PowerShell 5.1：`Initialize-DistillFlowRole.ps1 -Mode Plan|Inspect|Bootstrap -Lane Dev|Q01|Q04`（逐次选一个模式和通道），仅 Bootstrap 由本机已授权管理员执行；新建固定标准账户和独立目录，拒绝覆盖已有设置。Dev 在另行建立的标准会话运行 `Invoke-DistillFlowDevChecks.ps1 -Check WorkspaceCheck|PythonUnit`，PythonUnit 需已批准解释器摘要。Linux PowerShell 语法、静态角色矩阵及拒绝路径已测，未验证 Windows 原机安装、实际令牌、角色服务或正式准入。无远程管理员桥、驻留派发、密码转交，不支持 R51；不触发 Q01、Q04、OD02 或任何正式试验。

- **Windows Role Kit v0.2 管理员入口**：[固定说明](https://github.com/eleancorleone-png/DistillFlow/blob/f3d65791e824ba494d43885a1c6f0f9e60a0554f/.handoff/model-tools/windows-role-kit/v0.2/README.md)。本机已提权控制台运行 `Initialize-DistillFlowRole.ps1 -Mode Install`，默认只预览并确认 Dev；任何其他确认文本即取消。Q01/Q04 必须显式指定，拒绝重定向和远程会话。保留只读 Plan/Inspect、现有对象不覆盖与所有 v0.1 权限边界；不扩大运行授权。Linux PowerShell 21 项检查通过，未执行 Windows 原机安装。

- **DistillFlow 工作区通用包安装器 v1.0**：[固定源码与命令](https://github.com/eleancorleone-png/DistillFlow/tree/3ed1a45d5347b7b2604490fccae9621e6204bb01/.handoff/model-tools/workspace-bundle-installer/v1/)。从 R12 抽出的通用文件安装入口：`init-workspace`、`pack`、`verify`、`install`、`fetch-install`；Python 3.10+，独立固定包摘要，明确普通工作区，不覆盖已安装版本，不执行包内容。Linux 15 项测试及 GitHub 下载到 Role Kit 文件安装的端到端验证通过。 未运行原机 Windows 安装，管理员动作仍另走 v0.2 本机确认；R12 固定复验不受影响。

- **Windows Role Kit v0.2.1 普通账号启动器**：[固定目录及回执](../../../windows-role-kit/v0.2.1/)。Dev 初装时将固定摘要的 worker 写入受保护 Runtime；本机普通控制台 `Start-DistillFlowDevChecks.ps1` 仅以 `DFDevRunner` 凭据启动固定检查，不切桌面、不保存密码、不提权。子进程校验实际 SID、完整性和敏感权限；未实测 Windows 备用凭据启动。原生角色资格、Q01/Q04/R51 与 OD02 状态不变。

- **Windows Role Kit v0.3 Dev 双击向导**：[快速操作与固定回执](../../../windows-role-kit/v0.3/)。解压后运行 `START-DEV.cmd`，选择首次 Dev 安装并自检或只检查。安装用正常的 Windows 管理员确认，显示清单后才执行；首次检查使用同一次本机 SecureString，不落盘，固定 Dev 子进程仍验证实际标准身份。不提供远程控制、管理员测试、Q01/Q04/R51 派发。Linux PowerShell 48 项检查通过，Windows 原机未实测。

- **Dev 原生安装入口 v0.4 候选**：[固定目录](../../../windows-role-kit/v0.4-native/)。为 PowerShell 5.1 `Restricted` 环境设计的独立 Win32 入口；仅 owner 常规 UAC + 可见确认，创建固定 Dev 标准账号和目录，对同一实际 Dev 令牌做有界工作区访问验证。不执行 PowerShell、命令或服务，不改变应用控制。Zig 交叉编译与 6 项静态检查已通过；未签名、原机执行未验证。Windows 如阻止，不绕开、不将候选视为已部署；Q01/Q04/R51/OD02 不变。

- **原生 Dev 跨账号自检 v0.5 候选**：[固定入口、源码与回执](../../../windows-role-kit/v0.5-native-check/)。双击 `DistillFlow-Dev-Check-v0.5.exe`；首次只允许 owner 通过本机 UAC 把本版本的固定 worker 暂存进既有 Dev Runtime，不建号、不改目录授权。之后以本机一次输入的 `DFDevRunner` 密码启动固定子进程，不切桌面；验证父侧观察的实际子进程令牌与 worker 原生工作区读写结果，超时或失败停在 HOLD。交叉编译及 7 项静态检查通过。未签名；Owner 已报告原机固定检查显示 `DEV_NATIVE_CROSS_ACCOUNT_CHECK_PASS`，Dot 未独立读取受保护目录，也未接入 Dev 测试会话。不能发任意任务、无人值守接管、不影响 Q01/Q04/R51/OD02。

- **W07 原机角色准备 v0.6**：[入口、源码及验证](../../../windows-role-kit/v0.6-w07-bootstrap/)。一次本机 UAC 和明确确认准备 Q01 授权、Q01 观察保管与 Q04 观察三个独立标准身份，使用固定隔离目录；Q04 观察不得写管理员持有的 Authority。独立审查后修正确认与 Q04 Authority 边界；官方固定工具链交叉构建、8 项静态检查通过。未签名，尚无原机执行结果；只准备，不派发，不能代替候选令牌和真实证据的准入检查。不触碰 Dev、R51、OD02、NC05 或历史操作。

- **Q01/R51 原生只读复核器（候选）**：[源码、两份 EXE 和回执](../../../../checkpoints/DF6-W07-Q01-R51-READONLY-VERIFIER-058/)。共用 Win32 x64 无提权核心，两种固定配置；使用独立钉扎清单和最小本机只读身份核对指定原件完整字节。只在原机保存原件，不扫描、不联网、不改权限。Windows 交叉构建、两个 PE 静态核验及 18 项 C 策略测试通过。未签名，未执行原机测试，未取得独立准入；不得绕过 Windows 安全拦截。OD02/R55 未动。

### DF-PROMPT-WORKFLOW-001 · handoff.py v1

见[现有流程与参数](../../../../governance/prompt-workflow/README.md#round-sync)。定位版本采用 aem-archive-prepare.yml 固定 TOOL 提交。Python 3.11+、可信完整 Git 镜像、公开安全回执与分席材料。brief/check 只读，sync 写本地双文件，resume 只读检查远端。无模型调用、运行派发、付费或授权扩展。Windows 本地验证范围见 DF-WORKFLOW-CLOSURE-001，实际 Dot 运行与平台独立性另验。
