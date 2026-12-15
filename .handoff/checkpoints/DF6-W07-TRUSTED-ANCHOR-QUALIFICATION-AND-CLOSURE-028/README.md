# R28 · 独立可信状态锚资格

**结果 B：`EXTERNAL_PREREQUISITE_PRECISELY_ESTABLISHED`。共同回滚卡点未解除，26 项跟踪缺口及正式验收新增关闭均为 0。**

- **真实原机核实：** 默认隔离身份的 CIM 只读查询被拒。获允许的只读重试退出 0，报告 TPM 2.0 与虚拟化层存在；这不是 TPM 落在哪个恢复域的证明。本轮未执行 NV 命令、初始化、清除、系统变更或真实原件读取。
- **推荐 A，保留 B：** 先核实能否取得合法项目专用的非 ORDERLY NV Extend、已登记的硬件及证明密钥、复原/替换边界和 Windows 运行权限。若没有这样的硬件条件，仅切换到确有独立治理且固定当前存储身份的服务。远程、TLS、签名、备份、对象锁及 GitHub/AEM 均不能单独证明该条件。
- **现有接入口：** 固定 R27 protected FILE → R26 commission → B23/E2/R1 可复用；在真实锚与稳定任务 ID 就绪后，只接同一现行认证链，先持久储备、后读原件。下一步是在隔离项目数据上实测共同恢复后旧任务被拒、合法新任务仍可运行；同时验证换锚/离线/失配拒绝。活内存恢复不在已证范围。
- **Personal 备选，未采用：** 无合格锚时保留只读、禁用效果；即使本地看似 NEW 也不得放行。必须阻断旧入口及可回滚配置，不把它当作合格落地或正常执行可用。历史 UNKNOWN/HOLD 不清除。
- **工程边界：** 产品源码及 R27 291 项固定输入不变。31 组历史、24 组专项及 3 项防错是 R27 证据，不计为 R28 重跑。没有合格项目锚，因此未启动 Codex 复制或预做依赖未知的适配；无部署或付费资源。

[R27 固定归档](../DF6-W07-TRUSTED-CONTINUITY-SINGLE-BLOCKER-RESOLUTION-027/README.md) · [资格门槛与原始技术依据](./trusted-anchor-qualification.json) · [回归边界](./regression-results.json) · [冷评](./independent-review.json)
