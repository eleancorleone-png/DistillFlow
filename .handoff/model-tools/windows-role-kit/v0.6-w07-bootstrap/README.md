# W07 原机角色准备 v0.6

这是管理员准备，**不会运行 Q01 或 Q04 试验**。只用于已批准的 DistillFlow 原机。不会触碰 Dev、R51、OD02、NC05 或历史操作；不修改系统执行策略，不装服务、不保存密码、不为代理开后台入口。

1. 解压后双击 `DistillFlow-W07-Role-Setup.exe`。Windows 正常 UAC 显示此程序时确认。此构建未签名；若 Defender、SmartScreen 或应用策略阻止，请停下，不绕过。
2. 核对屏幕上的三个新账号，输入 `YES` 并回车。
3. 分别为三个角色在本机输入不同的新密码（至少 12 字符、符合 Windows 本机策略），每个输入两次。窗口输密码没有回显，这是正常的。请只留在自己的密码管理方式中，不发到聊天。
4. 把末行 `W07_ROLE_BOOTSTRAP_PASS_NO_DISPATCH` 或 `HOLD` 那一行发回。不要上传密码、私钥或原件。不要重复运行；已有对象或半完成会暂停，强制关闭也可能留下半成品。

| 账号 | 本机职责 |
| --- | --- |
| DFQ01Authority | Q01 授权与撤权状态 |
| DFQ01Observer | Q01 观察与保管，不可写授权目录 |
| DFR55Observer | Q04 观察与保管，不可写管理员持有的 Authority |

向导在标准令牌下验证各自目录的临时文件写入、读回和删除，不改现有对象；检查 Q01/Q04 角色间拒绝、运行时目录写拒绝和直属祖先修改拒绝。普通失败尝试禁用刚创建且 SID 匹配的已启用角色，不删账号或目录；进程意外中止不保证完成清理。程序未核验已部署候选令牌、账户外的真实数据来源、完整信任控制或正式准入。管理员控制的 Q04 Authority 目录为空且不授予观察角色写权限。角色自有目录并不承诺在角色掌控下不可变。

Q01 后续仍需实际授权服务、签名与同一次模型读发观察/保管。Q04 后续仍需受保护且独立控制的权威输入、同一尝试的终态/保管/观察原件及冷审。建号不是部署完成、资格建立或正式验收。

## 构建复现

Zig 0.14.1 Linux x64 官方分发 SHA-256 `24aeeec8af16c381934a6cd7d95c807a8cb2cf7df9fa40d359aa884195c4716c`。

```sh
zig rc RoleSetup.rc RoleSetup.res
zig cc -target x86_64-windows-gnu -municode -std=c11 -Wall -Wextra -Werror -Os -s RoleSetup.c RoleSetup.res -o DistillFlow-W07-Role-Setup.exe -lnetapi32 -ladvapi32 -lshell32
python3 check_build.py
```

继承 v0.4 已有 Windows API，原生实际验证须在目标 Windows 上进行，本包不将构建验收写为原机验收。
