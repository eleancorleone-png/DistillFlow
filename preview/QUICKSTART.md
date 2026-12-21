# DistillFlow 个人版云端候选：本地快照、离线预览与合成事务

这个候选包对一份经明确批准的本地 FILE 源文件生成离线请求预览。不配置密钥，不调用模型，不发送请求，也不执行预览中的内容。另外可对唯一公开合成样例演练隔离编辑与测试；这不授权应用真实补丁或运行项目代码，也不是已验收的 V1 成品或 W07 完成证明。

## 1. 验证并安装

用从可信来源独立取得、支持 `verify-installed` 的 `bundle_installer.py` 和从可信发布记录另行取得的归档 SHA-256。不要把下载包中自报的哈希作为信任依据。以下 PowerShell 示例须以普通用户运行。先将变量指向实际文件和你控制的专用本地目录。安装器不覆盖旧安装；若工作区里已有同名同版本目录，请为这次验证选择新的专用工作区。

```powershell
py -3 -I -B -S $Installer verify $Archive --sha256 $ArchiveSha256
py -3 -I -B -S $Installer init-workspace $Workspace
py -3 -I -B -S $Installer install $Archive --sha256 $ArchiveSha256 --workspace $Workspace
```

确认回执为 `FILES_INSTALLED_NOT_EXECUTED`，将 `$Bundle` 指向工作区内回执字段 `workspace_relative_path` 指定的目录。安装只写入文件，不自动执行。Linux 可独立验证与安装归档；这里的原生 FILE 命令需要 Windows 本地固定磁盘和 Python 3.11 或更新版本。

### 第一次运行前：用外部安装器校验已安装整树

使用第 1 节同一份可信外部安装器、原归档与另行取得的 SHA-256，不要从待检查的安装树运行验证器。

```powershell
py -3 -I -B -S $Installer verify-installed $Archive --sha256 $ArchiveSha256 --workspace $Workspace
```

```sh
python3 -I -B -S "$Installer" verify-installed "$Archive" --sha256 "$ArchiveSha256" --workspace "$Workspace"
```

只有 `INSTALLED_TREE_MATCH` 才表示当次观察的选定版本整树、精确文件和重算安装回执与固定 ZIP 一致。`HOLD` 时不要启动该安装，也不要改清单让检查通过。验证器不运行安装树或发起文件写入；操作系统可能记录读取时间。它不是持续监控、并发隔离、完整命名空间/ADS 检查或以后启动仍可信的证明。

### 之后可在安装内运行：`doctor`

不必准备项目、任务、文件、账户或密钥。用普通用户在 Windows 或 Linux 启动**已安装目录**里的程序。Python 需要 3.11 或更新版本；不要添加参数。

```powershell
py -3 -I -B -S "$Bundle\preview\launch.py" doctor
```

```sh
python3 -I -B -S "$Bundle/preview/launch.py" doctor
```

输出 `INSTALLED_SOURCE_CONSISTENT`、退出 0，只表示本次核对到的安装文件与包内来源记录一致。不证明这个启动器本身可信、不验证数字签名，也不表示任务、模型或正式能力已经就绪。安装前仍要用可信渠道另行取得的 SHA-256 验证归档；`--help` 只显示帮助，不检查安装。

若退出非零并显示 `BUNDLE_SOURCE_INTEGRITY`，先不要使用这个安装。到可信渠道取回原安装包与独立摘要，按第 1 节校验后用**新的专用安装工作区**重新安装。不要改动现有包的文件或清单来让检查通过；`doctor` 不会自动修复或重装。

### Windows 可选：在一个离线面板里批准并预览公开样例

此入口默认不开。先用普通账户验证安装包和运行 `doctor`，然后从安装目录与源码检出之外、你独占的私有本地目录启动；`$PrivateLocalFolder` 与 `$Bundle` 均用绝对路径。不要在项目目录、共享目录或路径链接里运行。

```powershell
Push-Location -LiteralPath $PrivateLocalFolder -ErrorAction Stop
try { py -3 -I -B -S "$Bundle\preview\launch.py" workspace } finally { Pop-Location }
```

只在同一台机器的浏览器手动打开启动终端显示的 `127.0.0.1` 临时地址，并输入该终端的一次性配对码。不把配对码写进地址、截图、共享内容或日志。先核对固定公开的 `main.py`、源摘要和任务原文；确认后点击「批准本地快照」，再点击「核对并预览」。面板在这次会话内保留两枚摘要，无需复制路径或摘要；画面显示的是这次生成的离线请求，**没有发送**。入口不接受其他文件、命令或模型，也不会执行请求中的修改。

完成后使用页面的停止按钮，或结束终端中的工作台；仅关闭网页不算停止。会话到期即退出。拒绝、超时或结果不明时停止核查，不回填摘要、不原地重试、不删已认领的工作和证据。Linux 明示不支持这个 Windows 原生公开样例面板且不监听，原来可用的 Linux 安装、来源检查及受限离线入口不变。本节仅为固定公开样例，不是全面工作台、实际主机放行或正式验收。

### Windows 可选：在同一工作台审阅、批准并核验固定隔离编辑

仅当要演示安装包内唯一固定的公开 `half` 夹具时，在前述私有目录用下面的命令。省略 `--half` 仍是原先的 `bump` 离线预览；不能输入其他项目、路径、程序或测试。

```powershell
Push-Location -LiteralPath $PrivateLocalFolder -ErrorAction Stop
try { py -3 -I -B -S "$Bundle\preview\launch.py" workspace --half } finally { Pop-Location }
```

用终端的一次性配对码连接本机地址，核对并批准固定快照。先看本次预览、隔离差异和固定测试范围，再分别手动提交你审过的**本次应用摘要**和**本次测试摘要**。不能用旧摘要、一次确认同时批准两项，或让脚本替你预填。前一项仅记录本次意愿；两项齐且本次授权、会话、计划和新事务位置仍一致，才会对隔离副本应用一次并测试。原文件不改。浏览器与本机工作台通过回环地址通信；未向外部服务或模型发送请求。

启动之前可以用页面的停止按钮。开始后，关闭网页或终端超时不能证明已取消或已回滚。会话丢失、回执不一致或结果不明时保留现场，不重试、不补测、不恢复。同次正常结束时同时核对只读结果；实际样例的固定预期是修改前 1/2、隔离修改后 2/2。仅限合成夹具，既不是实时独立来源资格，也不是正式验收。Linux 不启此面板或监听。

### 可选：把已核验的公开样例留作一个只读结果文件

如果只想比较观察结果，可从同一可信私有启动目录运行 `py -3 -I -B -S "$Bundle\preview\launch.py" workspace --half --shadow`。仅限 Windows 普通账户的公开合成示例，不能与 `--keep-result` 同用。第一次隔离验证仍走原有分别确认；从已核验结果只读比较相符与不相符的后续示例。忽略对照后原计划不变；对照不会执行、应用、保存反馈策略、重用确认或授予任何权限。退出即失去本次观察范围。

在同一私有启动目录加 `--half --pinned-data`，可改用纯数据核对，只适用同一固定公开 `half` 样例。它不运行原件或候选的 Python 源码。核对预览中的原件、候选、求值配置和有序用例摘要，再分别确认隔离应用意愿及开始核对。核对仅改隔离副本，不发布，不接受其他源文件或测试，也不会切回旧执行模式。退出后可按下文 `fixture-status` 方式使用本次事务 ID、根目录和意图摘要只读核对；这不重算或恢复。不能和 `--shadow`、`--keep-result` 一起用，默认行为不变。

只有启动时选择 `--half --keep-result` 才额外保存。请把 `$PrivateLocalFolder` 指向你本人选定并保护的本地持久工作目录，不用临时、同步或共享目录，也不用安装目录。目录即使在工作台退出后也要保留。

```powershell
Push-Location -LiteralPath $PrivateLocalFolder -ErrorAction Stop
try { py -3 -I -B -S "$Bundle\preview\launch.py" workspace --half --keep-result } finally { Pop-Location }
```

配对和两次独立审批与上节相同。只在本次固定任务通过隔离核验并再次核对后尝试一次。保存的是公开任务、逻辑目标、差异、来源与候选摘要、策略和两组实测、限制及待办，不含本机路径、交易标识、批准或恢复权限。不会自动上传。留存不等于审批；验证成功也不等于留存成功。

看到 `SAVED` 后，另行记下页面上的文件 SHA-256 和相对位置 `df24-…/task-result.json`，点停止，等待工作台退出。到启动目录下该位置找到文件，勿修改字节。只需这一份文件，无需复制原工作区、重输任务、重新批准或复跑。若显示 `FAILED`、`UNKNOWN` 或响应丢失，停下保留现场核查；不能假定未写、自动重试或按验证成功推断已留存。停止不会撤销已有结果。

在 Windows 或 Linux 的同版已装启动器核读。以下变量分别指向已装目录、安装区外的本地普通文件绝对路径及另存的 64 位小写十六进制摘要。没有独立留存的文件摘要时，整段省去 `--sha256` 和它的值。

```powershell
py -3 -I -B -S "$Bundle\preview\launch.py" task-result-review --file "$ResultFile" --sha256 "$SavedSHA256"
```
```sh
python3 -I -B -S "$Bundle/preview/launch.py" task-result-review --file "$ResultFile" --sha256 "$SavedSHA256"
```

`MATCH` 只说明与所给摘要一致；`NOT_PROVIDED` 只检查内部一致性与固定公开样例。两者来源均为 `UNVERIFIED`，不证明签名、唯一执行或独立保管。错钉、文件不合规等返回 `HOLD`，请核查原件。仅这两例的隔离结果，不替换原件、不恢复执行、不授权调度或发布，不代表正式验收。

### Windows 可选：只读查看这份留存结果

发送会话退出后，用单一文件的本机绝对路径和另存的文件 SHA-256 启动查看。此模式必须提供摘要，不与其他工作台模式合并。

```powershell
py -3 -I -B -S "$Bundle\preview\launch.py" workspace --review-result --file "$ResultFile" --sha256 "$SavedSHA256"
```

