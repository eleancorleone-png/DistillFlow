# W07 R13：持续 FILE/RT 测试业务托管与中断保留

本轮从 [R12 完整归档](../DF6-W07-CLOUD-ACCELERATION-012/README.md) 接续，不修改冻结契约。Owner 提示中 R12 清单摘要的片段 `f3a4bc5b` 是 `bc` 与 `cd` 两位抄录差异：原 [R12 sources.json](https://github.com/eleancorleone-png/DistillFlow/blob/24ae28f676848ba85a80840496780e33e4f22038/.handoff/checkpoints/DF6-W07-CLOUD-ACCELERATION-002/offline-replay/sources.json) 与原回执实算 `33aa64adaa60ec749a9852a0f3a4cd5ba5afbecb1a1a4451329fd47781277dd9`，其余 R12 锚点匹配。

## 实际工程增量

- **FILE/RT 原生托管**：复用 R12 Job 归组、LocalService、角色执行器及装卸。角色持有同一进程，每周期经 exact nonce/序数/前一双方完成标记准入，运行已有普通文件保管/观察或 RT 原生端点七态业务，独占建立输入工作目录，释放后发结果。新 SCM 候选只有双方真实完成才发布递增健康；外部运行器在 SCM RUNNING、同一服务进程下观察递增进度。Linux 补充验证是真实普通 FILE、RT 控制替身，不称为 Linux 原生 RT。
- **关闭与中断**：持久 claim 在派发前独占发布，先 intent 后实际作用；STOP 不开启新工作，已派发的周期有界结束。启动缺依赖、FILE 角色异常、RT 未回复、错误角色的控制消息触发关闭或清理。只有双方正常关闭、Job 空才发布联合封存；异机安装的独立进程读回观察，缺封存副本为 HOLD；同 nonce 重入不改原记录、不重放。持续模式仍是最多 999 周期的隔离候选，不代表长期生产运行可靠性或生产角色独立性。
- **Q01**：选出同一事务里唯一的五 BLOB 终态，带新鲜采样和单入口收尾。复现“回调清空调用者槽使原事务不能清理”（退出 102）和采样异常越过 noexcept（Linux SIGABRT，退出 -6）。修复后只还原同一借用所有者以便排空，先否决过期或非同一主体的 prior，异常保持 HOLD/BUSY；不凭公共 D1/D2 推断未取得的 q15/q16 ABI。
- **Q02**：独立 v3 签名作用域，将真实容器字节摘要、两个独立投影、进程启动键、半开时窗和来源前后状态绑定；严格限定连接的 RelatedActivityId 与 ProcessStartKey 的两种顺序。保留旧域拒绝和未证实 wrap 的 HOLD。两份真实公开 MIT 夹具只用于结构；未找到满足许可、隐私与冻结目标的真实公开 Kernel-File 样本，独立解析对照亦未替代目标对象或证据。
- **Q04**：只读跟随当前持有的原 spawn 进程退出与预先保留的 cut/head，区分正常退出、前缀、半写、封存和未知。进程退出不代替持久证据；前缀最多报告四库一致，封存才重新核对九库和六个签名。不会补写历史、提升当前授权或自动重试。

## 固定与证据入口

- DEV `b57b82e971a0a401fabaa00f03e83e9d6817c60d`（树 `b8be3fb3f14a0c19d23092a8944c69541cffb8f1`）；FILE `5b4bfbca136686f23b2526ea75027f7aecf08025` 继承，无新写入。
- 当前 [统一清单](../DF6-W07-CLOUD-ACCELERATION-002/offline-replay/sources.json) 160 个 LF 内容输入，SHA256 `958508b8d3db73df62fbc61ffb659870c1fed527a0a91189ad9f9f05f9978fd0`；源码 ZIP SHA256 `92fcbea87a3327711f6014b7fae28d4174b617925641052e040f588cbff799b3`。
- [机器回执](integration-receipt.json) 保存最终固定版本的原始结构化行、HEAD/树、完整回归、R11 未能归因的独立历史首败以及本轮已保留的失败/修复情况。依赖见 [DEPENDENCIES](DEPENDENCIES.md)，冷复审和八维比对见 [self-assessment](self-assessment.md)。

## 最终原生 Windows 与 Linux 实测

同版 [Windows 完整流水线 49506348341](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49506348341)，工作流 `371826f1a70f4ec82759d34f3bebfc440c10ba1f`。主作业 `152409411563` 25/25，统一回放 27 组，Linux 27 组逐项相同（组数，不是去重用例数）。Linux 另跑实际 SQLite、两份公开 ETL、便携装卸、从固定源包装配的六种角色控制用例；仅 RT Linux 控制夹具使用替身。

- 主机：前台 3 对；SCM 稳定同进程下 8 对、46.031 秒；初始缺依赖 0 对、FILE 异常 3 对、RT 超时和错误角色消息各保留 1 对。后两种场景的第二周期 FILE 单方完成没有计作成对。成功模式只报告 `HOLD_PRIOR_RUN`，四故障均 `HOLD_UNKNOWN`；六种同 nonce 重启均返回 57138，不改历史。缺 seal 测试只操作副本。卸载与残留检查通过。
- [源码 ZIP 16860424704](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49506348341/artifacts/16860424704) 与 [可运行隔离 Windows 包 16862866141](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49506348341/artifacts/16862866141) 到期均为 2026-12-29 UTC。Windows 165 项内包 SHA256 `71b0cf7726ebcd6d1b7792d1e60ac6026f9ece2ff2d29130f1b8afe2c3a98963`；PE 分别为 `f517574e29b22aa27fc8e15f7599610c7912a506a6ba70a17d6ec54a7ed4a81e` 和 `f6f2c5d2e06d75ae4f12e1af03c1418119383361f68b185ca33be695dd337b77`，与 GitHub 外层摘要分开记录。
- [首次](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49505605880) 与 [仅修稀疏检出入口的中间版本](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49506077640) 都保留原始 `C4459/C2220`：R13 局部 `prefix` 隐藏继承的 SCM 全局符号，/WX 如实拒绝。保留 [两次原始结构化结果](windows-predecessor-runs.json)。最终只在产品候选源中改名，未放宽 /W4 /WX；CI 同时固定第二台验证脚本的摘要和检查路径。没有用之前通过的分段替代最终完整回归。
- **异机作业 `152412742385` 6/6**：干净 Windows 只检出固定验证脚本及其受校验的前版辅助器，不检出 DEV/FILE、不编译。下载同一 165 项二进制件，逐项核验后执行前台和五种 SCM 模式。前台 3 对，SCM 8 对、44.672 秒；四故障为 0/3/1/1 对，分类一致，六项重入拒绝及原件不改再次通过，卸载与工作目录无残留。该项仍是托管候选，不是 Owner 原机或正式部署。

## 到期后的重建与返回原机

1. 在隔离工作区并排检出上述固定 `dev/` 和 `file/` 并取同次归档下的 [offline-replay](../DF6-W07-CLOUD-ACCELERATION-002/offline-replay/)。校验 `sources.json` 后，以 `python -B -I -S ./offline-replay/candidate_pack_r13.py --export` 重建一次，随后 `--check`。目标存在拒绝覆盖。源码包只是固定输入归档，不安装服务；到期可从相同固定提交重建。
2. 默认统一隔离用例在 Windows 执行 `python -B -I -S ./offline-replay/replay.py`，Linux 加 `--linux-fixtures`。便携装卸回归入口是 `candidate_lifecycle_r13.py --exercise`，与实际 SCM 托管入口不同。Linux 角色补充用例：在全新临时目录中平铺已验证包内 `business_role_r12.py`、`business_role_r13.py` 和 `test_resident_role_r13.py`，把包中 `file/` 放入该目录的 `inputs/file/`，用 `python -B -I -S test_resident_role_r13.py`。
3. Windows 二进制测试件经同一工作流的 x64 MSVC /Brepro、固定 DEV/FILE、已验证清单和 R13 build/deploy 入口重建；跨工具链版本不宣称逐字节等同。第二台托管 Windows 只接同次已校验构件并运行独立安装、运行、状态复核、重启拒绝、删除和残留检查；非原机部署。不得把 hosted-only 工具的环境守卫用于模拟原机条件。

| 类别 | 仍需完成 |
|---|---|
| A：云端工程 | 针对候选扩大经过明确限定的故障和压力覆盖（例如 SCM 工作中强制终止宿主），以及对具备许可的新 Q02 真实目标容器作独立核验。没有公开样本则不持续重复搜索。 |
| B：Owner 原机 | 实际槽与 ACL、真实 Q01 目标库/VFS 及匹配的 q15/q16 私有契约（合法可核实后才连接）；原机运行回放和正式提供方适配条件。 |
| C：专项授权 | 真实采集、真实 STOP、真实保护端访问/上线、独立生产身份登记与绑定和切槽。当前不请求 Owner 操作。 |
| D：冻结独立证据 | FILE 同次独立观察及正向 LogBuffersLost；RT 独立 BufferCallback、自然排空及正向 RealTimeBuffersLost；Q01 保护库真实独立读回；Q02 真实同代来源和边界；Q04 当前授权、权威历史及独立证据。关闭 0 项。 |
