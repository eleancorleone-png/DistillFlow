# 19:50 · 新资源纳入两线求解空间

Owner 提供现有 Google AI Plus，并表示可在 Windows 原机安装、亲自登录官方 Antigravity；独立留证可考虑低成本云存储，新增资源期望不超过 RMB 10/月。不是购买、部署、交付凭据、原机接管、实际模型调用或正式验收权限。首次只请 Owner 安装官方 App 并登录个人账号；不要打开真实项目、升级或跑任务。

## 真实对话接力

[Antigravity 价格页](https://antigravity.google/pricing/)列出免费个人 App/CLI 和基础使用量；Plus 不是 Pro/Ultra 的云端远程 Agent 或高额度资格。[官方 FAQ](https://antigravity.google/docs/faq/)仍要求账号地区和年龄符合，不假定 Owner 能登录；遇错停在提示。Windows 采用[官方 App 下载](https://antigravity.google/download/?os=windows)，不要求 CLI 命令。官方 [MCP](https://antigravity.google/docs/mcp/) 文档支持本地 stdio，但先核实具体已安装 App 的隔离工作区配置和授权，不以全局配置/自动信任为兜底。

新增可改变决策的接缝：141 `register-and-prepare` 在固定登记成功的进程里取得可信摘要，分离的 `serve` 仍需要独立固定的摘要和定位。App 登录本身不填补这一点。优先复用已获准的可信调用器，在登记成功时将定位与摘要通过受控本地一次性交接提供给启动端；如果需要新实现，先在合成 Windows 试验验证交接，不把摘要或项目原件放进提示词、公共日志或不受审工作区配置，不在启动时把现有登记自己重算当可信固定值。若只能改全局配置、扩权限或不能证明交接，局部 HOLD。后续实际宿主先做最小发现；真正模型用原机、Synthetic、按次同意后再做「继续」及当前成功/旧版拒绝，原始 141 工具回执单独核验，模型自述不算证据。普通 ChatGPT 体验与真实外部保管仍各自待证。

## 跨控制域证据保管

[Cloudflare R2 Standard](https://developers.cloudflare.com/r2/pricing/)免费用量每月 10 GB-month、100 万 Class A、1000 万 Class B；桶锁可由有相应管理权者解除，[R2 锁机制](https://developers.cloudflare.com/r2/buckets/bucket-locks/)。可用于风险准则仅含候选/测试角色写改防护的探索，不默认等价于 S3 Compliance。S3 Standard 以公开美国东部示例：1 GB-month + 1000 PUT + 1000 GET = USD 0.0284，按[人民币汇率近 6.7](https://www.chinamoney.org.cn/english/)约 RMB 0.19，未计税、流量/专门服务、地区与现行账户条款；不把 S3 免费资格或云告警当硬限额。[S3 价格](https://aws.amazon.com/s3/pricing/)。不同时开两家，不启用非必要 KMS、复制、日志或常驻资源。实际用量设为一项合成、一个受限位置和有限读写字节/次数，无自动充值。

**优先 S3 的版本化短期合成试点而非立即启用不可逆锁。** 前提是指认独立于候选控制的保管方会话/入口与安全凭据路径。保管人直接接合成原始请求，并直接记录它真实产生或实际收到的合成响应（不冒称生产提供方），继承 142 Unix 观察形状与 133 精确核验；候选只是合成请求者，无存储/保管工作流修改权限，不能靠候选上传来制造独立性。保管角色创建一个私有对象，[强制条件写](https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes-enforce.html)并不单独抵抗控制方更改或删标；显式禁测试角色写改、删除或改策略。生产者与观察者退出后不同获准角色通过 [GetObjectVersion](https://docs.aws.amazon.com/AmazonS3/latest/API/API_GetObject.html) 回读确切版本和同一发生的两个原件。同次与版本均须核验。若真正门槛要求连保管管理员也不能在保留期修改/删除具体版本，才评估[短期限的 S3 Object Lock Compliance](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock.html)，独立审批不可逆留存，不作为这次合成的默认。对象库不能创建合格第一手观察或保证正式独立性。

实际状态：未安装确认、未登录确认、未开通、未调用、未付费。下一项需要 Owner 的操作仅安装与登录；保管面明确具名环境、角色、预算和清理后，才提出一次准确开通/授权。允许分别推进，未达到正式门槛。
