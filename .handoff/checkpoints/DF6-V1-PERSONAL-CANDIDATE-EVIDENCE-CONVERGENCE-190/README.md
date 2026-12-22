# V1 个人候选证据收敛 · 190（只读）

固定归档 `fdd4c78a84c2d0d77e9ff376a47ca48a92c148df`，已核对 189 STATE/NEXT_TASK 成对投影、实际运行归档和精确 Git 原件。AEM 刷新返回 SOURCE_OR_DELTA_UNVERIFIED（当前本地对象覆盖不足），保留旧包不前移；已用固定原件完成本轮只读判断，不把 AEM 旧副本当当前事实。自动 resume 的历史 work/* 校验不能代表本次实际 experiment 分支；不改造或伪造工作分支。

## 三个不同的固定源码与包装模式

| 来源 | 固定身份 | 已有实体证据 |
|---|---|---|
| W09/W11 运行 donor | 84546b409bb62dfeacf6783c691311d07be33762 / tree 9a5aba5a5c67e57b2ba47685e4b7cd0ccdd1fd0d | 0.92.0 注册候选；同管理域真实 S3 固定版本保管（51031528411）；另一次真实新模型选定读取（51033991931）。两个发生，不是同次联合。 |
| 182/183 四文件外包 | f6351277ddf4ecf84cae634e133d237a1de50cf2 / tree 9d1f795068078db7a09a75ef2064d36b87d9391c | 0.91.0 文件式离线包；182 跨 OS 重构外包 1,353,852 B SHA256 a45673687e37a33e1294813ce5c9a2a34a26df2e0c62180c17624936d007db2d，内包 SHA b8b37aa385d9e72eb6c2cd93da574eee39d87ed1ef86d1e436784f3484aa1ec7；183 准确外包普通 Windows 安装、树核验、只读 doctor；181 同内包 grouped reopen。原机 184R 安装通过而 guided-first HOLD，无真实模型。 |
| 186/187 更新产品 | 98b5e23a2026cab0dd3030f5fcfd6554865e98d8 / tree 8ca0f5a3efeece17e9dad9b6a39730675a3eaccc | 0.91.0 文件式内包；186 Windows/Linux 37/37 各自通过；187 实际普通账号安装内包 SHA 69cac0df070350a90902776a33d246fc941648189632a88ba282d51bac1a5d6c、1,316,012 B、102文件，受保护双重重开本地核验回调一次/反例零。真实独立保管/模型未直接在该版本运行；新版完整四文件外包未证明。 |

**更正 189 关于名称的概括**：两个产品源都定义 VERSION=0.91.0 和 REGISTRATION_CANDIDATE_VERSION=0.92.0；实际 W09/W11 使用注册选项，182 和187 构建普通文件式包（工作流显式核对 0.91.0）。因此名称既不等价于源码，也不等价于包装模式；已固定 189 历史不改，190 据实际 receipt/源码更正。

源码差异：84546→f635 共58文件（包括 current_offline_draft_verify、local_verify_result、one_local_reviewed_revision、personal_draft_workspace、installer、runtime closure）；private_protocol_v3、local_preview_mcp_protocol、local_custody_reopen、state、preview/launch 的 blob 一致，不能因此假定其改过的 producer/installer 依赖等效。f635 是 98b5 的祖先；后者只增加/修改7路径，其中三个产品源 local_custody_reopen、local_custody_seal、local_verify_result 加入显式 DF-W09-DUAL-UNSENT/1 和 protected dual reopen，旧 wire profile 保持但新 profile 不是旧原生 body 的同一份证据。

## 使用声明矩阵

| 声明 | 判定 / 精确边界 |
|---|---|
| 可重建四文件及可信离线安装 | f635 精确已证；98b5 尚无对应外包但现有构建器与 187 内包有固定证据。 |
| 建立合成任务、明确确认、保留原件、修改版本和重开 | 181 f635 精确通过两次确认与新进程 grouped reopen；170/171 旧源额外支持 bounded retained revision；184R 原机首用 HOLD 不改。187 98b5 额外证实 guarded dual reopen 及限域反例。 |
| 用户选定的内容真的被新模型使用 | 84546 托管合成实际已证，237 B、授权一次、正确下一任务、服务器回执+模型可见；不能宣称 98b5 或 f635 同版本已经实跑模型。 |
| 真实外部保管、原生清理、独立角色指定版本回读 | 84546 托管合成一次实际已证、同管理域；187 本地 dual custody fake callback 不能冒充真实外部证据。 |
| 候选的实际 native selected/profile 与已证保管/模型接口契合 | 98b5 尚缺 exact candidate-bound native source/schema/output 兼容证据；可用本地独立核验正反例和 exact body projection 对照，不需再次花费调用模型/S3。 |
| 安全拒绝与失败停止 | 固定旧 W09/W11 实测错绑定拒绝、清理、UNKNOWN 不重发；181/183/187 各自限域实际检查。原机账户、真实私有项目跨设备、正式全场景保留 UNKNOWN。 |
| 原机正式验收、发布、整体正式 V1 | 未授权/未证明，正式 29 要求/54 断言/68 实验中 formal executed 0；U01–U08 open、E03/E04 open，W07 与 W14 不自动晋升。 |

## 推荐

- 现成 f635 可作为狭义 **未发布普通离线预览**候选，用户实际原机 guided first-use 未过去，不能宣告落地验收。
- 原样完整 V1 仍 HOLD；Owner 若要个人用途等效验收，须明确采纳具体交付范围/剩余必要证据，而非删历史。
- 我推荐最新 98b5 做最终 *未发布工程候选*：只比已固定 f635 多三处产品源码，从 187 有原生安装内包证据，并增加 W11 双保管/重开功能，与目标直接相关。下一轮只用已有 builder 生成精确 98b5 的四文件外包（独立 Windows/Linux 摘要比对），加一次候选绑定的 actual native selected/read-only verifier 正反例，检验 legacy 与显式 dual UNSENT 的实际边界、版本、绑定、清理。无需重复 84546 的真实 AWS 或真实模型调用；不强行声称同源实证。若旧外包脚本未支持 98b5，则最小修复打包接缝；不要新建发布平台。

正式发布、候选分发、原机真实操作、形式化验收和真实数据仍另需 Owner 授权。190 本轮只读。