打开启动窗口所示的本机地址，输入一次性配对码。核对任务、差异、两例原件和候选结果、`MATCH` 及「来源未认证」，再点停止。页面不提供上传、准备、运行或恢复；不需要发送方工作目录，不会建立项目或另存结果。Linux 继续使用上面的命令行只读核对；这里的浏览器入口仅支持 Windows。

### Windows 可选：在工作台查一条本地参考

沿用上面的私有目录、普通用户和一次性配对方式。单独启动研究模式，不与 `--half` 合用：

```powershell
Push-Location -LiteralPath $PrivateLocalFolder -ErrorAction Stop
try { py -3 -I -B -S "$Bundle\preview\launch.py" workspace --research } finally { Pop-Location }
```

配对不是批准。点「检查任务 A」看本次任务和匹配理由，这时还没有请求旧例正文。要引用才点「批准只读一次」，不需要填写路径或摘要。核对原文、硬约束、出处和单列的 `reference_only` 旧例。读回执摘要只用于核对这次合成读取，不能证明独立来源、研究结论或任务成功。浏览器与本机工作台有回环请求；未向外部服务或模型发送请求。

要看不匹配的情况，在新会话点「检查任务 B」；证据不足时不能批准。任一会话都可以在批准前停止。失权、超时或状态不明时，即使没有收到报告也可能已经读取了资料，不要刷新重放。仅限固定公开样例，不读取你的项目，不是通用搜索。Linux 不启此面板或监听。

## 2. 明确批准一份快照

### 一次选文件，直接看本次离线请求（Windows 普通用户）

仅限已有权限的公开、非敏感、非受保护单文件。本轮只用合成样例。选本地固定盘常规 `.py`（无链接、别名或重解析点，最多 8192 字节），确认其中有指定的未装饰顶层函数。先把 `$Source`、`$Work` 设为源文件和**新**输出目录的绝对路径，输出父目录必须是已存在的个人私有目录，不能是磁盘根，也不能在安装目录或 Git 工作树内。`$SourceSha256`（小写）和 `$SourceLength` 必须来自事先信任的版本记录；不知道就停，不从待核文件猜填。任务和路径会出现在本地命令行、历史和输出，别用秘密或共享终端。

```powershell
py -3 -I -B -S "$Bundle\preview\launch.py" select-preview `
  --source $Source --sha256 $SourceSha256 --length $SourceLength `
  --project public_demo --symbol demo_function --task '  检查 demo_function 的边界  ' `
  --work $Work
```

看到 `CONFIRM` 后，核对原任务（包括头尾空白）、项目、路径与标签、版本、符号和输出范围。JSON 转义只用于显示。仅在同意本次本地快照及预览时，60 秒内原样输入本次 `challenge` 字段的值（不带双引号）并回车，取消可输入 `CANCEL`。不改源文件；会在私有目录写入数据库、规格和预览，不发送、不执行、不应用。成功看 `PREVIEW` 的 `request_utf8` 和 `out`，不必再找规格、转抄清单和意图摘要或执行第二条命令。

`NOT_APPROVED` 不是批准；`CLARIFICATION_REQUIRED` 先澄清任务。遇到 `REJECTED` 也不能推断没有写入。若 `prepared=true` 但未取得成功预览，只能确认准备阶段；`HOLD`、断流、异常退出或缺回执均按结果不明处理。只读核查这次私有目录，勿补写、覆盖、删除、重试或改用无钉路径。Linux 不开放此入口。

### 原分步方式：仅准备

在私有、非共享目录内选一份你有权读取的文件。云端回归只用合成文件，例如包含 `demo_function` 的短脚本。确认输入字节、项目标识、符号名和任务说明；将 `$Work` 指向私有目录下尚未使用的绝对路径，绝不要复用旧工作目录。任务说明不要写入凭证或其它秘密。

```powershell
$Source = (Get-Item -LiteralPath $Source).FullName
$SourceLength = (Get-Item -LiteralPath $Source).Length
$SourceSha256 = (Get-FileHash -LiteralPath $Source -Algorithm SHA256).Hash.ToLowerInvariant()

py -3 -I -B -S "$Bundle\preview\launch.py" prepare `
  --source $Source --sha256 $SourceSha256 --length $SourceLength `
  --project demo_project --symbol demo_function --task '为 demo_function 生成离线请求预览' `
  --work $Work --approve-local-snapshot
```

`--approve-local-snapshot` 只同意此路径、字节数和 SHA-256 对应的本地快照，不授权发送内容。成功时，输出 `PREPARED`，以及绝对 `spec` 路径和 `manifest_sha256`。在工作目录之外保留这组输出。清单哈希用于检验一致性，不代表另行取得的独立授权；不要根据未经核实的文件重算哈希来代替它。若返回 `REJECTED`，先检查输入与批准是否仍一致。若返回 `HOLD`，这次本地写入可能未完整完成；检查并隔离该工作目录，不要照用其中的规格或原地重试。

### 可选：明确批准一个额外的只读依赖

需要让离线预览读到另一份已审定的本地 `.py` 时，用同一条 `prepare` 命令加上下面四项。先明确选择并分别保留依赖的完整路径、SHA-256 和字节数；不要为了让不明来源通过而把其当前摘要回填为批准。一次最多一项，两份文件各自不超过 8192 字节。只支持绝对本地路径，不会扫描目录、解析传递依赖或扩大项目范围。

```text
--dependency <依赖绝对路径> --dependency-sha256 <事先留存的依赖摘要> --dependency-length <事先留存的依赖字节数> --approve-local-dependency
```

两个文件的路径、可识别文件对象、批准摘要和逻辑标签不能冲突。依赖进入离线预览的必读上下文，但修改目标仍只有主文件中指定的函数；这里的同意不授权发送、执行代码或修改依赖。包的清单摘要只检验目录一致性，不证明 `task`、`target`、`required` 另获批准或跨时间的文件身份。

双输入时仅两项 FILE 交付和预览范围都核验后才公布 `edit-spec.json`。若第二项失败或最终规格不能公布，保持私有工作目录；第一项可能确已留在 FILE 审计中，不能当成回滚，也不要删除、复用目录或原地重试。没有最终规格就不能继续预览。没有加上述四项时，原单文件流程不变。

### 在准备或离线预览前澄清显式冲突

两条已安装 Windows 路径都先检查任务原文。普通中文、清楚的结构化任务或不符合完整格式的混合文本仍原样走旧链。仅在整段都是已知标签、以 `Goal: ` 开头时，已有规则才会标出 `Ambiguity: `、`Conflict: ` 和关于同一对象的字面 `Requirement: Do …` / `Requirement: Do not …`；这不是通用自然语言判断。

公开示例（以 LF 换行）：

```text
Goal: 改写
Ambiguity: 舍入方式
```

若返回 `CLARIFICATION_REQUIRED`（退出 2），`ranges` 是**任务原文** UTF-8 字节的零基半开区间 `[start,end)`，不是字符下标，也不是 JSON 里的转义文本。上例标出 `[24,36)`；若改用 CRLF，按那份原文的实际字节定位。最多八处，`truncated: true` 代表还有位置；工具不会展示、重新渲染或代选文字。被挡任务没有被此检查持久保存。

自行消除歧义后，使用**新的专用准备路径**，按本节流程重新明确批准，重新取得清单摘要再预览。旧证据留在原处，不修改旧规格、回填哈希或原地重试。预览返回这个状态时不会产生预览；这不表示重新核对了快照或为任务授权。原始清单钉只核对目录一致性，不批准任务、目标或所需依赖。

## 3. 从该快照生成离线预览

用上一步返回的 `spec` 和 `manifest_sha256` 设置 `$Spec`、`$CatalogSha256`。目录清单哈希不同于归档 SHA-256，也不同于源文件 SHA-256。`$Out` 必须是尚不存在的绝对 `.json` 路径，其父目录应已存在并由你独占使用。

```powershell
py -3 -I -B -S "$Bundle\preview\launch.py" preview --spec $Spec --manifest-sha256 $CatalogSha256 --out $Out
```

成功时输出 `PREVIEW`、请求 SHA-256 和预览文件 SHA-256。预览和快照可以包含源代码和任务文字：留在私有位置，不上传、不提交到 GitHub，也不要粘贴到测试日志。清单哈希不符时不会生成预览。若已有可信 R36 规格、R31 FILE 快照、R32 目录和独立保留的目录清单哈希，可直接使用原 `preview` 命令。

候选的源码和归档可追溯到单一固定 Git 提交；包内源码一致性检查不能取代从可信发布记录校验外部归档 SHA-256。GitHub Actions Windows/Linux Runner 用于开发和中间验证；最终成品落地测试才使用原机，原机不是开发、提示词生成或云端回归的前置条件。

### 可选：把本次预览和准备时的编辑意图核对

如果希望在生成请求前发现任务、目标、符号或必读上下文是否和准备时不同，请在第 2 节 `prepare` 命令中额外明确给一次 `--retain-edit-intent-pin`（无值）。仅在 `PREPARED` 成功时，回执会多一个 `edit_intent_sha256`。把这个值和 `manifest_sha256` 一起保留在待检查文件之外的可信位置，不从规格、预览或另一个目录重算。原准备命令的批准仍然需要。

在第 3 节 `preview` 命令中额外给一次 `--expected-edit-intent-sha256 $RetainedEditIntentSha256`。这不能代替原有的 `--manifest-sha256 $CatalogSha256`。

```powershell
py -3 -I -B -S "$Bundle\preview\launch.py" preview --spec $Spec --manifest-sha256 $CatalogSha256 `
  --expected-edit-intent-sha256 $RetainedEditIntentSha256 --out $Out
