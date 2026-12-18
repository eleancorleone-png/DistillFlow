# DF6-W12-FIRST-TASK-EXPLICIT-RESULT-KEEP-072

Clause C 独立续审：PASS_AFTER_REVISION（只通过开工前范围及执行提示词，不是交付或正式资格）。未改 Git、未写实现、未跑 CI。固定锚点：canonical 4920b065a40da1ee02e117edf10daacbdcc8ca49；证据归档 94e09c7405d022aeac6bd6d52d6bb485afc518b4；当前产品 ebcf49e790066e2611e51199e2cb48c945280596。旧 072 HOLD 不改，072B/041/053 不变。

已实读归档中两轮 test-logs.md 及逐 job 元数据：047 run 50120480241 / 154541861987 在 0cbdc3c75…；异 cwd、普通用户 Firefox、12 拒绝、两次当前确认、2/2→2/3 及无外部漂移。069 run 50276795399 / 155075143392 在 4ac27ec1…；归档给出退役原目录后只读核对、两行具体观测及错 pin/重钉错误拒绝。两条 GitHub job 专用日志均独立实读，实际记录 WINDOWS_STANDARD_USER_WORKSPACE_PASS、正确包摘要和无 cleanup failures，069 完成了确切临时用户清理。原始日志与归档和 job 元数据相符。

已实读 preview/launch.py 的 _first_launch（822–838）、_first_directory 和嵌入 bootstrap 的 first-task 分支（244–258），原入口保留 Windows/非提升 token、选择目录/安装边界、真实身份及 pin 和 -I -B -S；workspace_preview.py:57–93 原受保护 DACL 只创建随机子目录，末端原条件 pinned and first_task is None and not pilot。workspace_half.py 的 _result_path、_verified_pinned_payload、_retain、POST 定长/nonce/锁门与 task_result_handoff.py 证明复用目标明确：同次 fixture-status 与原验证/plan pin 字节一致后才可暂存并无覆盖发布固定叶。不把 DACL 创建或对象 stat 当作 ACL 漂移证明；最终写入资格需要在原绑定中确认父/子身份及当前保护 ACL，失败拒绝，不重写 ACL。074 pilot 明确不得继承留存，保持原入口、表单/路径、授权和隔离；不能一行改成 pinned。

安装/MOTW 边界：实读 tools/bundle_installer.py、tools/test_personal_cloud_standard_user.py:170–201、tools/OFFLINE_INSTALL_KIT.md 与 tools/check_personal_cloud_install_kit.ps1。固定摘要校验、验包后安装、新位置发布再单独启动、普通用户是原链；原文及原始运行未承诺证明 ADS 继承，不能把 MOTW 当作已测合格或需新增功能。此次变更只在现有已验证入口进入后改变留存许可，安装器、套件解包和启动安全逻辑不得改动；禁止任何解除标记、ADS 写、替代启动方式或把包摘要当成 ADS 签证。见证须从同一原有普通用户安装/启动路径进入；任何需要改变 MOTW、安装或安全启动的实现立即局部 HOLD。

唯一产品目标：只在经以上证实的 047 原入口真实会话，明确复用 064 固定公开合成终态当次保存，不改命令/模式/表单路由、默认启动或守卫。原 047 路径及 trusted child 身份绑定、精确 bootstrap 与普通权限保持；只在原两个确认和真实 VERIFIED 终态后展示第三个不同且当前 nonce，复用原锁、回环 Host/Origin、期限、当前授权、现有 fixture-status 比对真实同次结果与 plan pin，不接受外来路径或结果；沿原 staging + task-result.json create-new/no-replace/readback，冲突时不覆盖、UNKNOWN 不补救或重试。无需新执行器/新数据/新的端口、目录或 ACL；不得绕过/清除 MOTW，不碰真实项目、模型、外发、费用、原机或 OD02。保持普通 064/069、pilot 和历史 HOLD。

沿既有五项 Windows/Linux 作业，不增作业。Windows 同一包普通账户真实 Firefox：复用 047 原矩阵、异 cwd、两个不同的既有确认；见证未点击即无留存（停止对照），错误/旧 nonce、终态前、重复和权限/期限负例拒绝且无发布。正例从真实同次终态明确点击一次；独立读取固定叶及 SHA、无调用方或邻居漂移；停止、移走原工作现场，在另一已装进程用原 069 只读入口查看真实单文件和独立 pin，不重跑，不把见证点击称作真人。保留独立普通 064/069 的真实安装及 Linux 非 root 原收件/Windows 首用拒绝；不新增新结果跨 runner 搬运。用原 064/069 固定候选作对照，不伪造结果；核对真实包版本、固定摘要、作业范围与原见证，缺实际证据保持局部 HOLD，形式资格增量零。
