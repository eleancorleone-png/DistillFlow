# DF6-V1-INDEPENDENT-FOREGROUND-PROJECT-REOPEN-104

**HOLD_NATIVE_AUTHENTICATION_AND_EXISTING_LAB，仅源码与回归。** 104 在 103 已验证候选之上实现普通客户端发起、可信前台当次审批、仅返回同一连接的项目元数据。固定源码 319cde3490811d8c19e424e38066af1d8365d824，非合格原生产品候选。Windows 747/747；Linux 586 通过、161 平台跳过；两端均通过新增 9 项纯测试。没有原生双角色见证、安装包构建、创建账号/改权限、发布或正式验收。[回归 CI](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50468553109)。

独立复审定位到源码跨账户令牌查询，普通侧不能在现权限内依赖该操作。另未找到可信发现绑定和双角色合格环境。[Microsoft API 约束](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-openprocesstoken)。先保持局部 HOLD；不通过提权、PID 自报或弱化隔离解决。

恢复路径：First independently establish a documented already-permitted mutually authenticated native local session (both directions) with exact role, protected endpoint, live original connection, explicit decision and scope; if proof properties change, obtain prospective independent C and required Owner approval. Only then run a native witness with genuinely preconfigured eligible roles. No blind rerun or test fixture promotion. 103 仍为最近实际验证的产品候选，102 历史 HOLD、097、正式门不变。
