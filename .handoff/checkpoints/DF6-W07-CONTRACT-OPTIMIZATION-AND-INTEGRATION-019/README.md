# R19：Q02 Personal 契约重审与原机隔离集成

**推荐路线 C：Windows 原生应用内受控读取。** 不为保留某个实现手段扩大个人版负担，也不把范围缩小后的证据冒充原 Kernel-File/ETL 证明。拟议 `Q02.PERSONAL.APP-READ.0.1-DRAFT` **未生效**，旧 Q02 仍 HOLD_NOT_ARMABLE；不追认旧案，正式验收新增关闭 **0 项**。

- **契约与四路线**：[逐条审查与 Windows/Linux 对照](q02-four-routes.md) · [Personal 版本化草案](Q02-PERSONAL-0.1-DRAFT.md)。A 保留旧的内核观测与要求，当前真实作用前硬界及终态未证；B 保留同一安全语义但当前没有可验证的全作用保护组合；C 只证明本应用纳入范围的真实短读，外部／系统活动保持未观察；D 可做 Linux 辅助负例，不是 Windows 原始证据。
- **Q02 原机新增**：Windows 实际请求 8,192 B、返回 1,024 B，候选预留的是应用逻辑请求和两条限长记录，总 9,728 B，不含设备物理 I/O 或硬时限保证。独立进程只比较期待与终态，不是正式独立角色。初版 12 个用例通过；冷审发现可接受截断后的规范前缀，已补完整长度与读后身份/大小校验，最终 13 个用例通过。保留意图、缺终态、已读回执丢失及不得重试的边界。旧 R18 31 分组仍依其固定源码和回执，不冒充本轮重跑。
- **Q04 原机新增**：固定 libsodium DLL 的映射身份、直接 IAT、导出地址和实际初始化均核对，随后卸载清理。只证明固定部署依赖在隔离解释器的装载行为，未启动角色、没有三角色无桩正式发布，也没有编造五项授权根。旧案继续 UNKNOWN/HOLD，B 未获得完整真实作用隔离证据，C 不提交正式采用。
- **FILE 仍为 HELD**：没有把普通测试 Runner 当成签发、保管或保护观察角色，也未复测不变的账号。历史 BR002–BR004、正计数和同次交接仍有效作为候选；真实独立当前签发与撤销、受保护原件的保管和独立读回、同代 STOP、EOF、真实正 LogBuffersLost 尚未同时取得。历史 Owner 通知 NOT_CONFIGURED 不是“某处必然存在可恢复文件”，也不等于本轮对全原机安装的证明。
- **Q01 / RT**：继承 R18 的同版对象否决及可复用历史 RT 载体。没有再做同一 ABI 断言或拼接错版本，不将普通关闭升级为实际自然排空。

## 原机复现范围

在可信、全新的普通测试目录用现有 Windows Python 执行 `python -B -I -S test_personal_read_r19.py`（[源码](../../model-tools/q02-personal-r19/personal_read_r19.py)及[测试](../../model-tools/q02-personal-r19/test_personal_read_r19.py)）。此入口仅在自建测试文件上工作；不能拿真实原件、注册令牌或原生收集器调用。[Q04 装载探针](../../model-tools/q04-vendor-runtime-r19/vendor_loader_r19.py)单独对完整固定官方 ZIP 用 `python -B -I -S vendor_loader_r19.py VENDOR_ZIP SHORT_SCRATCH_PARENT` 验证，不安装软件、不加载产品角色。[实际回执](original-host-receipt.json) · [Q04 边界](q04-vendor-loader-and-future-scope.md) · [独立冷评](independent-review.json) · [逐项缺口](remaining-engineering-gaps.json) · [自评](self-assessment.md)。

唯一可提出正式采用的方向是**新范围、新证据、新版本可独立复核**的 Personal 条款；正式生效与产品准入另记，旧条款仍适用。本轮已获执行授权，不要求重复请批。下一步 FILE 先接实际角色，Q04 接真实保护方，Q02 C 先证明实际覆盖与独立部署、保护终态和恢复后防复用。
