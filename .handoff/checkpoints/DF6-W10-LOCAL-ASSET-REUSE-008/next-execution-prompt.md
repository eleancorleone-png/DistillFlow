# DF6-W12-PRIVATE-WORKSPACE-METADATA-009 · W12 可安装候选的私有元数据投影

起点 `7724af41028cf91f206d647630dbe995300fec37`。依据 G/013-P2 的 12.read，只实现一个实用的只读项目状态入口，不称 W12 工作台完整，也不启真实主机功能。只用 GitHub Actions Windows/Linux 和固定公开合成记录，无原机、真实数据/模型、外部网络、收费、UI 框架、服务、正式 W12 或阶段七。保留 W10 等已有安装能力。

在旧 `distillflow/workspace.py` 占位处实现窄 `read_workspace_summary(core, session, selected_command=None)`。复用 [W02 State.revision](https://github.com/eleancorleone-png/DistillFlow/blob/7724af41028cf91f206d647630dbe995300fec37/distillflow/state.py#L342-L349)、现有 authority lock 及读前读后当前授权。在同一读边界需要精确判断「当前用户指定的命令是否已经记录」；只用参数化的主键限定 `project + current principal + exact command ID` 做 EXISTS，精确项目/主体从已获权 session 导出，不能让调用者自报；尽量以一条 SELECT 同时取 revision 和 EXISTS，或保留已有不变的一致快照。没有模糊、前缀、目录扫描或通用列表。不回显传入命令 ID、摘要、主体或执行值；输出只有固定 schema、当前 revision 和可选的已记录布尔标记。缺命令和其他主体拥有相同 ID 对合法当前主体等同 false；跨项目无权、被撤权、受限副本越权仍拒绝。不使用 `read_category/_project_data/read_command_history`，这些会读无关正文、原件或 raw ID。已记录不代表已执行、成功或获准运行。

端到端证明：授权读取当前 revision，合法合成提交后 revision 更新、精确 own record true，缺记录与别的主体同 ID 都 false；撤权后同一旧 session、跨项目、受限副本应拒。用实际安装候选受控检查哨兵正文/SQL 路径，证明不读正文、不改持久状态与不触发任务，保留已有内存拒绝审计但不回显。只输出必要元数据，不增加第二种授权/数据库/缓存。若使用标准 W06 输出会强行加入不必要字段或外部路由，不接；当前一项投影按可证伪用例与安装候选双平台原有回归归档。A/C 独立复审，不宣称实际账号隔离、12 个视图完成或正式验收。
