# 031 固定 Actions 及边界

[最终 49974074148](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49974074148) 四项通过，候选 `da676ef33494215bb8d3c44b77c8abdce8cd34cd`，0.27.0 包 746469 B / 74 文件，SHA-256 `e22062607853fd6c96bc4f12edbca21670dcd32fe65e4169f6c650a090528dc4`。

- Windows [154039115631](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49974074148/job/154039115631) 592/592；Linux [154039115122](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49974074148/job/154039115122) 446 通过、146 平台跳过。新增 8 项有限发布相关测试均过。
- [Windows 实装 154039594945](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49974074148/job/154039594945) 普通临时身份、无管理员或提权、清理空；[Linux 实装 154039115499](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49974074148/job/154039115499) 非 root、同包。未注入有限发布实际准备成功，Win 1771 B、Linux 1769 B，实例与时点证据可变，保留各自摘要。
- 另有注入边界：分别令发布和票单独到期。读前/派生/消费/组装时实际观察读数各 0/1/2/2，均不交付；该计数不等于物理遥测或阻断所有在途 I/O。新读票不续期，异常/回拨拒绝，显式撤销后 1→2→3 的新一代；四条现有标签与旧引用拒绝。有限封存未调用备份、登记或 keeper，原无限时 026 保留。
- [首版 49973927058](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49973927058) 双回归绿，Linux 安装旧 030 见证仍钉 0.26，导致该项失败，Windows 安装因依赖跳过。修复只更新见证精确包标签，新轮按同包实际装验；未改有限发布逻辑，不把旧失败当通过。
