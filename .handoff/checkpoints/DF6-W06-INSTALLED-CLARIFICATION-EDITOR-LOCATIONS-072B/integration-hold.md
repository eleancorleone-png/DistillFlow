# DF6-W06-INSTALLED-CLARIFICATION-EDITOR-LOCATIONS-072B

局部 HOLD：未提交产品代码、未启动公开工作分支、未运行 CI。已核实 037 机器 byte range 与双终端人类显示的可行性分离。现有 Windows 普通账号实装见证在固定产品 4c28c229e75799d38112ec14b37eff2f7472146b 的 `tools/test_personal_cloud_standard_user.ps1:394–396` 重定向子账号三路流；`tools/test_personal_cloud_standard_user.py:26/519` 使用捕获流与 DEVNULL；不是可见的双 TTY。当前权限与现有床不具备这项必要的安装验证，不用模拟 isatty 或改机器输出代替。仅保留概念实现于未发布草稿；不改变已验证的现有 037。

复核条件：现有允许的云端普通用户环境能提供真实交互双终端见证，且保持原机器输出、退出 2、无额外文件读取或动作；或重新独立选定有既有安装见证的展示入口。未试图解除 047 首用留存 HOLD；041/053 与正式资格无变化。该局部阻塞不冻结其他产品工作。
