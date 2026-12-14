# W07Runner 原机普通权限测试自动化 · 审查稿

**本轮仅只读。原机查不到 W07Runner；未运行 Apply 或 Run。**

### A. 预览与一次性准备
`Prepare-W07Runner.ps1` 默认只预览。取得专项授权后，管理员准备窗口才运行：
```powershell
.\Prepare-W07Runner.ps1 -ApplyProvision -Scope W07-ORDINARY-SYNTHETIC-PROVISION-ONLY -KitZip .\DF6-W07-BR004-Ordinary-Windows-Test.zip
```
仅在账号不存在时新建普通本地 W07Runner 并加入 Users，只设置一个全新的 `ProgramData\DistillFlow-W07-Synthetic-<随机标识>` 下的 ACL。Runner 对 input 只读/执行、对 scratch 可写；不动既有 ACL、管理员组、UAC、防护、任务、执行策略或真正产品信任。若需要新密码，只在本机安全提示输入，不保存到脚本或发给 Dot。成功返回 `PROVISIONED_NOT_RUN` 及准备清单。此脚本不运行测试。

### B. 普通用户单次测试（另行授权，未执行）
`Invoke-W07RunnerSynthetic.ps1` 默认只做计划核对。优先复用 Runner 可访问的已批准 Windows x64 Python；管理员能运行它不是 Runner 可用的证据。获准后，启动脚本通过 [Start-Process -Credential / -LoadUserProfile](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/start-process) 的正常替代用户登录，用本地安全凭据打开新普通子进程，不保存凭据、也不使用 RunAs 提权：
```powershell
.\Invoke-W07RunnerSynthetic.ps1 -PreparedManifest <准备回执> -Python64 <已批准的 x64 python.exe> -ApprovedPythonSha256 <精确摘要> -RunOneSynthetic -Scope W07-ORDINARY-SYNTHETIC-RUN-ONCE
```
子进程核验精确 W07Runner SID、主令牌、无模拟、Medium、非提升且无管理员 SID 和指定敏感特权；验过测试包摘要才在新 scratch 运行 BR004。创建单次标记，捕捉输出和摘要；成功只清理本次普通合成文件，失败、超时或结果不明一律留证、不重跑、不杀进程。若执行策略阻止，停止，不改策略。若已存在合法可复用的普通会话可复用其令牌，但不擅自配置计划任务或授予批处理登录。原始结果进入私有 AEM，GitHub 仅记录脱敏回执。此合成运行不证明独立控制域。

### 回滚（另行确认，不自动清理）
先确认没有测试运行中或未知结果，保全回执。只删除准备清单匹配、固定 ProgramData 父目录下、无重解析点且确系本轮新建的隔离根目录。若且仅若该清单证明本轮新建 W07Runner、当前同名账号 SID 完全匹配且未另作他用，才删除该测试账户。既有用户、现有目录 ACL、任务和用户配置文件不动。部分准备失败保留清单或错误输出，不猜测、不重试。
