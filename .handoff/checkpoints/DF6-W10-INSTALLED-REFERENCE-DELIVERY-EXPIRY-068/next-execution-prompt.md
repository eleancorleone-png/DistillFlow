# DF6-W12-INSTALLED-PINNED-RESULT-VIEW-069

固定归档 `5ff2d77714925ac3acdf966d3e10ce1e381ed61c`、产品 `0c383ff44a0fabbf604c5a8810e41e24d5d7ed85`。按现行条款 C 归档精确回读后，才在既有云端授权范围实施。只闭合一个 013-P2 W12 / FR-08、FR-12 断点：064 普通用户在 Windows 工作台主动留存固定纯数据结果并退出后，单文件加独立 SHA-256 即可由同版 `workspace --review-result --file ABS --sha256 PIN` 打开新只读工作台，无需原工作位置或重跑。

**实现。** 在 `task_result_handoff.py` 提取现有 _cli_result 的已读字节验证逻辑供浏览器共用；CLI 可选 pin 及响应契约不变、064 始终需 pin、浏览器始终需 pin。原单次 _read → _stage/_read_stable 不变：外部 pin 匹配，严格 JSON/规范字节、两条固定角色和有序观察、已安装锚校验；只允许旧 `DF.PUBLIC.HALF.RESULT/1` 与新接入的 `DF.PUBLIC.HALF.PINNED.RESULT/1`，失败不回退、不重读、不开监听。稳定读取不是文件锁，也不宣称抵御恶意同账户抢换。不要改变原公开 validate_public 的窄契约。浏览器预先转义、裁定并限制完整响应页字节与期限，复用 `workspace_preview.py::_paired_review_page` 与已存在的预构建 body 接线；保持旧格式的原文、diff、用例及 DOM 行为，064 只从已严格验证的两个报告投影有序输入、预期与原件/候选实测及各自状态，不虚构原文或 diff。标明固定合成、纯数据、仅审阅；文件 pin 的 MATCH 与用例 MATCH 区分，来源 UNVERIFIED、未发布。只让 _ReviewPanel 持有转义后的显示内容，保留 Windows 原有本机回环、独占监听、单次配对、期限、仅停止、拒绝及清理；不经过 _runner、_private_home 或整数提案解析/求值。不得恢复权限/调度、读取文件中引用或原项目、应用、执行、重测、上传或写盘。

**验收。** 复用 064 Retention064 原生 Firefox 普通账户主动留存和发送端退出；移走原工作目录，在新 cwd 只给原精确单文件副本和独立 pin。接收端启动后将该文件临时移名直至配对、阅览、停止完成，恢复后比对文件/旧目录及新 cwd 无漂移；用已有客户端工具对照实际两行 `4,2,2,MATCH,2,MATCH`、`5,3,2,MISMATCH,3,MATCH`，查看 MATCH/UNVERIFIED/未发布、无路径泄露、仅停止且监听关闭。沿用 044 生命周期见证，不重复完整计时流程。以 064 接收正例替换 Windows-only `check_old_browser=True` 的历史拒绝断言，保留历史归档并更新该轮见证布尔语义；新增 064 实装错误 pin 和正确重钉但错误角色或第二行观测不一致的拒绝，必须无 stdout/配对，原 CLI 的缺 pin/错 pin/篡改/额外字段拒绝仍保留。保留 044 独立旧格式固定产物正例（原文/diff、行、仅停止、错误/重复配对、过期），及缺/重复/错/畸形 pin、其他模式、相对路径、变更字节、未知 schema、超限负例。Linux 继续非 root 实装 064 CLI 正负例，Windows 浏览器路由仍拒绝 Linux；仅修订必要断言，不新增命令、workflow/job、包中继或外部资源，前后核对 VERSION 与实装标签及现有精确分支接线。

只限固定公开合成、防御性本地读取；禁止原机、外部数据或调用、跨项目、真实模型/额度、源码执行、OD02、付费、正式验收改变。041/053 HOLD 原样保留。证据不足只 HOLD 本切片并留可验证事实；条款 A 终评及既有归档导航。

## 独立 C：PASS_AFTER_REVISION（提示词静态复审，不是产品验收）

固定产品源码：`workspace_half.py:259` 产出 064；`task_result_handoff.py:125,166,170` 证实旧 CLI 明确接受 064、浏览器读后仅走旧校验；`workspace_preview.py:510,680–687` 显示原 Browser 只消费旧格式，且 064 见证 `tools/check_personal_cloud_pinned_data.py:326–368,421–432` 证实原已安装拒绝。044→当前比较及 workspace 代码可见近似项为独立 `_integer_review_panel/_integer_review_body`，它对现场提案运行已有纯数据验证，不能作为留存结果重放入口；它的 prepared_body 与整页限额方法可以复用。044 `tools/check_personal_cloud_result_view.py` 已有配对/过期/移名/拒绝并证明旧固定格式兼容，064 `linux_retention_064` 已有非 root CLI；两者并行保留。未启动任务、未跑 CI、未写 Git。
