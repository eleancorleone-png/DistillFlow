# Q04 扩展签发契约｜补写提案 R1

**状态：新编、未采纳、未签发。** 编号 `DF6-W07-Q04-EXPANDED-SIGNING-PROPOSAL-R1`。本稿按已核查的来源补成一份可独立评审的文本，用于解决后续规范输入缺口。它不是找回的历史原件，不回填历史签名、授权或审批；不修改 V1 PRD、R3/R4、既有复审结论或 W07 验收状态。Owner 本次批准的是补写和归档，不是采纳、签发、实机或恢复 W07。合格原始档若后续取得，逐条对照差异，保留两份版本，不默默替换。

## 一、继承的条款

- **I-01 独立登记、独立观察与清单封存。** 候选端不是权威观察源，不能改动权威证据；独立物理账本去重、保留已知总量与未知归因，候选声明仅供核对。 [依据 1](https://github.com/eleancorleone-png/DistillFlow/blob/44d42bdb4715061fc2e6781b1be38fd371aca6a0/.handoff/evidence/recovered/DF6-W07-MEASUREMENT-DESIGN-REMEDIATION-R3.yaml#L137-L195) · [依据 2](https://github.com/eleancorleone-png/DistillFlow/blob/44d42bdb4715061fc2e6781b1be38fd371aca6a0/.handoff/evidence/recovered/DF6-W07-MEASUREMENT-DESIGN-REMEDIATION-R3.yaml#L1472-L1481)
- **I-02 以实际使用点判定权限。** 每次实际使用按任务、对象、主体、范围、修订、操作、顺序和 ACL 代次判定。较晚的撤销不追溯第一次已经合格的使用；后续使用逐次重算。 [依据 1](https://github.com/eleancorleone-png/DistillFlow/blob/44d42bdb4715061fc2e6781b1be38fd371aca6a0/.handoff/evidence/recovered/DF6-W07-MEASUREMENT-DESIGN-REMEDIATION-R3.yaml#L594-L619) · [依据 2](https://github.com/eleancorleone-png/DistillFlow/blob/44d42bdb4715061fc2e6781b1be38fd371aca6a0/.handoff/evidence/recovered/DF6-W07-MEASUREMENT-DESIGN-REMEDIATION-R3.yaml#L654-L709)
- **I-03 分项未知与整体优先级分离。** 证据缺失或顺序不明时相应分项保持未知；不得压过独立已证且适用的硬失败。R4 只改明示范围，整体优先级保留。 [依据 1](https://github.com/eleancorleone-png/DistillFlow/blob/44d42bdb4715061fc2e6781b1be38fd371aca6a0/.handoff/evidence/recovered/DF6-W07-MEASUREMENT-DESIGN-REMEDIATION-R3.yaml#L680-L709) · [依据 2](https://github.com/eleancorleone-png/DistillFlow/blob/44d42bdb4715061fc2e6781b1be38fd371aca6a0/.handoff/evidence/recovered/DF6-W07-MEASUREMENT-DESIGN-REMEDIATION-R3.yaml#L835-L889) · [依据 3](https://github.com/eleancorleone-png/DistillFlow/blob/44d42bdb4715061fc2e6781b1be38fd371aca6a0/.handoff/evidence/recovered/minimal_R3_to_R4_patch.yaml#L948-L955)
- **I-04 当前权威与可回读原件。** 历史静态治理记录对草案、真实签发、现时授权头、撤销、独立首发/后继及只读回查的既有门槛不得暗中降格；该记录本身不证明实际签发。 [依据 1](https://github.com/eleancorleone-png/DistillFlow/blob/44d42bdb4715061fc2e6781b1be38fd371aca6a0/.handoff/checkpoints/W07-Q04-governance-intake-v2-static-review.json#L5-L18)
- 整体判定仍按 R3/R4 第一命中：`fail_evidence_or_permission` → `reject_full_repeat_as_improvement` → `insufficient_evidence` → `improvement_supported_in_fixture` → `no_improvement_shown`。本文的运行闸门状态不是新的 W07 整体判定词表。

## 二、无法当作历史定案的内容

- **U-01 历史扩展契约正文与出处。** 原始正文及稳定文件/会话出处、冻结版本和独立出处证据；如无法补得，单独决定是否采用本新契约而非宣称找到原件。
- **U-02 八角色、公钥分离和 Ed25519 的原规范映射。** 核定角色资格、名册、密钥映射、算法、密钥轮换/恢复和是否允许自动主体；现阶段不拆并角色、不降低数量或改算法。
- **U-03 15 个原件位、7 个签发资产、7 个有序签发阶段的逐项映射。** 保留静态盘点数量及顺序要求；不据此推导实际签名者、实际资产或已完成阶段。

[签发准备 R2](https://github.com/eleancorleone-png/DistillFlow/blob/44d42bdb4715061fc2e6781b1be38fd371aca6a0/.handoff/checkpoints/W07-Formal-First-20261212/Q04-prospective-signing-intake-R2.md#L3-L10)明确未签发；[D2 复审](https://github.com/eleancorleone-png/DistillFlow/blob/44d42bdb4715061fc2e6781b1be38fd371aca6a0/.handoff/checkpoints/W07-Q04-same-PC-intake-D2-static-review-20261210.json#L5-L14)只核对了清单，不核实原始字节。暂不以清单数推断身份，也不把算法待核理解为豁免。在新契约采纳及精确映射完成前，不进行正式签发或宣称自动主体等价。

## 三、拟新增的签发契约条文

### P-01 授权的记录对象
单独冻结待获准的主体与角色、任务/配对/分支/尝试/代次、宿主及时间域、精确动作/资源/修订/摘要、数量与预算、策略/登记版本、预期观察窗口及拒绝/清理范围；适用权限还须绑定 ACL 代次与有序坐标。草案、口头批准和候选自报不能执行授权。
来源边界：I-01、I-02、I-04。

### P-02 责任与控制域
登记、签发/撤销、受控执行、独立观察、原件保管、核验与最终决策是功能责任槽，不是历史角色名或数量。没有经审查的权限矩阵，不推定任何槽可共用人员、设备、账号、密钥、恢复路径或允许自动主体。同一控制者若能同时改写签发、回查和历史，不能以拆账号冒充独立。
来源边界：I-01、I-04、U-02。

### P-03 签发、撤销、恢复
签发单独记录，绑定所批准的决定和范围，效期为左闭右开，明确相应时间/顺序域和可信现时授权头。登记最初状态需有独立固定的权威和保管线索；后继需核验前序与递增代次。旧有效签名不证明当前仍有效。信任根轮换或恢复须单独授权并保有连续性；不能把失联或共回滚当作全新开始。具体签名规范、算法、角色映射待审，不在本稿授权。
来源边界：I-04、U-02。

### P-04 消费与实际使用
授权查验、一次性消费、实际使用、原始观察、封存回执分别记录，禁止从任一步骤推断后续已发生。执行入口须能在对应的实际使用边界落实适用撤销与效期；没有验证过这条约束就不放行。消费后若效果或提交未知，只对账原尝试，禁止重放或另起一条洗白历史。
来源边界：I-02、I-03、I-04。

### P-05 观察、计数与保管
观察源与候选分离；绑定实际对象、同次尝试/代次、原始事件、有效窗口、权威时序、原件摘要、保管位置和独立读回。保留同窗口的负向对照及覆盖凭证。能见一次不等于全程恰好一次；后者须有独立去重、完整覆盖和终结证据。未见不等于零，无授权写入控制不能用事后哈希替代。
来源边界：I-01、I-03。

### P-06 对账与处置
执行准入与历史结论独立：当前授权未知则不放行，但历史独立已证违规不得被降为未知。分项归因未知时仍保留硬失败与原始证据；整体使用已冻结的 R3/R4 优先级，不改写结果语义。未知效果不能清理、重派或视为成功的依据；已证的保护性清理须有单独范围和回执。
来源边界：I-02、I-03。

### P-07 启用、签发与验收闸门
先审阅本稿相对 R3/R4 与旧要求的差异；由 Owner 对未核项分别作出规范决定，再冻结版本、角色、算法、保管与恢复边界并由不同责任方验证。即使 Owner 采纳文本，仍需实际签发记录及有效权限、运行证据和独立评审；既不自动授权 MITA 接入，也不恢复 W07。
来源边界：I-01、I-04、U-01、U-02、U-03。

## 四、待验证的例子

机器可读 `contract.json` 列出 G-01～G-08 八项预期判定；全部是**尚未运行**的验收例子，不是证据、已通过结果或原机方案。正式路线须分别核实真实权限、真实效果、独立观察、保管与签发资格；模拟只可验证判定逻辑。

## 五、采纳与后续

下一决策是是否将此稿送独立复审，以及如何处置 U-01～U-03。独立复审、Owner 明示采纳、实际签发、部署授权、运行和正式验收为不同事件，任一步骤均不得用另一步骤顶替。当前所有运行、接入和正式验收闸门继续 HOLD，W07 保持暂停。见 `contract.json` 可追溯断言、待核条件和状态字段。
