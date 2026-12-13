# W07 双线增量 · 只读对账与观察身份

本轮在云端 Windows 做了两项新增的**只读**验证。不是原机部署、Q04 实际操作点授权、Q01 原候选链接或验收。

- **Q01 部分状态对账：**[Windows 147 条断言](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49161762121)，7/7 个试验数据库读取前后字节一致。验证同次尝试的侧账、预期后继、丢失回执及未确认处置。所有情况保留 HOLD，禁止重放、释放或接管。真实原对象、当前授权和九个权威接口仍未绑定。 [代码与说明](https://github.com/eleancorleone-png/DistillFlow/tree/ff9894d1b0e86c76f8deb3fb8dd95e05ded25bea/personal/w07-cloud-dual-r1/q01/reconcile_r2/README.md)
- **Q04 观察身份绑定：**[Windows 8/8](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49161905321)，其中 7 项原生检查。仅允许一个固定 W 状态查询；同账号不同进程、不同主令牌、旧状态或错误请求均被拒绝，数据库字节不变。没有开放执行或凭据回传。 [代码与说明](https://github.com/eleancorleone-png/DistillFlow/tree/ff9894d1b0e86c76f8deb3fb8dd95e05ded25bea/personal/w07-cloud-dual-r1/q04/role-r2/README.md)
- [Q04 首轮导入失败](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49161829515) 已保留；修复只将对象比较绑定到微软指定的 [KernelBase.dll](https://learn.microsoft.com/windows/win32/api/handleapi/nf-handleapi-compareobjecthandles)，没有换用较弱的身份判断。两线均有独立的范围限定复审，不等同于实际系统的凭证、观察或保管独立性。

后续仍从原机受信登记、实际角色与原对象的**只读核对**开始；未经单独授权不可启动候选。保留 [上一轮 R2 工作包操作卡](https://github.com/eleancorleone-png/DistillFlow/blob/37759239aa53f779fc59505b3b9e35890ac63e58/personal/w07-cloud-dual-r1/OPERATOR.md)。机器证据见 [record.json](record.json)。
