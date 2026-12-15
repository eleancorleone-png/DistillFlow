# FILE Personal SDK · 原机接入与验证

- 使用固定产品提交中的 `distillflow` 包，不需要从 `.handoff` 执行任何脚本；已复用 R30 固定引擎。正常 `from distillflow import FilePersonal, FileInstallation, FileMode`; 按本机受信操作员、当前可信本地库条件运行。
- 初次为真正新项目执行 `FilePersonal.initialize(path, principal_id=..., project_id=...)`。把返回的 installation 字段保存在受控项目配置中，不从未知/恢复库自动猜测。路径为规范 Windows 本地受控位置，使用 `.p30db`。
- 只有真正新且经授权的普通文件，传入事先批准的全量 SHA-256 和精确字节数：`approve_new(source, sha256=..., length=...)`，先安全保存 task 标识。用同一会话的 `deliver(approval)` 一次。保管结果可由 `read(receipt)` 逐字节验证与取回。
- 丢回复或结果未知，仅用原 task 的 `reconcile(task)`；只有返回确有交付的回执再 `read`。不得自动补发或创建不同任务替代原件。已知/怀疑恢复必须使用 `FileMode.RECOVERY`，不会允许本对象发出新的保管。受信操作员不得伪称 CURRENT；未披露的整库回拨仍不能检测。
- W06 State 只提供另行明确调用的 **隔离副本**：`copy_personal_file(session, files, receipt, expected_revision=...)`，以及 `reconcile_personal_file(...)`。原 W06 项目/主体检查、读写权限、CAS 和 1 MiB 限制仍适用；保管本身不是 W06 受限副本，最大 16 MiB。State 副本不具备正式真实授权，只限合成项目和获准隔离验证。符合 W06 备份权限的备份可存在副本；不能恢复或接管独立的保管库、授权及原任务。两个提交不是跨库原子事务；需要只读对账，绝不再次读原件。
- 交付回执的 ETW 测量明确 `measurement_qualified=false, coverage=UNKNOWN, LogBuffersLost=null`。没有向模型发送此命令，Token 不适用于这一操作；V1 的真实 Token 和费用仍须在适用路径验收。