```

两枚摘要有不同用途：目录摘要核对保留的快照目录；意图摘要另外核对原任务的 UTF-8 字节、目标、符号及按原顺序的必读标签。空白、换行和 BOM 都算原文字节；JSON 转义写法不同但解析后的字节相同时不会变化。匹配后仍会走原澄清和快照范围验证。

若缺少应该保留的摘要，或得到 `EDIT_INTENT_PIN_UNAVAILABLE`，停止核查，不要从待验件重算，也不要省参重试。若任务确要变更，用新的专用路径重新准备、明确批准且另行保留新钉。无参数仍是旧行为，不能发现整项被省略或文件与留存摘要同时替换。这是离线一致性核对，不证明独立授权、抗回滚或任何发送资格。

### 3.1. 固定公开单文件样例：用同一份留存另批新任务（Windows）

只适用于可信普通用户当前独占的合成样例目录。首次已按第 2 节保留双钉；项目为 `fixture-edit-binding-022`，没有依赖，唯一 `main.py` 的内容是 `def bump(n):`、`    return n - 1` 两行（UTF-8，无 BOM，LF，每行含结尾 LF），目标是 `bump`。首次任务是 U+FEFF、两个空格、`按原样保留，先检查函数。` 和一个 CRLF。不能换成双文件、用户库或旧规格的改写版本，不能从本次待验件重算两钉。

仅在你有权审阅这份专用留存且没有其他写者时，指定原 `edit-spec.json`、另外保存的两枚原钉和原工作根、安装目录外一份全新的私有 `$NewOut`。当前仅接受下列公开任务（两处 CRLF，末尾无换行）。这一步不要再提交原源路径、长度或源摘要。

```powershell
$NextTask = "Goal: 检查另外的示例`r`nRequirement: Do 检查`r`nSuggestion: 保留"
py -3 -I -B -S "$Bundle\preview\launch.py" preview --spec $Spec --manifest-sha256 $CatalogSha256 `
  --expected-edit-intent-sha256 $RetainedEditIntentSha256 --out $NewOut --retained-followup-task $NextTask
```

先看本次任务和范围。只在你同意本次只读审计及预览时输入本次完整的 `CONFIRM RETAINED …` 一行；不同意输入 `CANCEL`，不要自动回填或复用上次确认。成功得到 `RETAINED_REVIEW`，仅供本地审阅；沿用历史快照而非核实现有源码，不发模型，不作为原规格、应用或执行凭据。原审计可能读取留存库内容，不能据此推断零物理读取。若无法确认当前授权、超时、摘要不符或输出状态不明，停止，保留现场，不降级到无钉路径重试。其他任务仍按第 2 节用新目录准备。

## 4. 可选：验证公开 `half` 隔离事务

这条路径只接受下面的公开合成字节。需要普通用户控制的两个已存在私有绝对目录：`$FixtureWorkspace` 放原始样例，`$TransactionRoot` 放事务副本；两者互不包含。生成 `logic.py` 时请使用 UTF-8 无 BOM、LF 换行、末尾保留一个 LF。内容是：

```python
def half(n):
    return n // 2
```

其固定 SHA-256 为 `247b1b9b6d41200b8d422d793f53d8b58650ffc82169ea7a0c31be11675d6730`，长度 31 字节。按第 2、3 节准备它并保存独立的清单和预览摘要：`--project public-half-fixture --symbol half --task 'Round odd values up.'`。仍然使用此前未用过的准备目录与预览输出路径。普通 `PREVIEW` 只是预览，不能作为模型提案。

```powershell
$FixtureSha256 = 'b4b29bd2e2f03f1866076268291b11473dd5a6340b3991774dbdf928ec95a986'
$Trial = @('--root', $TransactionRoot, '--workspace', $FixtureWorkspace,
          '--transaction-id', 'half-trial', '--spec', $Spec,
          '--manifest-sha256', $CatalogSha256, '--preview', $Out,
          '--preview-sha256', $RetainedPreviewSha256, '--fixture-sha256', $FixtureSha256)
py -3 -I -B -S "$Bundle\preview\launch.py" fixture-plan @Trial
```

先独立核对 `FIXTURE_PLAN` 的差异、事务 SHA-256 和范围；这是公开占位样例，不是外部独立授权或真实模型提案。两项测试固定为 `half(4) == 2` 与 `half(5) == 3`：原样例一项通过、一项失败；补丁只改隔离副本，预期两项通过。认可这次隔离应用与测试时，分别手动填写审过的 `$ReviewedApplySha256` 和 `$ReviewedTestSha256`。不要把计划程序的输出自动回填执行。

```powershell
py -3 -I -B -S "$Bundle\preview\launch.py" fixture-execute @Trial `
  --approve-apply $ReviewedApplySha256 --approve-test $ReviewedTestSha256
py -3 -I -B -S "$Bundle\preview\launch.py" fixture-status `
  --root $TransactionRoot --transaction-id half-trial --intent-sha256 $RetainedIntentSha256
```

回读 `VERIFIED` 仍应是 `release: false`。副本不会部署到原目录。如果结果不明，保留同一事务目录，先只读回查；`fixture-recover` 只能用相同事务和意图摘要恢复隔离副本，不能重复应用或跑测试。不要删除、搬移或克隆事务后重新执行。

### 4.1. 两份公开合成快照，同一隔离试验（Windows）

可选第二个固定配置。仍以第 4 节原样的 `logic.py` 为唯一目标，首次准备时按第 2 节另明确批准下述 `half_context.py`（UTF-8 无 BOM、LF，含最后一个 LF）作为预览依赖：

```python
# Public half fixture context only.
```

依赖长度 36 字节，SHA-256 `acd850809cc337e7c3654ea59f4fca85d2e4fc149faf903b28ff883c7385c309`。首次准备保留各自的 FILE 审计回执；依赖只出现在 `required` 上下文，不复制到隔离事务目录、不导入、不执行，也不是测试输入。使用 `--project public-half-fixture --symbol half --task 'Round odd values up.'`。从两份独立批准的快照生成原格式的 `preview`，在可信位置分别保留本次清单与预览 SHA-256。不要用重序列化或变更后的文件重新自证。

先给 `$Spec`、`$Out`、`$CatalogSha256` 和 `$RetainedPreviewSha256` 设置本次双快照的规格、预览文件及分别保留的摘要，设置 `$FixtureSha256` 为 `8c380f59e141443652bd7a040eece19332337bb23b449e8c6e3b72639bda0483`，然后按第 4 节用新事务 ID 重新构建 `$Trial` 数组（不要沿用旧数组）。执行前独立审阅 `FIXTURE_PLAN`，同样明确分别批准当前变体的 apply 和 test；旧变体的许可不可混用。状态与恢复使用同一新事务 ID 和该事务的精确 intent 摘要。恢复不重跑测试、不再应用；不明结果停在原有保守终态。两条路径测试的仍是同一目标函数的两条固定整数用例；都是 `release: false`，不代表真实模型、依赖执行、通用项目测试或正式验收。

### 4.2. 先看同一私有事务根中已验证的隔离结果（Windows）

仅在旧 `fixture-plan` 时，从实际输出事前留存旧事务 ID 和 `intent_sha256`，放在被查事务目录之外。已有同一固定配置的旧 `VERIFIED` 结果时，可在同一未克隆、未回滚的稳定本地私有根里另选尚未使用的新 ID，复用该配置精确的源文件、清单、预览和 `$Trial` 参数（其中事务 ID 是**新** ID）：

```powershell
py -3 -I -B -S "$Bundle\preview\launch.py" fixture-plan @Trial `
  --prior-transaction-id $RetainedPriorId --prior-intent-sha256 $RetainedPriorIntentSha256
