# DF6-W09-EXACT-HANDOFF-RECORD-READ-012 · W09 只读命中当前交接记录

固定 product/runtime `56064c07f3c3b056b1347db2f7d0988b3a58d03f`（011 工具候选 `284fd7c1d85a246a0bf6af48ddc1836d3e58f67f` 的同一内包：开发从 011 工具提交接续，不丢套件）。在 G 和 013-P2 下只做云端 Windows/Linux，保持 V1，不新建恢复、授权、缓存或通用索引，不使用原机、真实模型/用户数据/真正跨项目、外部网络、额外付费或正式阶段。

复现实质缺陷：`fixture_handoff._record` 通过 W02 `State.read_category("history")` 查单个固定交接记录，后者 `_project_data` 读全部项目 artifact BLOB、校验摘要并解析无关记录。W09 `_open` 为 stage/claim/result 逐个执行，造成三次扫描；同项目无关损坏会误阻塞一个当前有效、已授权交接。不为此开放通用 CLI 当前身份或另建 State，不从任意旧 DB 复活权限。

仅复用 State/W02 的当前授权前后复核与现有同项目锁，给 W09 精确安全读取相关 history records（固定 task 范围及准确的三个 ID，SQL 参数绑定、最多三条，不读无关文件、记录正文或账本）；可以合并三条读取。保留 `_request` 对真正绑定源的 SHA/内容、项目/主体和 approved stage pin 的读取与校验，保留 claim/result 对账、撤权和不重复调用 W05。原 `read_category` 的全量完整性验证依旧有效，不能用新读法宣布整个项目没损坏或绕过已有明确的资产校验。读回接口不输出额外正文。

最小红→绿：现有已 stage 的合法公开合成任务，测试夹具只改一个不相关资产的字节，旧读法 `artifact_corrupt`，新 status 仍精确 `SUSPENDED` 且不调 W05、不改 revision/业务表；同时全库审计仍报损坏。改真正绑定源、撤权、错项目或错 pin 必须继续拒绝。测试以受限 SQLite trace 或等效独立观察证明无全扫，双平台普通用户用已安装候选检查精确路径并跑适用旧 W09 回归。归档固定 SHA、实际红灯/绿灯日志和独立复审，不冒称生产完整性或实时授权。
