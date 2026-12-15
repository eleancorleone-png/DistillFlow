# R27 原机复跑与路线核查

## 固定输入

DEV `cbc4d2c296d24bc4feca50e8f5b428c592117cfc`（树 `d7df2120789655518c59ed6a09e2ebe67fdc3181`）；FILE 保持 `4a109ae6b28ccd20d0bcc055410ed67d3537029a`，W06 保持 `963685eecf5599109d6c8837c550fdc153bff5fc`。清单 LF SHA-256 `8b13795e0e3f7bb30418c993240d6eb6a8f41667a503e9bce89ab9e8f82cabc3`，224 DEV + 67 FILE；R26 的 284 项摘要原样保留。

Windows x64 VS 2022 Developer Shell、x64 CPython 3.11、PowerShell 7.3+、Node。仍用已核验的 R18 libsodium ZIP `0bb510c1bc3dbcd2212f4be348ca97fc94f258658f5a40ec462b1fa8500ecb4b` 与固定 SQLite ZIP `1d3049dd0f830a025a53105fc79fd2ab9431aea99e137809d064d8ee8356b032`。不下载安装生产组件。短且规范的本地 ASCII TEMP/TMP/TMPDIR 只在本进程指定；勿指向生产资源或恢复卷。

并排放置 `dev/`、`file/` 精确 Git 检出和本归档 `offline-replay/`：

    python -B -I -S offline-replay/test_replay_guards_r27.py
    python -B -I -S offline-replay/replay_r27.py "<fixed W06>" "<fixed R18 sodium ZIP>" "<fixed SQLite ZIP>" > isolated.json
    python -B -I -S offline-replay/verify_combined_r27.py isolated.json "<R26 fixed combined-final.json>" offline-replay/sources.json offline-replay/expected-witnesses-r27.json

使用 [R26 固定回执](https://github.com/eleancorleone-png/DistillFlow/blob/26ee4b4c32c29eb1fd845fc91159ae1f52318344/.handoff/checkpoints/DF6-W07-AUTHENTIC-DEPENDENCY-INTEGRATION-AND-ACCEPTANCE-CLOSURE-026/combined-final.json)。回放自动从已验证 FILE 快照移入两份 R26 原始源码引用。原生 B23 和 CNG、Windows FILE 双进程/AF_PIPE 实际执行；密码签名有效不代表独立管理。TLS/授权均为隔离模型；生产安装只使用 `channel_r27.py`、`file_entry_r27.py`、`witness_r27.py` 及其批准依赖，不安装 `*_model_r27.py` 或任何测试工具。旧 R26 路径只供历史复跑，不作为要求独立连续性时的回退。

AEM 使用仓库既有 DF-AEM-001 本地私有字节流程，保留本轮首败与核验材料，遥测只公布状态和固定摘要；它不是跨恢复独立见证，也没有启用 CAR 自动接收资格。

# R27：共同回滚技术判定

**本轮主卡点：应用与见证共同恢复后，是否还能把未知历史认成未执行。** 取同一个预约前映像，比较「未执行」与「执行后双方恢复到映像」：若后续可观察状态、控制域和签名者完全相同，程序无法区分。换随机挑战、纪元、本地数据库、证书或签名次数不能找回丢失事实。允许真正新任务必须来自恢复域之外的合格新任务批准及稳定任务键；并不是本地没有一行就可再次预约。既往 UNKNOWN 不能靠重新注册、换身份、轮换域或重置日志改写。

| 路线 | 本轮核证 | 信任、恢复和最小剩余条件 |
|---|---|---|
| 既有同主机 R26 SQLite / AEM / 签名 | R26 的共恢复反例保留；本地 AEM 只归档证据 | 同一域可把预约与见证同时恢复；不具备独立防回滚资格。不能借 AEM 恢复运行为证明。 |
| 原机 TPM | Get-Tpm 返回 present/ready/enabled/activated，`Tbsi_GetDeviceInfo` 原机只读成功、版本 2；普通受限探测返回 `0x80284001`。**未执行 NV 命令、未读取所有者授权、未定义或写 NV。** | 需证明 TPM 布置不随应用/VM 恢复、专用已授权 NV 索引与当前身份命令许可、非 orderly 持久更新、不可重置/重新初始化的部署政策，以及完整日志根与外锚的恢复关系。设备 ready 单独不够。 |
| 独立持久域的保留/提交 | 本轮未核实到已有、授权并且达标的真实见证服务；不推断其他环境不存在 | 应用管理员不能同时恢复、历史覆盖、删除、重置见证或换域后回退；要有权威最新读及 durable CAS，持久完成后才签答，断连/未知提交只读复核。即使远端启用版本管理，允许恢复覆盖仍不合格。不得为本轮新购资源。 |
| R27 版本化拒绝与接入候选 | 以固定源码与隔离用例核查真实调用先后，不将样例端当真实独立资格 | 没有受保护的外部入场/当前态时，在读原件、写本地日志前 HOLD；仅外部单独登记的真正 NEW 才可预约，恢复时不自动登记。保留 R26 的同次绑定、当前复核、R1 及原件证据。版本候选不改现行验收判据、不是正式替代采用。 |

参考 [微软 TBS 设备查询](https://learn.microsoft.com/en-us/windows/win32/api/tbs/nf-tbs-tbsi_getdeviceinfo)、[Windows TBS 命令边界](https://learn.microsoft.com/en-us/windows/win32/tbs/command-blocking)、[TCG TPM 架构 NV Counter/NV Extend](https://trustedcomputinggroup.org/wp-content/uploads/TPM-2.0-1.83-Part-1-Architecture.pdf#page=263)、[条件写举例](https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_PutItem.html)及[托管表恢复语义](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/pointintimerecovery_restores.html)。这些是方案依据，不代表本项目权限、成本或正式部署。

**下一项外部资格**：由受保护安装边界钉住唯一活外域、专用签答权威、稳定任务绑定和防重置规则；由独立方在合格见证存活下实证恢复前后读取同一任务最新状态，并证明不能从空库、旧库、旧密钥或新 ID 复活未知任务。已取得的只是软件入口、隔离证据和拒绝行为；没有真实资格、生产授权或正式验收。对已取得预约后发生的活内存快照克隆，还需要效应端共同核验且具备幂等去重，否则不能外推。
