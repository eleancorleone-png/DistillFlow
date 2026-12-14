# W07 第九轮：保管、来源与生命周期候选

继承[第八轮固定归档](../DF6-W07-CLOUD-ACCELERATION-008/README.md)。[原始测试与源码回执](integration-receipt.json) · [八维自评及冷复审](self-assessment.md)。

## 判定边界

候选实现、编译、链接、实际运行与合成验证分列于回执。没有使用 Owner 的原机和真实原件，未启动真实采集，未部署或登记生产角色，正式冻结验收关闭 0 项。

## 相对第八轮

- **FILE**：原 R3/E2/R1 接线开始实际消费分别持有的普通文件与独立读回，授权/撤销分角色核对签名、完整尝试范围、有效时钟以及独立读得的当前头。保留两个官方支持的已有原语：[Win32 已持有 FILE_ID_INFO](https://learn.microsoft.com/en-us/windows/win32/api/winbase/ns-winbase-file_id_info) 与 [Node Ed25519](https://nodejs.org/api/crypto.html) 的隔离实签测试；生产候选复用已固定的 libsodium 验证装载，不出具或安装生产密钥。历史 R3 writer 只编译和链接，启动禁用。
- **Q01**：由“指定默认 Win32 VFS”推进到真正注册限制只读主库、固定所有权与锁世代的专用候选 VFS，回接 SQLite 事务及 D2。依照 [SQLite VFS 与 xOpen/xClose 契约](https://sqlite.org/c3ref/vfs.html)，不自造 SQLite 文件格式或锁基础实现；私有 ABI 仍不冒充。
- **Q02**：在原容器/投影独立摘要之上接可验证的签名来源，增加受限 RelatedActivityId 记录识别。按 [公开合成 GUID_NULL 向量](https://github.com/fox-it/dissect.etl/blob/447821bb0431dcd6d637cf514ac8ee0c40741970/tests/test_event_header.py#L178-L181) 独立编码，未引入外部真实 ETL 或复制第三方解析器。未凭归一化结果代原件，未将测试材料晋级为授权 ETL。
- **RT**：实际隔离消费者持有专用读端、EOF 后等待工作线程，独立进程重读按次回调记录；没有启动 ETW，也没有从测试线程推断原机自然排空。
- **Q04**：把持久化只读回查接到历史、授权和撤销三种不同签名来源。真实当前信任和旧尝试权威结论仍须外部合法提供；未知不写不重试。

## 接续分界

| 类别 | 明确剩余工作 |
|---|---|
| A · 云端仍可做 | 可继续加固端点打包、安装回滚与多角色监督进程；不是只有原机测试。Q01 私有工厂契约若能合法取得，再加生产调用方适配；Q02 扩充可确认有价值、允许使用的 ETL 谱系与验证材料。 |
| B · 原机环境 | 真实槽与角色约束、已保留的 ETL/原件及回执对象、真实受保护孤立服务、原会话及实际 DB/VFS 实例只能在原机核对。 |
| C · 独立专项授权 | 访问真实保护端/原件、实际源签发/登记、采集、STOP、部署和切槽均未获本轮授权。禁止未知尝试的重试与任何未经授权的真实状态修改。 |
| D · 正式签发 | 依冻结标准核对真实 FILE 与 RT 的分别正向丢失及 RT 自然排空、Q01 的真实数据库身份与独立同次终态、Q02 合法原件来源及回读、Q04 权威历史和当前信任。 |

使用[统一离线入口](../DF6-W07-CLOUD-ACCELERATION-002/offline-replay/README.md)，按机器回执固定 DEV 和 FILE 两个兄弟检出，从第三个目录 `offline-replay/` 运行 `python -B -I -S .\replay.py`。不要覆盖真实目录、槽或已有关系，不在原机默认启动采集；失败保留脱敏诊断，不自动重放真实尝试。

## 固定源码与实跑

- DEV `dc9e76bc1daecd262c61eb3bbaa733dd9f6b80ea` · FILE `270e35ca7eb280f1813a1a493eba8580269ead03` · CI `9f275d8bed843e5736eab0ff455eb8fbc1d036f3`。
- 统一清单 SHA256 `bc8e22babdbe2c30a7eadbe5dad5b5188753f6caba7d530ee36cd0b01be5e8af`，DEV 97、FILE 39。Linux 与 [Windows 托管运行 49412526964](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49412526964) 的 19 个 passed 分组一致（FILE 4、Q01 3、Q02 6、Q04 5、RT 1；各组计数相加为 275，不等于独立唯一用例总数），Windows 作业 15/15 步成功。
- FILE 旧组 51+9、新双来源 11 和保管回读 10，另执行原生桥（12 个拒绝分支）；Q01 专用 VFS 同事务；Q02 Windows CNG、XPRESS、一次 1024 字节普通文件短读；RT 13+8 受影响回归及新 9 个隔离监听场景；Q04 新增签名来源 9。详细原始 JSON 在机器回执中。
- 独立交叉复核核对 19 DEV、5 FILE 与 5 CI 文件，Windows 日志 10 条结构化原始结果及本地关键复跑一致。未发生现场采集或上线。

### 隔离接续包

新增 [candidate_pack_r9.py](../DF6-W07-CLOUD-ACCELERATION-002/offline-replay/candidate_pack_r9.py)：在两份**固定提交**的干净兄弟检出旁、按原目录布局，通过 `python -B -I -S .\offline-replay\candidate_pack_r9.py --export` 生成 `w07-r9-candidate-sources.zip`，用同一入口 `--check` 复核。适用于固定源码迁移，不安装账户、保护端、生产信任或依赖；不执行包内文件。要求父目录可信且支持同卷硬链接，已有包时拒绝覆盖；若导出报错先核对目标路径，回退只丢弃已确认的本次产物，不改任何检出。统一回放仍需固定 Git 工作树，单独源码包不是替代品。

Linux 对两次导出做字节一致性检查，并实测拒绝覆盖、修改已固定源文件及 ZIP 多余条目。生成包 SHA256 `2d7ab74a2da07554d48a0b39ba8a93d2aba1adc190c87a16d2671b14acfa27ec`，涵盖 136 个源输入。该补充工具在已归档 Windows 验证之后新增，在此未声明 Windows 运行；Windows 15/15 对应上文固定 CI 和源树。

统计勘误（R10）：此前把统一回放 `passed` 的 19 个键写成 20。原 [Windows 运行](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49412526964)、Linux 原始 JSON、单列专项及 15/15 的 Windows 步数均保留，不做追溯替换。
