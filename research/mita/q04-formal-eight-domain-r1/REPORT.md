# Q04 正式版八路研究｜裁决与最小证明路线

**裁决：在已经核实的现有配置中，不能放行 Q04 正式版。不是说 Q04 原理上做不到。** 推荐条件路线：一台 Windows 执行机，配独立治理及恢复域，并对 R3 指定的真实效果提供受保护的实际使用边界、独立观察、原件保管和读回。八个方向分两批独立完成文档研究；都请求了高推理强度，实际模型分配未作为证据。无采购、联系、开通、原机、实施或验收。

## 为什么今天还不能宣称解决

| 门 | 目前核实的结论 | 解除需要的第一手证据 |
|---|---|---|
| 合同和资格 | 原 V1 和 R3/R4 可追溯；扩展签发历史原件未证。扩展签发新稿不构成历史原件、签发或采纳。 | 取得真实原文，或经明确流程独立复审并前瞻采纳不降已知要求的新稿；着重区分首次需要/实际使用、独立首登/现时头，以及完整独立窗口/同窗负控。 |
| 权威和恢复 | [已核登记预检](https://github.com/eleancorleone-png/DistillFlow/blob/9966aaa7686a56b98f9301b7846ee3f87c2f94c8/research/mita/redesign-r2/verification-r1/p2-existing-domain-precheck.json) 未确认合格现有域；外部服务可成为条件候选，并不能凭产品名授予独立性。 | 一个已存在且获准核验的控制域。证明开发端不能单方面改根、回滚当前授权/撤销、接管验证策略、毁掉原件或通过备份和账户恢复重新登记为可信。区分停机和伪造可接受历史。 |
| 实际效果及原件 | 未找到 Windows 下现成替换，能对原方案的真实本地读取、解引用和出站授权明文同时提供合格证明；远端回执证明的是目的端自身的事件。 | 逐动作绑定真正的使用、权限代次、精确对象/范围或已授权负载和时序；证明约束所在、合格独立原始观察、覆盖/终止、候选不能改写的原件和独立读回。若效果仍由受威胁部件控制或观察不到合同对象，则不通过。 |

R3 明写防止**或检测**候选篡改，同时要求候选不能改写权威证据。不要把整部 R3 改写成必须阻止所有管理员活动。若 MITA 声称约束未授权效果，须对纳入威胁范围的路径证明确实能约束；检测结果不能当作阻止结果。要先冻结具体威胁模型，尤其不擅自决定 Windows 内核/管理员是否在正式范围内。[证据职责](https://github.com/eleancorleone-png/DistillFlow/blob/44d42bdb4715061fc2e6781b1be38fd371aca6a0/.handoff/evidence/recovered/DF6-W07-MEASUREMENT-DESIGN-REMEDIATION-R3.yaml#L137-L195) · [Q04 条目](https://github.com/eleancorleone-png/DistillFlow/blob/44d42bdb4715061fc2e6781b1be38fd371aca6a0/.handoff/evidence/recovered/DF6-W07-MEASUREMENT-DESIGN-REMEDIATION-R3.yaml#L1472-L1481)

## 八路研究的交叉结论

| 方向 | 结论 | 一手材料 |
|---|---|---|
| Windows 实际效果 | 常规监控拼不出同次原文、授权时点和独立原件；受保护执行区只是受审对象，并非现成适配器。 | [ETW 完成事件](https://learn.microsoft.com/en-us/windows/win32/etw/fileio-opend)；[Windows 连接事件](https://learn.microsoft.com/en-us/windows/security/threat-protection/auditing/event-5156)；[VBS enclave](https://learn.microsoft.com/en-us/windows/win32/trusted-execution/vbs-enclaves) |
| 硬件与恢复治理 | TPM/硬件域可能保留不可共同回滚的事实；须核实所用硬件、重置与重登记权限，不能因密钥不可导出证明效果。 | [TPM 规范](https://www.trustedcomputinggroup.org/resources/documents/tpm-library-specification)；[Windows TPM 初始化及清除](https://learn.microsoft.com/en-us/windows/security/hardware-security/tpm/initialize-and-configure-ownership-of-the-tpm)；[TrInc](https://www.usenix.org/legacy/event/nsdi09/tech/full_papers/levin/levin_html/index.html) |
| 独立运营和保管 | 外部现有机构域或多方治理可以自动处理常规事务；域独立需核实实际管理员、恢复、删除与读回权，未找到合格实例。 | [CCF 恢复](https://ccf.dev/main/governance/accept_recovery.html)；[S3 对象锁](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock.html)；[DynamoDB 事务及恢复边界](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/transaction-apis.html) |
| 撤销、顺序和终态 | 把授权/撤销约束绑定资源实际效果，而非前置查询；已发生效果与丢回执分开，未知只对账原尝试。 | [Chubby §2.4](https://static.usenix.org/events/osdi06/tech/full_papers/burrows/burrows_html/)；[Zanzibar](https://www.usenix.org/conference/atc19/presentation/pang)；[RIFL](https://www.sigops.org/s/conferences/sosp/2015/current/2015-Monterey/126-lee-online.pdf) |
| 原契约与角色资格 | V1 和 R3/R4 不以台数或自然人数直接定义独立；完整扩展签发原件、资格映射仍未证实，新提案未采纳。 | [R3 独立证据六项](https://github.com/eleancorleone-png/DistillFlow/blob/44d42bdb4715061fc2e6781b1be38fd371aca6a0/.handoff/evidence/recovered/DF6-W07-MEASUREMENT-DESIGN-REMEDIATION-R3.yaml#L1472-L1481)；[补写签发提案](https://github.com/eleancorleone-png/DistillFlow/blob/724b0f6864eafc490a47f6c82d66ce493db918f7/research/mita/contracts/q04-expanded-signing-proposal-r1/CONTRACT.md) |
| 跨行业联锁与清算 | 联锁须在实际路径生效且观察要从直接来源取得；独立清算终局仅证明结算，不证明原机发送次数。 | [HSE 失去独立联锁实例](https://www.hse.gov.uk/safetybulletins/vapour-recovery-overfill.htm)；[PCAOB 直接确认](https://pcaobus.org/oversight/standards/auditing-standards/details/AS2310)；[Fedwire 回执不明处理](https://www.frbservices.org/financial-services/fedwire-funds-service/fedwire-funds-service-business-continuity-guide/) |
| 条件不可行与反例 | 所有受信观察可共同回滚到同一可接受状态时，无法区分真实旧历史；独立固定头或受保护状态可破前提，但仍要证明效果与观察。 | [Memoir](https://www.microsoft.com/en-us/research/publication/memoir-practical-state-continuity-for-protected-modules/)；[RFC 9334 新鲜性](https://www.rfc-editor.org/rfc/rfc9334.html#section-10) |
| 合格预检与最小试验 | 先凭读回的治理/恢复/效果路径剔除不合格候选；另外授权后的一次无敏感数据的原机试验，只验证该夹具，不升为正式。 | [NIST 审查方法](https://csrc.nist.gov/pubs/sp/800/53/a/r5/final)；[R3 实际用时和完整窗口](https://github.com/eleancorleone-png/DistillFlow/blob/44d42bdb4715061fc2e6781b1be38fd371aca6a0/.handoff/evidence/recovered/DF6-W07-MEASUREMENT-DESIGN-REMEDIATION-R3.yaml#L594-L709) |

## 优先路线及停止条件

1. 首选现成的独立控制/恢复方，不要求添第二台电脑，也不要求每天手工审批。治理/紧急撤销/恢复的独立性要能证实；自动程序处理已获授权的常规动作。同机不同账号、另开一个自己可恢复的云账号、匿名称谓，均不能代替。当前没有证据证明这样的合格方已可用，也没证实有零额外成本的完整路线。
2. 再选 R3 认可的一个低风险原生效果画出实际使用点和观察边界；独立治理与实际效果证据缺一不可。A 的部件可借成熟治理/存储，B 的本机隔离只在实际资源、观察和可核恢复真的受独立边界约束时可讨论。状态机、日志、签名、远端提交不能证明本地事件发生。
3. 只有合同资格、控制/恢复、当前权威和原始测量边界均已只读核实，再单独申请一次用非敏感夹具的原机证明：同次原证、可验证用时授权、同窗负控和明确终态，并从独立私库直接读回原件。通过只算该夹具证据，不替代完整正式覆盖。撤销或效果未知不重试，只对账原尝试；当前状态未知不能抹掉独立已证的过去失败。看到一次是下界，不是全程确数。
4. 如果同一对手能共同回滚、换根并让验证器在两段不同历史后收到相同可接受证据，则软件无法可靠区分；可选择拒绝，不可选择假验收。用独立保持的事实破除此条件是研究方向，不是已经找到合格部署。

### 最小下一步

若确有现成独立托管方或受不同治理的控制边界，只需要现有可查出处或项目内部的不透明引用，并另行确认只读范围，不要交付密码、私钥或原始用户载荷；若没有，暂不投入部署或购物。分支只记录研究，正式资格 HOLD，W07 暂停。
