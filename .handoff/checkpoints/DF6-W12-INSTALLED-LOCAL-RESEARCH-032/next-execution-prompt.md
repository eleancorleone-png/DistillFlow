# DF6-W09-RETAINED-FALLBACK-OUTCOME-033 · 核清同次接替结果，不重发

**范围与前置。** 从 032 工程归档 `48ebe87d890fdc1f35c79c3990ba132ba9bead2b`、候选 `30626fbee72f21194b3aba7f03e19bb3b7527527`（Actions 49976038746）接续。AEM 先定位，核 STATE、NEXT_TASK、AGENTS、工具指南与最新合法增量，保留已有成果。继承核心哲学、PRD V1.0、013-P1/P2、A–G、Owner 云端与授权边界。C §13 定稿归档回读及实际前置满足后才开工。原仓独立产品分支，标准 GitHub Actions Windows/Linux；D 按需并行实现与实装见证，优先申请 GPT-6.3 Astra High 或以上，实配不能核实标 unverified。

**一个真实断点。** 已装 `handoff-review --work <NEW> --fallback` 的同次合成交接，终端应区分“正常确认”“原写确认未取得，但同次本地结果已只读核对，勿重试”“仍不能核清，禁止自动重试”。028 固定候选 `6c3b123f474c5b41ffe4c130e2746ba994012da4` 的 Actions 49966712643 及固定回执，两端已装模块注入 lost_ack 时均为首路/接替/Echo/result 各 1，终端 UNKNOWN。032 的 `fixture_fallback.py` 和已装见证与 028 相同。018 给同主体提交核对原语，020 是非接替单路，均未提供该分类。027 已有另进程隔离事务状态与恢复，优先补此缺口而非再包一层工作台。只属 P2 09.base 合成开发，支持 FR-06、DEV-03/06 和 FR-11，不是整包集成或进程重启恢复。

**最小改动。**

1. 复用 028 `fixture_fallback.run`、`_insert/_read/_verify/_retain`，不另建授权、持久化或恢复器。只在两次独立确认、准确的首路 `fixture_unavailable_before_effect` 且 no_effect、两个新插入 claim 和原 W05 同次接替观察都已核过后，对最终 result 固定提交前的不可变预期（完整五段规范值或其摘要、原请求/现场与版本绑定），不依赖可被提交过程联动更改的字典或事后数据库反推。两个批准分别绑定原时点和范围；首路按发生时核验其原批准与 no_effect，不要求首路旧批准在交付时仍有效，也不把它当作现用票。
2. 把“提交调用未正常返回”局限在该 result 的 `State.submit(..., _require_insert=True)` 调用本身（覆盖原见证 OSError），不把布尔 saving_result、外层异常或报错文字当证明。正常回执仍须精确匹配。拿到矛盾回执、CAS/重复冲突、验证错误、一般异常、KeyboardInterrupt、关闭/重开失败、输出失败不得升级。W02 `state.py:306–332,379–446` 的 COMMIT 之后还有水位更新；不补水位，不接生产 fault，不以同一种异常推断已提交或未产生作用。旧注入发生在真实 submit 返回后，并非发现了生产 ACK 传输事故。
3. 两路共用一次**最终只读核对**。原 store 安全退出后，在同一活体 FixtureAuthority 和锁内重开原库；复用 018 `_w09_history_records(..., _fallback=True)` 与 028 `_read`，不全库枚举。核同项目、主体、任务、原始来源、冻结请求、五段 stage/claim/no-effect/alternate-claim/result、各自原子 command 的 request_hash 和回执修订 2–6、最终项目修订 6。核原期限、ACL epoch、读权、租约/有效谱系及水位，拒未决事务、时钟回退、失权或中断。复核同一 W05 实例、固定计划、端点与资格、两次观察和接替关联、批准及结果摘要；此时应是 `route._fallback is observed`，不能原封照搬事前 `current()` 的空接替判断，也不能放宽事前门。普通路原先在最终 `_read` 之外只检查 epoch（`fixture_fallback.py:292–296`）；两路都在给出肯定分类前复核当前窗口和接替批准未过期、原现场未变。正常返回后若晚失权或过期也须 UNKNOWN/HOLD，关闭异常不能报告肯定；不承诺 stdout 原子传输。
4. 正常回执及最终核对均通过才保留原 `FIXTURE_CONTINUED`。仅窄提交异常且同次完整证据全通过才返回独立分类，例如 `RETAINED_RESULT_VERIFIED / ACK_UNCONFIRMED_NO_REPLAY`，沿用 `_terminal` 四字段，`synthetic_only:true`、`release:false`、退出 2，不加敏感字段；指南写明“已核清留存的合成结果，原写确认未取得，勿重试”。只有 claim、未获准、矛盾、缺失或其他不确定，继续 HOLD_NO_REPLAY／UNKNOWN 等保守状态；不把无 result 等同无副作用。无再写项目、再领票、再批准、再调用 W05/Echo、重试打印、延时或已用目录重入。逻辑只读不等于零文件 I/O。

**双端可复核。** 复用 `tools/check_personal_cloud_handoff_review.py`。020 非接替语义不变。保留普通 Windows 用户、Linux 非 root 同包实际入口的 020/028 正例、双确认、取消、陈旧输入与目录拒绝；另以同包已装模块注入，真实调用和留存、终端分类与退出码分别观测。对照 028 的固定旧结果，提交后丢确认须 1/1/1/1 且新分类；同型异常提交前未留 result（Echo 可已发生）不得肯定。检查无第二次提交、调用或读回后修写，记录前后修订与逻辑内容。增加针对性回归：仅 claim、终态命令/记录或返回回执矛盾、失权/过期（含普通提交返回后与丢确认）、现场或水位不符、中断和输出失效；按层列明哪些是单测、已装模块注入或真实新进程。不得改良模拟结果替代原始观测，不在产品添加触发开关。保持 032 等既有能力；核工作流新分支触发、版本钉和实际运行的安装校验，未跑浏览器等须明确。

零新增费用、无原机、OD02、真实项目/跨项目、真实模型与外部服务。不改历史 UNKNOWN、W04 同次结算、真实独立保管或 W07/U 门/E03/E04/阶段七。失去活体权威后的恢复仍局部 HOLD，最低前置为合法当前授权与同次可信证据，不能以旧库重建。若已有等效路径或依赖无法可靠区分，按 D/E/G 如实限定该项，继续其他已获准任务。固定提交、云端日志、失败及跳过、复用与边界，按 A 更换独立冷评席，B 按需，C 顺序归档回读并更新导航与 AEM。