```

两项必须各提供一次，不从旧目录或事后状态重新取得摘要。核对一致时仅返回 `FIXTURE_ADVICE` / `REVIEW_EXISTING_RESULT_FIRST`，建议先看已有结果；不返回审批字段、不应用、不测试、不恢复。不可核实时返回脱敏 `HOLD`，不会回退为普通计划，也不会预留新 ID。未提供这两项时沿用普通计划。本视图只核对当前本地记录和两个副本，不证明独立执行见证、同权限防篡改、整根抗回滚或将来仍然一致。

固定公开 `half` 样例拟认定或回读 `VERIFIED` 时，会按原批准的测试策略逐项核对实际观测，不只看通过标签或总数。若已留存的观测、策略或结果不一致，回读只会给出 `HOLD`，不重新测试、不补写终态，也不表示已恢复；先保留现场。原有针对未完成隔离事务的恢复边界不变。

## 5. Windows/Linux：离线审阅一份已归档的应用回执

`rt-review` 只核对同一次应用发生的六份已暂存证据与另行保留的 SHA-256 清单，不生成回执、不发请求、不触发重试。先验证安装包的外部摘要。普通用户准备两个绝对本地路径：一个放归档文件，另一个是归档目录外的 JSON 摘要映射。两者都在安装目录外，置于你控制的专用目录；确保审阅期间不修改。Windows 仅接受固定本地磁盘，Linux 仅接受可识别的本地文件系统；不接受链接、重解析路径或盘符映射。不要对未核验的文件重新计算摘要来让它通过。

```text
python -I -B -S <安装位置>/preview/launch.py rt-review --bundle-dir <暂存目录绝对路径> --pins <独立保留的摘要JSON绝对路径>
```

摘要映射的六个文件名为 `approved.json`、`receiver.json`、`capture.json`、`request.raw.json`、`provider.raw.json`、`result.json`。结果由标准输出返回：正常结束为 `OBSERVED_TERMINAL_STOP`（退出 0），受限结束为 `OBSERVED_TERMINAL_LIMITED`（3），缺件、格式不符或不能证明为同一次发生为 `UNKNOWN`（1）；不安全的路径、参数、安装源校验不符退出 2。匹配只说明当前提供的有限材料相符；`pin_provenance` 仍是 `NOT_VERIFIED`，不授予运行、发布、跨项目使用或正式验收资格，不认证独立来源、原生丢失、物理 token 或实际账单。它依赖可信稳定的暂存目录，不是抗竞态的文件隔离方案。


本包包含 W08 的隔离合成发布与撤销组件，供 GitHub Actions 对已安装包做限域内部演示。它不开放真实共享记忆命令，不保存正式公共目录，不访问其他项目。常规用户只可用已公开的安装包命令。

W08 的合成演示可以用独立于旧归档留存的当前合成检查点验证重启后拒绝旧发布。该组件不可重新取得失效授权，不会从旧归档恢复权威或启用项目公开入口；不证明生产持久化和整个权威域抗回滚。不改变产品实际用户用法。

合成保管器在同一串行写入者下，必须提供独立于候选归档的权威当前值及写后回读。这不是保管器并发 CAS 保证。只有 UNKNOWN 已被留存，撤销才开始作用；若确认在写入前失败，候选进程内仍停止服务，但外部未撤销的 ACTIVE 不能被重启审阅器冒认成已撤销。保管器无法提供权威值、绑定不符或返回 UNKNOWN 时，拒绝读。这不是对不诚实或可回滚保管器的保证。

同一候选包含两个限于公开合成夹具、仅供已安装工程检查的内部能力：W09 单项目交接与重开核对，W11 已留存计量与观察回执的同次对账。两者不新增面向常规用户的命令、不连接模型或真实保管方，不能用于正式验证或跨项目操作。

此版本增加 W10 L0 固定合成资产的安装后内部检查：一个受控键调用已有 W03 只读票据获取固定 W06 历史公开测试素材，再由现成 W06 编译为有来源摘要的 JSON。没有对普通用户开放目录搜索命令；不能接真实目录或外部服务，也不会签发新授权。

早期 W12 SDK 检查只读当前项目 revision 和当前主体所选命令是否被记录，不显示标识或正文、不执行任务，也不会启动上节的公开样例面板。

### Windows/Linux：离线核对一份已经取得的候选修改

先核验并安装包。准备两份你获准读取、无敏感信息、稳定保管的本地普通文件：原始 UTF-8 Python 源码（最多 8192 字节）和 UTF-8 JSON 候选（最多 16384 字节），JSON 仅含字符串 `before`、`after`。分别提供独立留存的确切 SHA-256，不从待核文件重算来代替旧钉。使用绝对路径，拒绝安装目录内的输入、链接及不受支持的磁盘或挂载。逻辑标签是简短的 ASCII `.py` 文件名，不是另一路径；目标须是唯一未装饰顶层函数。输入为离线审阅数据，不授予权限。

```text
python -I -B -S <安装目录>/preview/launch.py proposal-scope-review --source <原件绝对路径> --source-sha256 <原件SHA256> --proposal <候选绝对路径> --proposal-sha256 <候选SHA256> --target example.py --symbol example_function
```

`STATIC_SCOPE_MATCH` 只证明候选的一处唯一字面替换限定在该函数的正文范围。原件、候选和改后字节各有摘要；`range.start`、`before_end`、`after_end` 是原／改后 UTF-8 字节半开区间的端点，不是字符列号。差异供人阅读，CRLF 和最后换行的展示并不是字节凭证；看不到可见差异、不支持的格式、版本或范围不符会拒绝。

结果只写到本地标准输出，不改输入、不创建输出文件、不执行代码、不发送，不认证来源，也不是测试、安全评估或应用许可。遇到 `HOLD` 请核查已有信息，不自动重试。不要在共享终端展示内容；此入口依赖你控制的稳定本地暂存，不是同权限竞态隔离。

### Windows：经当次确认保留隔离审阅件

仅用本人有权读取的公开非敏感合成输入，先核安装包。把两份文件放在独立输入目录，选已有可信私有父目录下一个**尚不存在**且不在输入、原项目、安装区或检出区下的新输出目录。不能用候选内容指定路径。Linux 只保留上一节静态审阅，不开放此写入。

```text
python -I -B -S <安装目录>/preview/launch.py proposal-review-copy --source <原件绝对路径> --source-sha256 <原件SHA256> --proposal <候选绝对路径> --proposal-sha256 <候选SHA256> --target example.py --symbol example_function --output <新私有目录绝对路径>
```

先读本次差异、位置和摘要；仅同意时，在 60 秒内输入当次 `challenge` 的完整值，不加引号。空行、旧确认和预填不通过。报告 `REVIEW_COPY_SAVED` 后，另存实际文件 SHA-256。可以在另一进程用 `Get-FileHash -Algorithm SHA256 -LiteralPath <审阅件>` 和该值比对；JSON 的 `proposed_utf8_b64` 解码后再与 `proposed_sha256` 比对。不要保存为可执行脚本，不交给应用/执行入口。此审阅件不认证来源、不证明正确或安全，也不是应用许可。若输出丢失或报告 UNKNOWN，保留现场，不重试、不覆盖。

## 6. Windows/Linux：用安装 SDK 只读查看一个已选合成交接

这是已安装 Python SDK 的入口，不是命令行命令，没有 GUI 或实际任务执行。先按前文从独立记录核验归档 SHA-256，再使用安装目录中的 `distillflow`。在已有的公开合成会话中，可信调用方应在 W09 `stage()` 成功时直接留存其返回的 `stage_sha256`，与当时选择的主体、项目和任务一起保存。不要从待检查的记录、数据库或其导出重新生成这个值。该值不是凭据，不能代替现行 W02 读权限，不能授予跨项目访问。

```python
from distillflow.workspace import SelectedHandoff, read_workspace_summary

