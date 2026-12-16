# R51 目录属性权限修复（仅准备，未运行）

本工具只复用先前留下且仍禁用的标准身份 `DFR51Review`。先核对 R51 根目录及 Custody 原有三条访问规则、两份既有回执摘要，再显示范围并等待本机显式输入 `YES`。同时只读对比两个原件修改前后的 ACL。只给此 SID 两个目录**自身**的 `FILE_READ_ATTRIBUTES | SYNCHRONIZE`；不列目录、不继承、不授子对象访问、不修改任何文件权限、不启用／重置账号、不启动模型或耗用 OD02。

## 你要做的
1. 在原机管理员桌面解压，双击 `DistillFlow-R51-Directory-Repair.exe`。正常 UAC 确认。不正式签名；若被 Windows 安全策略阻止，停止，不绕过。
2. 按提示粘贴已经找到的 `listener-…json` 完整文件名（不含路径），向导会先校验固定摘要。确认范围正确后输入大写 `YES`。**不输入密码**，也不要同时使用其他工具改这两个目录的安全设置。
3. 回传最后一行 `R51_DIRECTORY_METADATA_REPAIR_PASS_REVIEWER_DISABLED_NO_DISPATCH` 或 `HOLD …`。不要重新运行旧 `Setup.exe` 或本修复工具。若写入途中异常，两个目录可能只应用了一部分，需人工核查两个对象权限，程序不会覆盖或回滚可能并发修改的 ACL。

通过只表示两个目录的元数据权限按本机读回一致；账号仍禁用，两份文件仍未授权。之后需独立会话的验证和原件读回。用 Windows 文档约定的 `MAXIMUM_ALLOWED` 已打开目录句柄抑制 SetSecurityInfo 对子对象传播，同时新 ACE 不带继承标记：[Microsoft SetSecurityInfo](https://learn.microsoft.com/en-us/windows/win32/api/aclapi/nf-aclapi-setsecurityinfo)。本机未执行前不声称实际行为或准入。
