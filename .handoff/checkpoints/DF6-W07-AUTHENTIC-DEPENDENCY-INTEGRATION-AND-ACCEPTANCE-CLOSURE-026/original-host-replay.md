# R26 固定原机重建说明

DEV `768e041426e83ac4449286f17820eb83c98177c4`（树 `7547899a62a5e3e258b0346b4e54ada1225a2343`），FILE `4a109ae6b28ccd20d0bcc055410ed67d3537029a`（树 `0c3a83840486f0e5eb0708e98828b4fbfb64e6c4`），W06 `963685eecf5599109d6c8837c550fdc153bff5fc`（树 `3e1853c615883903cfbd83a430e933c801635596`）。源清单 LF SHA-256 `4c985927e1a4843597f73e3baef9069f70a20b0720f56cbdaaa0a55fa8204818`。R25 的 274 个输入摘要全部保留。

Windows x64 VS 2022 Developer Shell，CPython x64、PowerShell 7.3+ 及 Node。固定 R18 libsodium ZIP `0bb510c1bc3dbcd2212f4be348ca97fc94f258658f5a40ec462b1fa8500ecb4b`、固定 SQLite ZIP `1d3049dd0f830a025a53105fc79fd2ab9431aea99e137809d064d8ee8356b032`，使用既有缓存，不改变依赖或系统配置。将固定 `dev/`、`file/` 两套 Git 检出和本归档 `offline-replay/` 放在同一隔离根；为该进程设置短且规范的本地 ASCII TEMP/TMP/TMPDIR，不使用短别名、重定向目录或生产日志。保留 R25 内层 FILE 清单；R26 FILE 增量只在外层固定。

    python -B -I -S offline-replay/test_replay_guards_r26.py
    python -B -I -S offline-replay/replay_r26.py "<fixed W06>" "<pinned libsodium ZIP>" "<pinned SQLite ZIP>" > isolated.json
    python -B -I -S offline-replay/verify_combined_r26.py isolated.json "<R25 combined-final.json>" offline-replay/sources.json offline-replay/expected-witnesses-r26.json

校验器以 [R25 固定原始回执](https://github.com/eleancorleone-png/DistillFlow/blob/5b1722b646f58cd801980ddae3e40b4ae8a8c5d1/.handoff/checkpoints/DF6-W07-SHARED-TRUST-INFRASTRUCTURE-AND-PRODUCT-CLOSURE-025/combined-final.json) 逐组比较，R25 的 COFF 每次编译哈希只验证格式和固定成员名，保留其角色、图、历史负链和测试值。R26 独立限制各观察值，不能把运行回执解释为合格签发或正向发布。

## 实际接入边界

- FILE：R26 当前范围继续以隔离验证的 B23 新路径为准，不把旧 C1083 私有头纳入新版运行依赖；保留旧构建历史失败。实际部署需要键/进程钉受保护的独立 launcher/peer、当前撤销权威、真实保管/观察、经认可的正式 R1/业务 broker，以及不与应用共同恢复的见证端。测试 HMAC 证明通道上下文匹配，不独立授予身份。
- Q04：三套静态库、SDK 头、独立 `/Zs /WX`、控制/执行两个预期负链和观察端私有 CRT 诊断链接可复现，但不是正式发布物。按 [微软 LNK4210 指引](https://learn.microsoft.com/en-us/cpp/error-messages/tool-errors/linker-tools-warning-lnk4210?view=msvc-170) 保留 CRT 初始化与 `/WX`；诊断 DLL 零导出、不加载、无角色入口，不能称为生产 `/NOENTRY` 重建。独立批准输入是 pre-link 的前置条件，不可从候选对象自签。Codex 的 `private_noentry_component` 指项目 COFF 无角色入口，而不是要求 DLL 使用 `/NOENTRY`。SQLite 与 SDK 依赖单独固定，不属于项目符号 validator 的资格证明。真实绑定详见 [依赖闭合表](./dependency-closure.json)。
- Q02：有限目录查询、已选 Python 内容的顶层符号及静态导入、单段字节差异不是全工作区发现、程序依赖证明或物理 I/O。完整 BLOB 验证不动。W06 的 w04_state 备份安全拒绝保留，Personal 未采用。
- 连续性：CNG P-256 仅用于新见证协议，不改原有角色 Ed25519 ABI。进程中断和日志分裂继续 UNKNOWN；见证也回滚会出现再预约的反证，必须借助合格的独立防恢复域，不得基于本机夹具批准真实操作。[SQLite Backup API](https://www.sqlite.org/backup.html) 可形成一致快照，不证明独立单调状态。
