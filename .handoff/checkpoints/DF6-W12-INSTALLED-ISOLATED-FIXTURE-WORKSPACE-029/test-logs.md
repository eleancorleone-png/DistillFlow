# 029 固定 Actions

- [49969313188 四项](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49969313188) 最终固定 `c6e98994ced5854634904b8db7a0ea45aedc20f4`；0.25.0 同包 725373 B /73 项，SHA-256 `18b49ed57b08ed6daeb24a9b5537680a075bd98385d6c2c28343f94a64767c8a`。Windows [154023364620](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49969313188/job/154023364620) 578/578，Linux [154023364558](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49969313188/job/154023364558) 432 过、146 平台跳。
- [Windows 154023836958](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49969313188/job/154023836958) 先保留既有普通用户实装，含 027/028；另以同包新普通身份跑预装 Firefox 161.0.1 / GeckoDriver 0.37.1，未放宽沙箱。两个输入框空白、独立阶段 nonce；浏览器两屏展示同一已校验差异/请求，实际按控件分别输入本次摘要。停止负例只有首项批准，无事务；同订单制造的是固定新隔离事务，不把旧状态当新运行。
- 原版实际 [2,2] 一过一败、隔离版 [2,3] 全过，与同次已装只读 status 一致，原件和非目标未改，release=false。HTTP 重放和错误钉 403、模块时限/权限/未知注入是另外证据，不冒充浏览器或系统遥测。无在途取消证明。
- [Linux 154023364169](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49969313188/job/154023364169) 非 root 同包安装，默认与 --half 两方式均明确拒绝，定向 Python 审计 bind/spawn 0，浏览器未运行；不少报平台跳过。
- [初版 49969066070](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49969066070) 实装 Firefox 已过，两套源回归各一错：伪 plan 未满足 027 意图校验，故没进入预期矛盾 status 断言。最终仅修测试前置，使实际 _verified 先接受合法意图/执行回执，再测试超时、无 status、矛盾 status；仍限定调用次数和禁止重跑。产品代码未改，不擦除首版失败。
