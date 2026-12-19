# DF6-W08-CI-PROTECTED-SYNTHETIC-ONE-TIME-CONSUMPTION-088

通过的是 Windows CI 临时合成许可记录，不是产品写入。两个进程对同一份许可实际执行原生排他创建，一方创建并核对完整终态，另一方收到 Win32 80 并拒绝。重启拒绝，被强制终止且没回成功的独立用例再启动亦拒绝。错绑未转换；受观察的 117 项不变，临时记录目录清理无报错。

086 受保护启动与 087 出货运行时代码保持。Linux 验证两个 CI 辅助程序均未打进包；本轮未重跑全部源码回归。保留三次失败和 086 历史 Windows 网络阻塞，不推断旧重命名竞争的未知根因。实际效果入口不启用，不证明真实写入守卫、生产权限、断电、W07 或正式验收。

[固定 CI](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50425864039)
