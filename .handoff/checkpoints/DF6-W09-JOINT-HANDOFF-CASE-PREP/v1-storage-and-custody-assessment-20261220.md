# DistillFlow V1 存储调查：本地为主，只给独立原件准备一个位置

2026-12-20 · 固定工程基线 `e723f43d678470d27109221396ab6bf3bbafc962`。这是需求/选型研究和合成试点方案，不是采购、部署、读取私人数据、正式保管资格或验收授权。Owner 已下载 Antigravity，安装/登录和实测均未核实；存储评估不等待登录，也不影响接力线。没有开通账号、创建桶、访问私有服务或花费。

## 1. 三类存储加一份运行账本，不要合并

| 内容 | 默认位置 | 原因与边界 |
|---|---|---|
| 用户原稿、项目私有状态、草稿/修订、确认留存结果、恢复数据 | 用户控制的本地私有项目；另选已经获准的本地备份位置 | [106](../DF6-V1-ORDINARY-LOCAL-DRAFT-WORKSPACE-106/README.md)、[108](../DF6-W06-ONE-LOCAL-REVIEWED-REVISION-108/README.md)、[111](../DF6-W11-KEEP-CURRENT-LOCAL-VERIFY-RESULT-111/README.md)、[132](../DF6-W14-REAL-WINDOWS-OFFLINE-LIFECYCLE-132/README.md)已经分别验证局部留存/重开或离线生命周期，产品日常不靠云盘。不能把目录直接搬到云对象库，不建议把运行中的 SQLite 文件直接交给普通云同步；需要备份时用已验证的一致性快照并试恢复，不将复制的授权或旧保护状态恢复为有效权限。见 [SQLite 快照说明](https://sqlite.org/backup.html)及[099 清洁停机边界](../DF6-W02-PROTECTED-CLEAN-SHUTDOWN-REOPEN-099/README.md)。 |
| 安装候选、源码和回归来源、AEM 索引、公开脱敏结论 | 现有 GitHub 固定提交、合规产物和公开摘要 | 保持版本可追溯，拒绝私有原文、账号、临时凭据及秘密 URL。Actions 产物可过期，也可由有相应写权的角色删除；在发送方可控的项目中不能充任独立见证。[GitHub 官方](https://docs.github.com/en/rest/actions/artifacts) |
| 发送许可、尝试号、预算预留、请求摘要、用量对账和终态 | 现有受保护运行账本；不迁移到对象桶 | [095](../DF6-W04-DEEPSEEK-ATTEMPT-BUDGET-ADMISSION-095/README.md)验证有界 mock 预算门，不是付费回执或原件。UNKNOWN 保留，余额或账本记录不作事后查原件依据，不重复发请求。 |
| 真正需要隔离的原始证据 | 只把授权范围内同一事件的必要原件写到独立控制的私有原件保管 | 保存直接观察到的原始请求、原始响应（缺失或截断原样记录）、必要的工具调用和返回、同次标识、固定候选、受控授权/终态/用量引用、原始字节长度和哈希。读回索引限授权角色；对外只保留脱敏的结果或引用。不能把浏览器全部历史、完整项目、API 密钥/授权头、个人账号数据塞进保管库。真实内容、跨境/区位、期限均另核政策及 Owner 权限。 |

## 2. 云桶不是独立保管方

[133](../DF6-V1-DUAL-CLOUD-REUSE-133/README.md)在进程活着时实际回读了双向合成原件（一次 490 B 请求、1258 B 响应），另一次原件完整但终态仍 UNKNOWN；没有第三读者或作业结束后留存。[136](../DF6-W11-LOCAL-FIRST-BYTE-CUSTODY-136/README.md)验证一帧，未留存独立回读。[142](../DF6-W11-UBUNTU-ORDINARY-OCCURRENCE-142/README.md)三普通身份退出后精确读回，但一个管理域，响应是合成的，清理后未保留。收到首字节、哈希相符、桶版本存在、终态正常和真实 provider 可核验是不同事实。现有 [095 客户端](https://github.com/eleancorleone-png/DistillFlow/blob/f9ee177116597590a9cffe9a0f644154f55c9167/distillflow/deepseek.py#L363-L388)的本地对账并不是提供方回取。

推荐一次性合成链路：**合成生产者 → 独立保管方控制的直接观察入口 → 私有版本化对象库 → 双方退出后独立只读核验**。优先复用已获准的临时执行环境，保管端自己运行固定观察代码、取得精确字节并封存，不从生产者的日志或二次导出搬运。备选是把固定已审查发送器放在独立保管方控制的边界内，由保管方按批准调用，直接记录发出的和收到的原件；合成首试只用确定性模拟响应。不要为捕获改弱现有直连或向未经授权的代理暴露密钥。生产者不能控制保管作业、权限、角色、对象或审计记录，甚至不发对象存储凭据。读者使用不同身份，仅能读一个明确对象版本，无修改/删除/委派权；独立确认同次原件及进程退出。供权限的人、可以改策略的人是否在同一控制域，要实测或有受信别证。OIDC 建立的是期限短的身份，不自动等于独立；只有在保管方控制的工作流上按具体 repo/environment 绑定，才考虑复用，不接现有候选可修改的公共工作流，不发长期密钥给用户消息。[GitHub 可短期授权](https://docs.github.com/en/actions/concepts/security/openid-connect)。

试点用一件有界合成原件，版本开启、禁止公网、仅一次条件创建，保存确切 VersionId 与独立关联；验证候选无改写/删除/改策略能力，读者按准确版本回读，错发生或不完整不能通过。短保留建议例如 7 天内完成核验，须先商定；核验后验证按确切版本清理，派生脱敏回执留 Git。真实生产期限、权责或管理员威胁模型未决定，不能先开不可逆 Compliance/永久法律保全。中断/上传回执不明时保留 UNKNOWN 和已存事实；只做无副作用回读核对，不把再发模型或盲目追加新对象当恢复。

## 3. 服务比较

| 服务 | 适用位置 | 决定性的区别 |
|---|---|---|
| **AWS S3 Standard（首选有条件）** | 私有独立库的小量合成试点与更严的长期候选 | 有[精确版本](https://docs.aws.amazon.com/AmazonS3/latest/userguide/Versioning.html)、[条件创建](https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes-enforce.html)、[限定 VersionId 的权限](https://docs.aws.amazon.com/AmazonS3/latest/userguide/amazon-s3-policy-keys.html)、[Object Lock](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock.html)和可选对象级审计。条件创建只看当前版本，不能代替禁删、禁改策略与版本回读；锁对象版本不保证最新版本不变，也不能代替独立首采。首试先用受控角色、短期保留；管理员也不可删除/缩短时才另外批准短时 Compliance。若需证明对象请求身份，CloudTrail 数据事件不默认记录，限试点桶/前缀并另外计价；事件日志不含原始模型传输的替代品。 |
| **Cloudflare R2 Standard（辅助或限定范围备选）** | 成本低的备份、可更换的工程制品；也可评估有独立角色的窄范围留存 | [免费额度](https://developers.cloudflare.com/r2/pricing/)每月 10 GB-month、100 万 Class A、1,000 万 Class B，直接出站免费。具[条件操作](https://developers.cloudflare.com/r2/api/s3/conditional-operations/)及[桶锁](https://developers.cloudflare.com/r2/buckets/bucket-locks/)，但有管理权限者可移除锁规则，且[S3 兼容表](https://developers.cloudflare.com/r2/api/s3/api/)不支持标准桶版本管理。不能直接代替既定按 S3 版本验证方法；如考虑唯一对象键的等效路线，须另外证明相同保证。 |
| **Backblaze B2（强备选，不同时开通）** | AWS 开户受阻或已有独立 B2 控制域 | 支持[按 File ID 读精确版本](https://www.backblaze.com/docs/cloud-storage-file-versions)、[Compliance Object Lock](https://www.backblaze.com/docs/en/cloud-storage-object-lock)，[现行价格](https://www.backblaze.com/cloud-storage/pricing)列小量免费和超额 USD 6.95/TB/月，出站免费量为平均存量 3 倍，额外 USD 0.01/GB。支持[按类别的每日费用限额](https://www.backblaze.com/docs/en/cloud-storage-create-and-manage-caps-and-alerts)，不可当全账户月硬顶。S3 兼容不是所有条件策略等价；B2 的条件写拒绝、身份和审计形状需按实际候选重新验。 |
| 现有 GitHub/Drive/CAR | 继续作开发产物、授权附属资料或合成中转 | 不因版本号、可检索或已有免费账户而自动拥有独立捕获、候选无法改写和退出后独立回读；不搬私有原件到已知公共 GitHub。 |

## 4. 用量估算与真正会超支的部分

资料来自[固定 095 客户端](https://github.com/eleancorleone-png/DistillFlow/blob/f9ee177116597590a9cffe9a0f644154f55c9167/distillflow/deepseek.py)：这一实现的请求上限 128 KiB、响应读入上限 1 MiB，不是所有模型或 Antigravity 的上限。估算给一个包含双调用及清单的事件 **4 MiB**（规划上限，不是测得实际用量）。合成首试建议这一件对象、不设常驻采集、限写读数。上限超出则不静默截断声称原件完整。

[S3 us-east-1 示例](https://docs.aws.amazon.com/solutions/latest/live-streaming-on-aws-with-amazon-s3/cost-example-1.html)按 Standard USD 0.023/GB-month、PUT USD 0.005/千次和[GET](https://aws.amazon.com/s3/pricing/) USD 0.0004/千次；换算约 6.706 RMB/USD（[CFETS](https://www.chinamoney.org.cn/english/)）。住宅/账户地区未必适用这个美国示例，[AWS 中国与全球账号/账单分开](https://www.amazonaws.cn/en/about-aws/china/faqs/)；拟用地区确定后再依官方价重算。以下估算不含税、实时模型、独立计算、特殊传输、重审记录额外存放或超额计费：

- **一次 4 MiB**按整月、10 写/20 读保守计，S3 示意约 **¥0.001**，不预言账单最小单位或账户资格。
- **100 次/月，保留 90 天**，三个月上限约 **1.26 GB**；预留每月各 1000 写/读，S3 约 **¥0.23/月**。仍在 R2/B2 小量免费存储额度内，前提账户总用量及各请求/出站规则符合。
- **1,000 次/月，保留 90 天**约 **12.58 GB**；按各 10,000 写/读，S3 约 **¥2.30/月**。版本分别按完整物件计费；过期看见删除标记不等于物理旧版本已消失。
- [CloudTrail 对象数据事件](https://aws.amazon.com/cloudtrail/pricing/)的示例 USD 0.10/10 万，2,000 件约 ¥0.013，**不含**日志对象存储/投递或查询；初次只按必要桶记录，不开全量日志、CloudTrail Lake、CloudWatch 汇聚、KMS 或跨区复制当默认。最容易超支的是独立捕获端的运行形态：[单个公网 IPv4](https://aws.amazon.com/vpc/pricing/)常驻即约 ¥24.5/月；文档示例 NAT 单网关仅时费即约 ¥220/月。优先已获准短期执行，确有新建理由再看按次运行（[Lambda](https://aws.amazon.com/lambda/pricing/)不是同域外信任的保证，别先接常驻公网入口）。[AWS Budgets 提醒延迟](https://docs.aws.amazon.com/cost-management/latest/userguide/bcm-lite-use-budget.html)，¥10 是设计上限和停止点，不是供应商硬顶。试点由控制权限、用量上限、短凭据和清理控制；不配自动充值或无限重试。

**现在的行动：** Antigravity 登录以后再继续宿主试验；存储现在**不开户、不发密钥、不购买**。先确定一个独立于候选、可合法控制的现有观察者执行环境及真正分离的只读角色。满足后建议只开一处、一个版本化私有桶、一次合成，确认短留存和清理，再向 Owner 提出具有确定对象和费用边界的单次开通/批准。若独立观察仍不成立，买 S3/R2/B2 任一都不应让该门判过。
