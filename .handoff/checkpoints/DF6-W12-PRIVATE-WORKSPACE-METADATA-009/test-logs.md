# 固定测试证据

[同提交运行](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49931313076) attempt 1： [Windows 486](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49931313076/job/153895294214) · [Linux 342 + 144 跳过](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49931313076/job/153895294846) · [Linux 非 root 安装](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49931313076/job/153895294863) · [Windows 普通用户安装](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49931313076/job/153895585998)。两端报告 `INSTALLED_W12_METADATA_PROJECTION_PASS`，同归档摘要。SQLite 观测限于装机检查器的一条真实连接/合成读事务，非全进程遥测。

工程合入前发现共享草稿传输存在截断，所以从原固定 state.py 仅插入经审的窄方法；**未提交截断文件**。独立冷复审对原、新完整源码复算，移除该方法后全文件一致。
