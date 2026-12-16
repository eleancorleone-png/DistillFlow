# 013 · 固定运行证据

最终 [run 49935491467](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49935491467) attempt 1。固定源码两组成对历史测试在 Windows/Linux 都实际 ok、不跳过：[Windows 500](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49935491467/job/153909762945) · [Linux 356＋144 跳过](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49935491467/job/153909763445)。[Linux 普通安装](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49935491467/job/153909763359)和 [Windows 普通账号实际安装](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49935491467/job/153910003850)绑定同包。Windows 六个拒绝场景、两个执行边界零回调、原件不变、正常三类用法均已核实。

首版 [49934841550](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49934841550) 限于合法语法重复；冷审发现 direct 混合未知参数时诊断优先级会回显，新版 [49935094328](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49935094328) 修复并对照固定旧 direct。最终再加入旧 launcher 成对哨兵。没有把旧版实际安装或运行冒充做过。
