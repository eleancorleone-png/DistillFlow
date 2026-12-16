# DF6-PERSONAL-CLOUD-INSTALLABLE-001 云端可安装预览

**唯一目标：** 把原仓继承来的产品代码制成可重复构建、可验证、能从候选包运行既有离线预览入口的制品。它是通往整套 V1 的第一段，不是 V1 成品。

**固定输入与现行规则：** 用原仓 public 产品提交 `532b6ab9e35512279f25d807ca8c55cce16fa4cf`、Git 树 `76749a99cdbf737b6cc240a6dc216041a94146e5` 作为完整代码基线；不从旧仓片段拼新项目。复用 `distillflow.edit_cli preview`、R31/R32 FILE/LocalContext 与固定归档 `c0bcf5e1` 的 `.handoff/model-tools/workspace-bundle-installer/v1/bundle_installer.py`（Git blob `024e02d6a50a38060976c290c11bd53efddc83fe`）。归档导航以实查 HEAD 和固定原始回执为准，旧 AEM 事实包不用作当前权威。模板与[云端等效规则](../../governance/DF6-CLOUD-FIRST-ENVIRONMENT-001.md)本批一起回读。

**席 A｜构建与完整性。** 只写构建器。基线 Git 对象中明确允许的 `distillflow/` 运行代码，加最小启动器、快照来源与使用说明；不归档旧证据树、测试私物、凭据、运行库或活工作区。复用原安装器 pack/verify，构建 `distillflow-personal-cloud@0.1.0`，两次干净构建比较归档字节与外部 SHA-256，保存源提交、清单与验证结果。篡改后的包必须在原 SHA 下拒绝；重复安装不得覆盖旧包。

**席 B｜实际入口与负例。** 只写预览启动器、说明和 Windows 冒烟。复用现有原生 FILE 公开试件思路，固定 manifest pin，从独立工作目录以已校验的载荷路径运行 `python -B -S -m distillflow.edit_cli preview`，不用旧 DeepSeek 账本或伪造服务者回执；正例检查 PREVIEW、请求和输出摘要、原始试件不变；错 pin 拒绝且无输出。环境是托管 Windows 管理员时只可做验包并受控展开后的原生预览，明示是 staging 而非安装。已有安装器管理员拒绝照常，不改 guard、不建账号。

**集成与验收。** 仅写独立云端工作分支。Linux 用实际非 root 目录做安装、原 SHA 篡改拒绝、同版拒绝覆盖、从安装载荷运行 --help；--help 不算 Windows FILE 实证。Windows 对同一源码/制品 SHA 验证后跑真实原生 staging 入口，标准账户安装若无合格身份记未运行。不同岗位不写同一文件；主控整合固定提交、CI 和保留制品证据；独立静态冷审已排除重复实现 edit_cli 和绕过安装器，应按实际输出判断。正式原机验收在整套最终 V1 成品以后，不把它列为本轮开发卡点。

**不可越界：** 不采用 P01，不重开旧 R55/OD02/NC05/历史重试，不碰原机、不改当前权威、不进入 W08、不部署、不花现金或调用模型，本轮不做正式发布或验收。找不到合格云端证明时，只记录对应的云端技术缺口与未证范围，不停掉无关开发。
