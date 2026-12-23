# FR007 / DF-COMB-042 C13 联合定稿：Owner 控制台最小真实证据视图
V0.8固定PRD 50ea08b19f22b3f0464d65b63f9904ea934da7eb。最新真实需求是 M11 首版正式控制台；M12长期策略搜索尚未形成真实研究条件；M0≥1分钟策略决策而非交易事件采样限制。两个独立起草席均建议同一证据切片，独立修订 GO；联合研发而非各自重做。四份固定公开/脱敏归档直接读回并核对Git blob及本地 SHA256；仅只读。如已验证的固定源读取白名单不覆盖这些路径，则使用原有 GitHub exact ref 读回和标准库绑定，不扩大白名单或假称旧读入口兼容。

- FR005 commit 3503b04844887b325b5c52e1f826ce348196aff1, path research/financial-lab/DF-FR-005-receipt.json, blob 58d5d4e85795725cabcfbf713ecb4aabe5f5f40c, SHA256 f30e71bc7da1e181ed44c03ccdd630ca2eceed81218c83ac9aaa518a42082cd8
- FR006A commit 1453156d24cc7a59a06147554c6bf253840c0538, path research/financial-lab/DF-FR-006-A-binance-source-qualification.json, blob 8435c7e7bf9009615c3fc205e0ac03aaefe4374e, SHA256 b6a741f002858430c78c8d528a2b4f42a603c0c16d09d90a7b0aaa82f61843e5
- FR006B commit 424141fde7801134648c1af75849f76ad8aba42b, path research/financial-lab/DF-FR-006-B-receipt.json, blob d93672629259bb609f708ede4a520f3f74923319, SHA256 eab80e535d4b05e55d352bbcecf2037cdfc2b8f2f20ae13932fe5fcf7689c577
- DF041 commit 5bfdc039ac6e6a2dc7089d4c33583273d64dd8b8, path research/full-capability-composition/DF-COMB-041-receipt.json, blob e329d6d81dad6a86512a0f1a3908506d3e4a361b, SHA256 cf720c64553405b981b0acd438f0ee69cf0cefc50de038796b8f988349e22e04

## 执行与验收
- 一套本地静态只读结果（JSON结构化投影+HTML/CSS或SVG），优先用成熟原生工具，不新增服务器、DB、外部资源、脚本、CDN或账户。输入文件只读，完全固定白名单和哈希、项目/round/version绑定、输入缺失/错误/损坏时拒绝产生正文，无默认为空/0的处理。每项实数值携带来源commit/blob/JSON pointer和单位、数据类型。HTML动态内容统一转义，固定允许来源链接。原件不变。
- 三块：1 实际归档研究进度和状态（FR005/006A/006B/DF041及当前阶段，不计算虚假累计数，区分HOLD/NOT_RUN/UNKNOWN、last archived非实时）。005 16独立配置×串行并行1/2/4、确实重复了相同配置，不当48独立策略；显示实际运行耗时与负速度收益。2 006B 32主要组与34引擎调用、额外2次guard边界执行偏差；显示四档比例/固定 q、浅深盘口、方向/成交及费用、价差、走档和成本率，固定组对照，虚拟单位，不称P&L/收益率/真实容量；DF041在同32条核验不重复计入新实验。3 006A实际索引/许可/市场数据资格HOLD，真实覆盖未知，未获取数据不是市场零。其余七域所需数据若无则区分状态，M0无策略周期证据则不列合格，M12未跑不造种群，真实OOS、冠军、实盘、活跃任务、费用和任务控制缺证明确。无模拟UI当实盘。
- 验收：四份固定原件完整核验，所有显示字段可回查，独立冷席至少每源2关键字段及一个完整资金组独立复算；零、缺失、null/错误schema和错项目、错版本、篡改、HTML特殊字符、未知拒绝；同输入重复输出确定；不写原文件。不以固定的预期标签取代真实源值。真实本地 Chromium 或可合法用的等价浏览器在约390px手机视口和桌面实际渲染，核对无横向溢出/图例/单位、无外部请求、无控制按钮；若不能实际渲染则UI_HOLD。实际消费席依据面板选择至少一项真实行动/阻塞，不能把模型自称喜欢当收益。没有平台当前合法私有接入不提供公网或暗链；不宣称实际手机远程访问、服务端Owner身份、刷新监控、任务控制、完整M11、策略有效、G2或新增全局能力通过。
- 无额外费用、金融数据读取、账户/交易、权限扩大、发布。独立八维冷评和主控证据归档；下一步依实际需求独立选题，不为完成轮数制造任务。