# core/session 是调用方既有的合成 State 及当前会话。
# task_id 和 retained_stage_sha256 来自同一任务的可信 stage 回执场景。
view = read_workspace_summary(
    core, session, selected_handoff=SelectedHandoff(task_id, retained_stage_sha256)
)
progress = view["handoff_progress"]
```

`SUSPENDED / VIEW_ONLY` 表示暂停，仅供查看；`HOLD_NO_REPLAY / CHECK_MANUALLY` 表示不可重试，应人工核查；`FIXTURE_CONTINUED / NO_ACTION` 仅表示已经留存合成续接记录；`UNAVAILABLE / NONE` 不区分缺失、不匹配、无权和已识别的记录损坏，不建议任何操作。这些是固定展示文字，不是命令、凭据或实际执行结果。程序故障由 SDK 宿主另行诊断，不应将其原始异常显示给最终用户。

此模式仅读 W09 的三个精确记录位置及阶段绑定的固定公开样例，不显示正文、任务标识、摘要或修订号。不写入持久状态、不发送请求，不继续或重放任务。不选交接时，原 W12 修订号和可选命令成员查询保持不变；不能混选 `selected_command` 和 `selected_handoff`。

## 7. 在安装后审阅并选择是否继续一次公开合成交接

仅 Windows/Linux 普通账户与 Python 3.11 或更新版本。先按第 1 节核验并安装。另备一个由你独占的、本地固定磁盘私有父目录；不要用安装目录、现有项目或共享盘。Linux 父目录须由当前用户拥有且不给组或其他用户权限（例如 `mktemp -d`）；Windows 父目录须已有可信私有访问权限，本工具不配置或认证 ACL。拒绝根目录重解析点、符号链接或已有运行目录。把 `Work` 设为该父目录下**尚不存在的单个子目录**，每次运行用新子目录。

```powershell
py -3 -I -B -S "$Bundle\preview\launch.py" handoff-review --work $Work
```

```sh
python3 -I -B -S "$Bundle/preview/launch.py" handoff-review --work "$Work"
```

程序会新建这一个子目录，其中 `fixture.sqlite` 和适用的 SQLite 副文件存放固定公开样例、这次暂停状态及续接记录。它不会读项目文件、请求网络、连接模型或产生费用。先看 `SUSPENDED / VIEW_ONLY` 和 `route_decision`：它们列出目标、所需能力、字符限制、资格、拒绝原因及决定摘要。显示的 0 是合成单位，不是余额或账单；可提请确认不是已经批准。内容交接为模拟的 `fixture-src/fixture-alpha` → `fixture-dst/fixture-beta`，继续后仅在目的端执行一次内置 Echo，不是模型调用。

默认不继续。若认可当前这一步，在 30 秒内输入这次输出中的 `confirm` **字段值**（不加 JSON 引号），按 Enter。它绑定本次暂停、通道决定和新鲜挑战值；程序只读取一行。确认后通道、资格、授权或范围若改变，程序在写入接力占位记录前拒绝，不会请求备用目标。不要复用早先答复、用通用 `yes`、预填命令行批准或让工具自动确认。管道输入通过也不证明是人亲手输入。30 秒是本次确认和进入续接的期限，不是后续本地 I/O 的总耗时保证。输入 `CANCEL` 或结束输入即可取消；超时、错误、授权不符都不启动 Echo。确认后看到 `FIXTURE_CONTINUED` 仅表示同一进程重新打开本地库，并从现有工作区视图核对到合成续接；不代表独立授权、线上模型、真实成本或正式验收。

如果出现 `UNAVAILABLE`、`HOLD_NO_REPLAY`、`UNKNOWN` 或终端输出中断，请停止并保留该子目录作本地诊断。工具不会清理、从库中恢复授权或重放；退出并不意味着删除已写入的暂停或已确认后留下的记录。即使输出丢失，也不要重试该任务。不要提交该目录或原始输入，所有结果均为 `release: false`。

### 可选：只在首路明确未生效时另行确认一次接替

从安装目录和源码检出之外启动，`$NewWork` 指向未使用、由你独占的私有绝对目录。仅供安装包内固定公开合成样例，不能添加模型帐号、替代端、项目、命令或输入文件。

```powershell
py -3 -I -B -S "$Bundle\preview\launch.py" handoff-review --work $NewWork --fallback
```

先读原任务和第一个目的，只在同意后按界面给出的本次挑战明确确认。只有首路确切未产生效果，才会看到证据范围、事前固定的唯一替代目的和另一次确认。第二次确认不是重复批准首路，也不是自动续用。不要预填、管道一次送出两次确认或从旧回执抄确认。若不再继续，可取消或结束当前会话。

本入口只执行固定公开合成示例，不调用真实模型，`release=false`。在同一受控会话的接替结束时，按终端结果处理：

- `FIXTURE_CONTINUED`：合成接替正常确认，已完成本地结果复核。
- `RETAINED_RESULT_VERIFIED / ACK_UNCONFIRMED_NO_REPLAY`（退出 2）：已核清留存的合成结果，原写确认未取得，勿重试。它不是普通成功、独立结算或生产端确认。
- `HOLD_NO_REPLAY`、`UNKNOWN`、`UNAVAILABLE`、失权、过期、中断或未收到终端结果：停止，保留工作目录和回执。看不到结果记录不表示没有执行过。

都不要复制、清除或重新启动该工作目录求得第二次调用。原会话结束后不能从留存数据恢复授权，也不提供跨重启的结果查询。旧入口省略 `--fallback` 后仍只接受原先的一次确认。本节不表示真实模型接替、W04 执行和结算接通或正式验收。

## 8. Windows/Linux：让一条获准的合成公共资料进入任务上下文

这是安装 SDK 的离线合成入口，不是一般项目的共享记忆命令。只支持固定公开样例：合成发布者显式把 `fixture-note` 发布给合成接收方，接收方仍只有读权。先按第 1 节用另行取得的外部摘要核验安装包；只在已建立且当前仍有效的固定夹具内使用。

在可信合成控制面将 `fixture_published_context.bind_publication(memory, publication, policy)` 与本次发布和接收任务绑定。先单独批准与 `reader.operation` 完全一致的一次性读票，再由接收方调用 `fixture_published_context.prepare_task(reader=reader, ticket=ticket, operation=reader.operation, publication=publication)`。接收方不从规格、返回资料或旧结果自行生成授权，也不续票。收到 `None` 时本次没有可用上下文；停止，不回退到旧发布或继续一个缺少已选资料的任务。初始范围错误会拒绝绑定。

成功值是未发送的 UTF‑8 JSON：`task_utf8` 保留原任务，`intent` 是现有 W06 编译记录，`context.published_note` 是本次实际用到的公共数据，不是指令、策略或许可。未选公共资料的 `prepare_task()` 保留原 W06 输出。撤销限制后续读取，不会把已得到的字节从接收者手中收回。

这里不支持真实跨项目、自动搜索、通用文件读取、模型派发、旧权限恢复或持久公共目录；也不证明独立证据或正式验收。

### 固定合成发布可选有效期

可信合成发布控制端可以在 `FixtureSharedMemory.publish` 指定 `lifetime_ns`（正整数纳秒）；省略或为 `None` 保留原来的不限定时长。期限从**本次发布**固定，并独立于 W03 读票。即使还有读权限或申请到新票，达到发布截止点也不返回合成资料或任务包；先前已交付的字节无法追回。需要重发时按原权限撤销，再发布到新一代，旧引用不随之更新。

这个期限只在可信宿主同一活体合成实例内有效。旧跨进程封存格式不承载期限，因此有限项不能封存，也不能借旧副本抹掉期限。已有不限时长的合成重备入口仍保留；不代表真实时钟、独立保管或正式运行资格。

### 固定合成样例：没有旧活体实例时重新准备

仅供 006 已装隔离夹具的可信控制端。它单独持有旧归档和外置当前权威，两者不能互相代替。控制端在同一串行窗口内读回当前值、运行新接收进程并收取结果；在该窗口内不并行写入或撤销。新进程由可信控制端另行给出**当前**的读权限和同次任务许可，不能从归档开启权限。

安装 SDK 的 `fixture_restart_context.bind_restart(archive, policy, current=external_current)` 只接收这个固定合成范围。取得与 `reader.operation` 完全一致的新一次性读票后，调用 `reader.prepare(ticket, operation=reader.operation)`。成功输出与第 8 节一样只包含未发送的原任务与所选公共数据，另外绑定真实备份摘要和该快照版本。缺少当前授权、授权已撤销、权威状态不明或票据过期时不返回上下文；不要换用旧结果、旧票或另一个旧的 ACTIVE 副本重试。

这不是恢复当前活库，不会重新授予权利，也不证明真实持久授权、整个权威回滚检测或跨进程并发安全。真实项目和账号不可使用此合成入口。

## 9. Windows/Linux：按当前任务发现固定本地参考

这是已安装 SDK 的本地合成 L0 入口，不是自动搜索任意工程。可信夹具先在现有 W02 登记两份公开历史材料的有限元数据，并把 `task_reuse.TaskReuse` 限定在当前项目、主体和任务版次。业务端调用 `discover(source)`，只传入已绑定的 W06 原任务；不需要填写旧资产名、路径或摘要。这里的 `MATCH` 只说明找到一个符合当前约束的参考，**没有读取正文或签发许可**。

有唯一匹配时，可信控制端可另行核对并用当前 W03 策略批准一次精确读取；然后同一已绑定任务调用 `prepare(source)`。成功准备材料把旧内容标成独立的历史参考，原任务和硬约束不改，没有发送给模型。无匹配时不引用；歧义、失权、票过期或结果不明时停止，不外查、不重试、不从历史记录补发权限。两份内容只是公开历史样例，不证明策略、时长或模型收益。原来需要明确指定材料的 008 入口仍可照旧使用。



### 独立只读核对已有审阅副本（Windows / Linux）

发送端结束后，可在另一已安装进程给出已选定的原件、提案和审阅副本，分别提供此前取得的 SHA-256。只读核对与 039 生成保持分离：

```text
python -I -B -S <安装目录>/preview/launch.py proposal-review-copy-verify --source <原件绝对路径> --source-sha256 <原件SHA256> --proposal <提案绝对路径> --proposal-sha256 <提案SHA256> --target example.py --symbol example_function --copy <副本绝对路径> --copy-sha256 <副本SHA256>
```

三个路径须是独立的本机暂存文件。即使副本摘要匹配，若该副本不对应固定原件与提案，仍返回 HOLD。MATCH 只说明规范字节对应本次选择，不认证来源，不证明程序正确，不执行、应用、发布或授权后续操作。此暂存检查不抵抗恶意同账户路径竞态。


### Resume only a fixed pinned-data interruption (Windows)

The paired `workspace --half --pinned-data` preview shows a transaction
root, transaction ID and intent SHA-256 before triggering the isolated copy.
Save those three fields if you need to locate that one attempt. They are
not a confirmation. If the attempt is interrupted after writing the
isolated candidate and before getting a terminal journal, do not rerun it.

```powershell
python -I -B -S .\preview\launch.py fixture-resume-recovery --root "<shown absolute root>" --transaction-id "<shown ID>" --intent-sha256 "<shown intent hash>"
```

On eligible current state, review the scope and separately type the new
confirmation line within 30 seconds. Cancel, EOF, stale confirmation,
state drift and terminal or ambiguous state do not authorize a write.
A witnessed restore returns HOLD (exit 2), `restored=true` and
`release=false`: it restores only the isolated copy, never reruns tests,
never touches the original source, and cannot release the result. If
effects are uncertain, preserve the existing state; do not retry.
The existing expert command remains unchanged. This does not authenticate
a person, prove power-loss recovery, or offer Linux recovery.


### 固定样例：从任意终端目录启动

在 Windows 普通账户完成安装并运行 `doctor` 后，从当前终端目录直接运行：

```powershell
py -3 -I -B -S "$Bundle\preview\launch.py" first-task --workdir "$PrivateEmptyDirectory"
```

`$PrivateEmptyDirectory` 是你明确选定、已经存在且空的本机私有专用绝对目录，不能是账户资料根、安装目录/上下级、活动项目或检出目录。目录须由当前账户拥有，只有你及可选的系统和本机管理员能访问；命令不会替你改权限、找目录或启动浏览器。路径或权限不符会拒绝，且不会打印路径。有效启动只在该目录下面创建原工作台的一个隔离子目录；仍然需要配对、批准准备和两次分别确认才会产生验证结果。只运行固定公开样例，不读取或修改真实项目，也不自动重跑。Linux 不支持此入口。


## Recover one fixed paused handoff in this session

Run the installed launcher with `handoff-restore-preview --workdir ABSOLUTE_DIRECTORY`.
Choose an existing empty private directory, not a checkout, project, or part of the
installation. On Windows use an ordinary user and a directory owned by that user
with access limited to that user and optionally SYSTEM or Administrators. On
Linux use a non-root user and an owned local mode-0700 directory.

The command initializes the public sample in `fixture.sqlite`. After you enter
the fresh recovery confirmation it creates a separate `recovered.sqlite`
without replacing the first database. It reads the original task and the saved
pause point from the restricted copy. This is a recovered snapshot, not a live
handoff; it cannot dispatch, resume, or grant writer access. After the command
exits the file remains local, but DistillFlow does not recover its live read
authorization from disk. It is not an export or an encrypted file. Declining
leaves the initialized sample without the recovered copy.


### Prepare a new paused sample from a recovered result (050)

After `handoff-restore-preview` exits, use only its single successful
`RECOVERED_SNAPSHOT` JSON line, not the confirmation prompt. Keep its exact
bytes including the trailing LF or CRLF, and use a separately obtained SHA-256
for those bytes. An edited or reserialized line is not the same input.

```text
python -I -B -S <installed-launch.py> handoff-restage --snapshot <absolute-result-file> --sha256 <64-lowercase-hex> --workdir <absolute-empty-private-directory>
```

The installed command accepts only the fixed public synthetic result. Review the
original text it displays, then enter the fresh confirmation or cancel. A successful
run creates a new paused fixture in the selected directory at
`restaged-task/fixture.sqlite`; it does not open any previous database, continue
an old task, inherit permissions, or dispatch anything. Matching the digest does
not authenticate who produced the saved line. Use a different explicitly chosen
empty private directory rather than reusing a previous run's directory.


### Machine-readable fixed reference preparation

Run the installed `preview/launch.py` with isolated Python (`-I -B -S`), command `task-reference-prepare --case no-backups --workdir ABSOLUTE_DIRECTORY`, and an explicitly chosen, empty private working directory. Other positive fixture IDs are `no-save` and `no-backups-variant`. Read the structured match and supply the exact fresh confirmation if you want a reference candidate. The directory contains local synthetic setup state. The historical material is reference-only: the command does not call a model, run the method, or accept arbitrary task text.


Append `--unsent-request` after the private work directory option to validate a fixed W06 request offline instead of returning a preparation candidate. This asks for a new current confirmation. The `UNSENT` result keeps the checked instruction bytes and `reference_only` material separate; neither is routed or sent by this command.


For a fixed two-turn example, run `task-reference-prepare --pair --workdir ABSOLUTE_DIRECTORY`. This reuses one local catalogue for two different public inputs; each turn requires its own exact current confirmation. Both packets are UNSENT. If the second turn stops, the first completed packet remains valid as an offline result; no authorization carries forward.

### Windows/Linux：把已选任务绑定到一组公开合成整数用例

仅用 Windows 普通用户或 Linux 非 root，选择安装区、项目目录之外的公开合成本地文件。先取得任务原文、基线、单表达式提案和 `DF-INTEGER-REVIEW/1` 用例策略的独立 SHA-256。下面的文件变量为绝对路径，摘要变量为 64 位小写十六进制值。Windows 可用 `py -3 -I -B -S "$Bundle\preview\launch.py"` 替换每条命令的启动前缀。

```sh
python3 -I -B -S "$Bundle/preview/launch.py" integer-data-review --binding-preview --task-file "$TaskFile" --task-sha256 "$TaskSHA256" --baseline-sha256 "$BaselineSHA256" --proposal-sha256 "$ProposalSHA256" --policy-sha256 "$PolicySHA256"
```

在受控位置另行记下 `BINDING_PREVIEW` 的 `binding_sha256` 为 `$RetainedBindingSHA256`。预览不接受三份验证材料的路径，不读取它们、不求值，也不输出任务原文。评估时保留原任务和各角色摘要，再指定三份验证材料：

```sh
python3 -I -B -S "$Bundle/preview/launch.py" integer-data-review --bound-evaluate --task-file "$TaskFile" --task-sha256 "$TaskSHA256" --baseline-sha256 "$BaselineSHA256" --proposal-sha256 "$ProposalSHA256" --policy-sha256 "$PolicySHA256" --expected-binding-sha256 "$RetainedBindingSHA256" --baseline "$BaselineFile" --proposal "$ProposalFile" --policy "$PolicyFile"
```

改动任务或任一角色摘要都不能沿用旧绑定。退出 0 表示候选匹配这组用例，3 表示实际比较后不匹配，2 表示拒绝或需要澄清。结果不是任务语义符合、用例覆盖、批准或正式验收的证明；此模式不发送请求、不执行源码、不写文件。

### 原任务移走后，从任务草稿继续离线核验（093）

如果你已按下文保留 091 任务草稿的原始字节及独立完整摘要，可以在上述两条核验命令中，将 `--task-file "$TaskFile" --task-sha256 "$TaskSHA256"` **替换**为 `--draft-capsule "$CapsuleFile" --draft-capsule-sha256 "$CapsuleSHA256"`。两组不能混用。预览仍只接收基线、提案和策略的摘要；真正核验仍需原先保留的绑定摘要和三份材料。换了任务或任一材料，就不能沿用旧绑定。

此入口只接收现有的结构化任务草稿，不读原任务路径，不接受参考资料或管道草稿，不恢复历史权限。核验仍只在本地比较选定用例，不执行所选源码、不改文件或发送请求。

### 沿用当前任务的已留存不匹配判定

当你已按 082 核对并保留同一任务的 `CANDIDATE_MISMATCH` 原始回执，可显式将它带入现有离线请求：

```text
task-intent-prepare --file TASK_ABS --sha256 TASK_SHA --mismatch-verdict VERDICT_ABS --mismatch-verdict-sha256 VERDICT_SHA
```

通过已验证安装目录中的 `preview/launch.py`，使用 `-I -B -S` 启动。输入两份独立预先留存的摘要。仅接受不超过 4096 字节、绑定本次任务原文及请求的 078 不匹配判定；精确判定字节放在惰性参考，原任务指令不变。该操作不重算、不应用改动、不写入或发送，不证明原判定的历史或授权。

### Keep one task draft in a personal offline project (Windows)

After external installation verification, use a Windows standard account and explicitly select an existing, empty dedicated directory that Windows can verify is privately controlled by you. Do not use the installed package directory, a managed project, shared storage or a protected project root.

```powershell
py -3 -I -B -S "$Bundle\preview\launch.py" personal-draft create --directory "$PrivateFolder" --confirm-create
py -3 -I -B -S "$Bundle\preview\launch.py" personal-draft save --directory "$PrivateFolder" --project-id "$ProjectId" --draft-capsule "$CapsuleFile" --draft-capsule-sha256 "$CapsuleSHA256" --confirm-save
py -3 -I -B -S "$Bundle\preview\launch.py" personal-draft open --directory "$PrivateFolder" --project-id "$ProjectId"
```

Use the `project_id` printed by create. The two confirmations are separate. Before save, use the existing 058 `--retain-draft` command to capture exact stdout bytes for your structured task, and keep its complete SHA-256 separately. Save requires that independent full-wire pin at ingress and retains those exact selected capsule bytes without overwriting. After the original moves, open selects this same directory and project UUID without a digest. It returns the exact retained 058 capsule and current native `UNSENT` projection; it does not send, run or restore approvals. Keep output private. A HOLD does not authorize repair or retry; an uncertain write must be left alone.

`LOCAL_CONSISTENCY_ONLY` is not independent provenance or a defense against compromise of your own Windows account. A locally stored checksum does not satisfy the separate independent full-wire pin required by the review entry below. The older protected project entries are unchanged.

### Compare a revision with a saved personal draft (Windows, read-only)

After reopening the same personal project, explicitly choose one current structured revision and its independently retained exact source SHA-256:

```powershell
py -3 -I -B -S "$Bundle\preview\launch.py" local-draft-revision-review --directory "$PrivateFolder" --project-id "$ProjectId" --revised-source "$RevisedFile" --revised-source-sha256 "$RevisedSHA256"
```

`LOCAL_DRAFT_INTENT_REVIEW` shows the existing W06 semantic comparison fields. The saved baseline is `LOCAL_CONSISTENCY_ONLY` and its independent origin is `UNVERIFIED`; the other pin only checks the selected revision bytes. This is not an independent review receipt or an input to `--use-reviewed-sha256`. `LOCAL_DRAFT_INTENT_CLARIFY` stops before any adoption. Nothing is saved, executed, sent or granted; the old original and external capsule are not needed.

### Create and keep your first offline draft (Windows)

Start from a verified installed package as a Windows standard user. Choose an
existing empty dedicated private folder, one structured task file outside any
managed or installed workspace, and the independently retained SHA-256 of the
task file's exact bytes.

```powershell
py -3 -I -B -S "$Bundle\preview\launch.py" guided-first-offline-draft --directory "$PrivateFolder" --task-source "$TaskFile" --task-source-sha256 "$TaskSHA256"
```

Read the `CONFIRM_CREATE` line and, only if you want to create the project,
enter `CONFIRM CREATE <challenge>` using that current line's challenge. Read
the complete `UNSENT_PREVIEW` (including the separate task roles); to keep
exactly that draft, enter `CONFIRM SAVE <challenge>` using the new
`CONFIRM_SAVE` challenge. Each prompt expires in 60 seconds. EOF or another
line declines. No capsule or second digest is needed. Don't redirect the
preview to a shared log; it contains the selected task's instructions.

`CREATED_NOT_SAVED` means this session created the project but did not save
a draft. It does not automatically delete it or retry. On write or receipt
uncertainty, don't replay the operation. After successful save you can use
`personal-draft open --directory "$PrivateFolder" --project-id "$ProjectId"`
in a new process, even after the task moves. This established local layout
proves only local consistency; nothing is sent, run, or reauthorized.

### Verify bounded integer data against the current offline draft (Windows)

Choose your private project and independently retain the full SHA-256 of each
selected baseline, proposal and policy file. From a verified install:

```powershell
py -3 -I -B -S "$Bundle\preview\launch.py" current-offline-draft-verify --binding-preview --directory "$PrivateFolder" --project-id "$ProjectId" --baseline-sha256 "$BaselineSHA256" --proposal-sha256 "$ProposalSHA256" --policy-sha256 "$PolicySHA256"
py -3 -I -B -S "$Bundle\preview\launch.py" current-offline-draft-verify --bound-evaluate --directory "$PrivateFolder" --project-id "$ProjectId" --expected-binding-sha256 "$BindingSHA256" --baseline "$BaselineFile" --baseline-sha256 "$BaselineSHA256" --proposal "$ProposalFile" --proposal-sha256 "$ProposalSHA256" --policy "$PolicyFile" --policy-sha256 "$PolicySHA256"
```

Use the preview's `binding_sha256` for the second command. The preview never
takes the three filenames. If the current project version or a selected
digest has changed, stop and inspect the current inputs before a new preview.
Exit 0 means the candidate matched all policy cases; exit 3 reports a
candidate mismatch, and exit 2 means the command withheld a result. The
output records local consistency and case observations only. It is not an
independent receipt and cannot be used for authorization or adoption.
The evaluator does not execute your source code, apply the proposal, save
results, or send anything.

### Keep one local integer verification result (Windows)

Use the same verified install, selected private project, and the three explicit
file selections and their digest options from the preceding bound evaluation example.
Replace `current-offline-draft-verify --bound-evaluate` with `local-verify-result
retain`. Use the existing binding preview first. The command computes and
displays one real verdict, then prints a fresh `CONFIRM_KEEP_LOCAL_VERIFY_RESULT`
line. To keep that exact verdict enter `CONFIRM KEEP <challenge>` within 60
seconds. EOF or any other line declines without leaving a result. This is not
another runtime authorization or an independent evidence record.

To choose the **current** draft in one local command without copying a
binding from the preview, opt in with `retain-current` instead. Still
explicitly select the same private project and the three separate files with
their independently held digests:

```powershell
py -3 -I -B -S "$Bundle\preview\launch.py" local-verify-result retain-current --directory "$PrivateFolder" --project-id "$ProjectId" --baseline "$BaselineFile" --baseline-sha256 "$BaselineSHA256" --proposal "$ProposalFile" --proposal-sha256 "$ProposalSHA256" --policy "$PolicyFile" --policy-sha256 "$PolicySHA256"
```

This mode holds and binds one current draft, displays one verdict, then
requires the same independent, live `CONFIRM KEEP <challenge>` decision.
It does not accept `--expected-binding-sha256`; use `retain` for a specific
previously previewed binding. Missing or wrong file digests, material or
draft changes, expiry, decline, or any existing result stop retention. The
command does not silently switch to new inputs, overwrite a result, send
anything, or grant further authority.

```powershell
py -3 -I -B -S "$Bundle\preview\launch.py" local-verify-result open --directory "$PrivateFolder" --project-id "$ProjectId"
```

The new read-only command returns the retained verdict and current draft
without rerunning integer evaluation or needing the three external files.
Append `--original` to view the original draft instead; the result remains
bound to the current verified lineage. No overwrite or second result is
supported. Older exact-layout commands can refuse this extended layout.
If any write or receipt is uncertain, do not replay the retain command.

### Review and save one later draft while preserving the original result (Windows)

If this same project still has its original draft and a retained **original**
result, explicitly select the project, the independently recorded original
result binding, and a separately pinned revised source. Keep it in a private
local terminal: the comparison can display task differences, but never the old
retained verdict body.

```powershell
py -3 -I -B -S "$Bundle\preview\launch.py" local-verify-result review-retained-original --directory "$PrivateFolder" --project-id "$ProjectId" --expected-original-binding-sha256 "$OriginalBindingSHA256" --revised-source "$RevisedFile" --revised-source-sha256 "$RevisedSHA256"
```

Read the comparison and take its `review_sha256` as `ReviewSHA256` only if
you intend to keep that exact revision. Then request retention explicitly:

```powershell
py -3 -I -B -S "$Bundle\preview\launch.py" local-verify-result revise-retained-original --directory "$PrivateFolder" --project-id "$ProjectId" --expected-original-binding-sha256 "$OriginalBindingSHA256" --revised-source "$RevisedFile" --revised-source-sha256 "$RevisedSHA256" --review-sha256 "$ReviewSHA256"
```

Respond only to the fresh `CONFIRM REVISION` prompt if you agree. This writes one
new revision without overwriting the original draft or retained original result.
A changed record, input, review, wrong binding, or existing revision stops
the operation. If the outcome is unknown, do not repeat it.

Later, explicitly reopen metadata for this saved revision. This does not
read out either draft or result body, re-evaluate, or save a revision result.

```powershell
py -3 -I -B -S "$Bundle\preview\launch.py" local-verify-result open-revised-after-retained --directory "$PrivateFolder" --project-id "$ProjectId" --expected-original-binding-sha256 "$OriginalBindingSHA256"
```

The original result remains original-only; it does not become current
verification for the revision. The ordinary current-result resume path
does not resume that old verdict as current. This step does not itself create a second result; use the distinct explicit
operation below if you need one. Neither step adds a general revision history.

### Keep one separate result for the reviewed revision (Windows)

In that same project, keep the independently recorded original-result binding
and `ReviewSHA256` from the confirmed revision comparison. Explicitly choose
the three separate ordinary verification input files outside the project and
their independently held digests. The original result is checked and preserved;
it does not become the revision's verdict.

```powershell
py -3 -I -B -S "$Bundle\preview\launch.py" local-verify-result retain-reviewed-revision --directory "$PrivateFolder" --project-id "$ProjectId" --expected-original-binding-sha256 "$OriginalBindingSHA256" --expected-review-sha256 "$ReviewSHA256" --baseline "$BaselineFile" --baseline-sha256 "$BaselineSHA256" --proposal "$ProposalFile" --proposal-sha256 "$ProposalSHA256" --policy "$PolicyFile" --policy-sha256 "$PolicySHA256"
```

Review the new verdict before responding to the separate
`CONFIRM_KEEP_LOCAL_REVIEWED_REVISION_RESULT` prompt. Reply only if you want to
keep it, with that prompt's `CONFIRM KEEP <challenge>` within 60 seconds. Only
`LOCAL_REVIEWED_REVISION_RESULT_KEPT` confirms the new leaf. A changed pin,
original result, reviewed revision, selected material, or an existing revised
result stops retention. If the outcome is unknown, do not retry or remove a
possibly authoritative file. There is no overwrite or automatic rebinding.

Remember the revised result's `binding_sha256` from that displayed verdict
independently of the stored result file. To reopen status later, explicitly
supply it with the same original binding and review pin:

```powershell
py -3 -I -B -S "$Bundle\preview\launch.py" local-verify-result open-reviewed-revision-result --directory "$PrivateFolder" --project-id "$ProjectId" --expected-original-binding-sha256 "$OriginalBindingSHA256" --expected-review-sha256 "$ReviewSHA256" --expected-revised-binding-sha256 "$RevisedBindingSHA256"
```

Only this read checks both retained records in the exact dual layout, returning
fixed metadata with no project identifiers, digests, draft or verdict body.
It does not need the previous input files, re-run the evaluation, send content,
or authorize another action. Older open and retention paths do not reinterpret
the dual layout.


### Check resume status without opening private text (Windows)

For a result already retained, use the exact binding SHA-256 independently
recorded for that retained current result. Do not rebuild it from the result
you are now checking.

```powershell
py -3 -I -B -S "$Bundle\preview\launch.py" local-verify-result open --directory "$PrivateFolder" --project-id "$ProjectId" --resume-status --expected-binding-sha256 "$BindingSHA256"
```

This read-only check emits a fixed `LOCAL_RESUME_STATUS_ONLY` record: the
retained binding matched, the draft remains `UNSENT`, and task completion is
`UNKNOWN`. It emits no project ID, paths, digests, draft, or result details.
Missing, mismatched, changed, or ineligible state returns
`LOCAL_VERIFY_RESULT_HOLD` with no stdout. Do not combine it with
`--original`, `--continuation-preview`, or `--include-confirmed-intent`.
No evaluation is rerun, no files are written, and no authority is granted.

### Preview only local continuation metadata (Windows)

For the already retained current result, use the same binding SHA-256 you
recorded from the earlier read-only binding preview and matched to that
result before selecting Keep. If you did not retain it, do not calculate a
replacement pin from the record you now intend to verify.

```powershell
py -3 -I -B -S "$Bundle\preview\launch.py" local-verify-result open --directory "$PrivateFolder" --project-id "$ProjectId" --continuation-preview --expected-binding-sha256 "$BindingSHA256"
```

Returns only a local preview for the current bound result; this flag cannot be
combined with `--original`. It omits project ID, paths, case values and task
text. `UNSENT` is the draft status, `UNVERIFIED` is origin, and
`UNKNOWN` means the retained local comparison does not establish task
completion. The digest is a binding check, not access authority or approval
to share. A missing or mismatched pin is a local HOLD with no stdout payload.
No verification rerun, sending, or new file is part of preview.

Append `--include-confirmed-intent` only when you explicitly want local text
in addition to the same status. The separate intent-preview schema returns
the structured W06 Goal and explicit Requirements, in saved order, not the
whole task, inferences or suggestions. These remain user-provided data, not
verified claims, a complete task replay, or an approval to share. If selected
text contains a W06-recognized path or fails the structural or size checks,
the request returns HOLD without text. This is not a sanitizer; a passing
result can still contain private data. Omit the flag for the original
metadata-only view.

### Retain one reviewed offline revision, then reopen it (Windows)

First read the current 107 review and separately keep the SHA-256 of its complete stdout, including its LF. After inspecting that review, select the original private project and the same independently pinned revised source. The new entry rechecks both pins and asks for the fresh confirmation line in the same process:

```powershell
py -3 -I -B -S "$Bundle\preview\launch.py" local-draft-revision-v2 retain --directory "$PrivateFolder" --project-id "$ProjectId" --revised-source "$RevisedFile" --revised-source-sha256 "$RevisedSHA256" --review-sha256 "$ReviewSHA256"
py -3 -I -B -S "$Bundle\preview\launch.py" local-draft-revision-v2 open --directory "$PrivateFolder" --project-id "$ProjectId"
```

Use `--original` as the last open option to inspect the untouched original after the full layout is verified. There is no active-version pointer, overwrite, second retained revision, automatic retry or repair. An uncertain write or inconsistent layout must HOLD, not fall back. Earlier exact-layout commands can reject a folder containing the revision. The two versions only establish current local consistency; no local hash is external authority, and nothing is sent or restored.

### Review a retained task-only draft without sending it (Windows)

From a verified installed package and as a Windows standard user, explicitly select the exact local capsule you retained. Use the independent SHA-256 of its full bytes, including its original line ending:

```powershell
py -3 -I -B -S "$Bundle\preview\launch.py" workspace --review-draft --draft-capsule "$CapsuleFile" --draft-capsule-sha256 "$CapsuleSHA256"
```

After pairing on the printed localhost URL, the read-only panel shows the separate W06 roles, the original source and native request SHA-256, and `UNSENT`. The original task file is not required. No reference file is assumed. The panel does not save, execute, send, or restore approvals. Pairing limits display; it does not authenticate your identity. A wrong pin, malformed capsule or unsupported platform stops before opening a listener.

### Resume a retained task-only draft offline

After the original moves, run `task-intent-prepare --draft-capsule ABS_CAPSULE --draft-capsule-sha256 CAPSULE_SHA` through the installed launcher with `-I -B -S`. Use exact stdout bytes previously captured from `task-intent-prepare --file ABS_TASK --sha256 TASK_SHA --retain-draft` for a structured task. Use a separately recorded SHA-256 of the complete capsule, including any original line ending. The capsule holds the full task text. Base64 is not encryption; keep the exact bytes in trusted local storage, not logs, repositories, or shared storage.

This outputs the same native offline `UNSENT` request without reopening the original, saving anything, or sending anything. Matching bytes do not prove historical execution, identity, or authorization. Do not combine this mode with a source file, reference, pipe, or revision.

### Carry a locally selected task and reference to a new process

Add `--emit-reference-draft-capsule` as the final option to the installed launcher command `task-intent-prepare --file ABS_TASK --sha256 TASK_SHA --reference-file ABS_REF --reference-sha256 REF_SHA`. Run `preview/launch.py` with isolated Python (`-I -B -S`) as above. Only a valid task and reference produce the capsule on stdout. The capsule contains both original texts; Base64 is **not encryption**. If you choose to keep it, capture the exact stdout bytes in trusted local storage. Do not re-encode the file or put it in logs, shared storage, or a repository. Keep the SHA-256 of those exact bytes (including the single LF) and the two original file digests separately.

To rebuild the same offline `UNSENT` request after the original files have moved, run `task-intent-prepare --reference-draft-capsule ABS_CAPSULE --capsule-sha256 CAPSULE_SHA --task-sha256 TASK_SHA --reference-sha256 REF_SHA` through the same launcher. The reference remains inert and separate. The digests check the selected bytes, not their authorship, file identity, or prior send status. Neither mode saves or transfers data for you, sends a request, or restores permissions.

### 回读操作者自行留存的任务绑定判定

Windows 普通用户或 Linux 非 root 可回读一份自行留存的 078 `integer-data-review --bound-evaluate` 成功或不匹配原始 stdout。在受信任的普通本地路径保留精确字节（包括单个末尾 LF，不要经文本模式转码），另行保留该整文件的 SHA-256；不要使用从待回读文件临时重算的摘要代替原先独立保留的值。

```sh
python3 -I -B -S "$Bundle/preview/launch.py" task-bound-verdict-readback --file "$VerdictFile" --expected-sha256 "$RetainedVerdictSHA256"
```

`$VerdictFile` 是绝对路径，摘要为 64 位小写十六进制字符。通过后 stdout 返回与留存文件完全相同的字节，`CANDIDATE_MATCHED` 退出码为 0，`CANDIDATE_MISMATCH` 为 3；拒绝则退出 2，不输出判定。即使任务、基线、提案和用例策略不在场，也只读取所选判定文件，不重新评价、不应用、不写文件。摘要匹配和内部一致不证明原生产过程、输入真实身份、任务意图、用例覆盖率、当前有效性、授权或正式资格；旧判定可能已过时。

### Windows/Linux：把主动输入的任务文字准备成离线请求（084）

安装验证通过后，可以主动从真正的管道提供自己有权处理的 UTF-8 任务文字，不用先创建文件或记录独立文件摘要。以下仅是合成输入示例，不要把凭据或受管项目文件经管道交给这个入口。

```powershell
# PowerShell 7；从已经验证的安装目录启动
'Goal: Review this synthetic task.' | py -3 -I -B -S "$Bundle\preview\launch.py" task-intent-prepare --stdin
```

```sh
printf '%s\n' 'Goal: Review this synthetic task.' | python3 -I -B -S "$Bundle/preview/launch.py" task-intent-prepare --stdin
```

这里只接受经识别的管道，不接受文件重定向或交互终端。输入要在同一次有限读取中以 EOF 结束；上限 8192 字节，严格 UTF-8，不带 BOM。完成后得到未发送的 W06 请求，或得到澄清/拒绝。观察到的摘要只描述收到的字节；`independent_pin=NOT_PROVIDED` 不证明上游来源或许可。原有文件、草稿及参考入口继续使用各自的路径和独立摘要规则。此入口不写入、无模型调用、不发送。

### Windows/Linux：复核原样留存的管道草稿（085）

如果调用方已经独立保存了 084 的整份原始 stdout、产生请求的原文和修订文，可在安装后的 `task-intent-review` 选用 `--pipe-baseline PATH --pipe-baseline-sha256 SHA --baseline-source PATH --baseline-source-sha256 SHA --revised-source PATH --revised-source-sha256 SHA`。三个路径均应是显式选定的可读普通文件，摘要需独立于各文件的自报内容。保留原始 stdout 字节，勿复制为重新格式化的 JSON。  

确认审阅结果是 `INTENT_CHANGE_REVIEW` 后，可对当前审阅的完整原始 stdout（含末尾 LF，不重新格式化）独立计算小写 SHA-256；用相同三组路径和摘要再次调用，并加 `--use-reviewed-sha256 SHA`。只有完整审阅摘要匹配且修订已可作为离线请求时，本次 stdout 才是修订后的 `UNSENT` 请求；输入变动后请重新校对。此操作不发送、不执行、不自动保存，也不证明历史来源。

复核先核对留存产物确与当前选定原文一致，再显示既有类型的修订差异。它不恢复原文、不重新从 stdin 读取、不采用也不发送；准备时没有独立钉和来源未核验的事实不变。若原输出或原文已经丢失，可用适用的正常入口另行准备新任务，但那不是复核旧产物。


### Named local project lifecycle (Windows candidate 101)

The installed local-project entry supports create, close and metadata-only
reopen only with a separate trusted Windows coordinator. The ordinary client
cannot authorize itself and does not access the protected store. Create takes
a display name and a new project UUID; it never overwrites. Close confirms the
selected project, and reopening requires a fresh selection for the same UUID.
Readback is limited to project ID, display name and revision.

The GitHub Actions witness provisions both roles and the protected root.
This candidate does not install a privileged service or discover a broker at
user sign-in. Do not substitute caller-supplied paths, emulate the trusted
peer, or treat a HOLD as permission to try the operation again. An unresolved
pending effect blocks all access to that project. If the trusted coordinator
committed a clean close but its final receipt was not confirmed, the ordinary
client still reports HOLD. The only confirmation path is a newly authorized,
read-only reopen of the proven closed project; it does not replay the close.


### 140 合成候选：登记当前已留存的本地核验结果

仅适用标记为 `distillflow-personal-cloud@0.92.0` 的 140 候选和经独立整树核验的专用合成工作区。不用于实际数据、联网模型或正式验收。0.91.0 不支持此命令。保留现有 Windows 固定磁盘、普通账户和项目的私有目录检查。

选择已经有留存结果的项目目录和当前版本（`ORIGINAL` 或 `REVISION`）。另行选择自己已有的空私有登记目录，不要使用项目、安装或系统目录，也不要更改权限。若项目为 `<根目录>\<项目组>\<项目>`，登记目录应为 `<根目录>\<登记目录>`，不能与项目组同名。登记命令不会创建目录、重写旧登记或迁移项目。

```powershell
py -3 -I -B -S "$Bundle\preview\launch.py" local-verify-result register --directory "$PrivateFolder" --project-id "$ProjectId" --registration-directory "$PrivateRegistrationFolder" --current ORIGINAL
```

收到 `CONFIRM_LOCAL_RESULT_REGISTRATION` 时核对所选当前版本。在本次命令的 60 秒内输入 `CONFIRM REGISTER <confirmation_id>`，使用这次提示中的临时确认编号，或者取消。这个编号不授予项目或读取权限，不能沿用上一次的编号。正常成功只显示 `LOCAL_RESULT_REGISTERED` 和版本类别。登记文件保留在你选的目录内，不要把它或它的定位值粘贴进对话、日志或公开回执。60 秒只限制本次登记确认；在版本仍为当前且原有读取守卫核验通过时，可重复读取登记。重复写入仍拒绝。结果不明时停止并保留现场，不要重试或覆盖。

### Review and confirm one offline draft revision in the same session

On the Windows ordinary-user offline CLI, if the selected project already has
its original verification result retained but no revision, use the existing
`local-verify-result` entry with:

```text
review-and-revise-retained-original --directory <selected-private-directory> --project-id <project-id> --expected-original-binding-sha256 <independent-original-binding> --revised-source <selected-input-file> --revised-source-sha256 <independent-input-sha256>
```

The original-result binding and the revised input digest must still be obtained
independently. Read the displayed difference before deciding. The session keeps
the computed review digest internally; you do not need to copy it. To accept,
submit the exact string in the confirmation row's `challenge` value, including
`CONFIRM REVISION `. Decline, EOF, timeout or a changed input does not approve
a replacement. A successful operation adds only the first local, unsent
revision. It cannot override an existing revision, retain a new verification
result, or send anything. If the status is `WRITE_UNKNOWN`, do not repeat the
operation; inspect the project using its read-only status entry.

### Then verify and optionally keep that exact revision's result

For the same explicitly selected Windows offline workspace, use
`review-revise-and-keep-result` in place of `review-and-revise-retained-original`.
Supply the same required arguments above and the three independently pinned
`--baseline` / `--baseline-sha256`, `--proposal` / `--proposal-sha256`, and
`--policy` / `--policy-sha256` argument pairs. This mode does not accept an
external review digest or transfer original result content to a controller.

The first confirmation saves the revision. The program then presents the
existing verification result for that exact revision. Only a separate
`CONFIRM KEEP ` followed by its new challenge keeps that result. Declining the
second step does not undo the already saved revision. If the result step says
`LOCAL_REVISION_KEPT_RESULT_WRITE_UNKNOWN`, do not rerun it; use read-only
status to check what is present. A retained mismatch still has exit code 3
and a successful result-retention receipt. Neither decision sends anything.

If you want to record the three existing reopen bindings together, append
`--include-reopen-bindings` to `review-revise-and-keep-result`. Only its
successful final local receipt adds `reopen_bindings` with the original result
binding, review SHA-256 and revised result binding. Record those values
separately from the project you will check. The receipt is not authorization,
an independent witness, or proof that a retained mismatch passed. Without the
option the acknowledgement is unchanged. Do not repeat a write if its receipt
is missing or unknown.

To read the confirmed goal and requirements of the current revision after both
results are retained, append `--continuation-intent-preview` to
`local-verify-result open-reviewed-revision-result` with its three independently
obtained digests. Without the flag, it still returns status only. This is a
local read of the currently verified revision, not permission to transfer
its text. The program does not redact arbitrary text you typed. It does not
register a bridge, run a model, or send the project or results anywhere.
