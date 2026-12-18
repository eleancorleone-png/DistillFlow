# DF-V15-ACCESS-PROBE-001 — V1.5 模型原生接入前置研究（公开脱敏版）

- 版本：1.0-public；实验日期：2026-12-18 UTC
- 状态：STAGE_CLOSED_WITH_RESIDUAL_UNCERTAINTIES
- 基线：DistillFlow 0.66.0，产品提交 eca4147052618cc6786e718a5e75dffb1a1f337b，复用076离线套件。
- 据回执：额外付费API 0、Owner实机0、未改变V1调度。非产品验收、非实施授权。
- 脱敏：不公开测试站地址、任务ID、回执摘要、精确服务端时间、截图及原始日志；原始对话及本地报告保留。公开版是事实摘要，不能独立重算回执。

## 实验台账

|节点|结果|证据及限制|
|---|---|---|
|P0|COMPLETE|复用CAR合成站及三个工具|
|P1-A|PASS|普通Chat发现3/3工具，未调用|
|P1-B|PASS|三次调用、三项测试、一次回执|
|P1-C|PASS_READBACK|浏览器回读一致，服务端哈希校验通过，未独立重算|
|P2-A|PASS|主Dot发现3/3工具|
|P2-B|PASS_READBACK|三次调用、三项测试、一次回执，浏览器一致|
|P3-A|PARTIAL_ATTRIBUTION_UNVERIFIED|原生子代理创建与完成报告，新回执一致，逐次调用主体未核实|
|P3-B|PARALLEL_DISPATCH_CONFIRMED_CALLER_ATTRIBUTION_UNVERIFIED|两席调度与完成、两份回执一致；工具并发未观察到|
|P4-A|PASS_WITH_RAW_OUTPUT_CAPTURE_LIMIT|主Dot Debian非root实际重建、安装、doctor退出0，INSTALLED_SOURCE_CONSISTENT；原始输出截断|
|P4-B|BLOCKED_BEFORE_DOCTOR|子代理报告资产不可见、临时目录只读；未安装或运行doctor|
|P4-C|BLOCKED|同字节重建安装；592字节输入，task-intent-prepare退出2，HOLD/TASK_INTENT_UNAVAILABLE；无有效上下文输出|
|P4-C2|STATIC_DIAGNOSIS_COMPLETE|路径拒绝条件与公开输入接口静态诊断|
|P4-F|STATIC_REVIEW_COMPLETE|显式委派、粗粒度历史继承控制；透明替换与精确计量UNKNOWN|

13个台账节点，含P0和P1-C；P4-D/E及P5未执行。累计5个合成任务、报告调用15/15、测试15/15、浏览器回读5/5。固定求和样例：[1,2,3,4]→10；[-3,0,5]→2；[]→0。服务端校验不等于独立摘要重算或调用者认证。P3-B报告执行窗口重叠888ms，工具调用间隔367ms，不能断言强制串行或真实工具并发。

## 产品兼容性与平台边界

P4-A未借用Actions/Codex/Work/子代理；doctor原文截断，内部断言支持结果。P4-B仅证明当次环境阻塞，不证明所有子代理不能运行。P4-C诊断输出不是压缩产物，不计算压缩率。P4-C2报告指出现有产品路径信任边界与当次云端目录布局不兼容，未通过单变量对照确认唯一根因。公开Linux入口依赖固定文件及摘要，未发现已发布直接结构化上下文输入接口。不得削弱产品保护或绕过平台权限。

P4-F静态调查：主Dot可指定任务和获准资料、选择不继承父历史；未见逐消息选择。空白子代理不等于无平台基础上下文；文件引用不证明实际读取。Library、Git/AEM可显式跨任务复用，不证明自动注入或共享文件系统。最终模型输入、透明替换、自定义压缩器、底层记忆注入、精确分席Token均UNKNOWN。Codex hooks及Responses API能力不得外推至Dot；付费API不纳入当前资源方案。

## 候选架构

主Dot选择获准上下文→DistillFlow处理→显式委派（按需关闭父历史继承）→子代理消费；子代理及普通Chat按需调用受支持工具。优先复用CAR任务绑定、授权及回执模式，AEM版本导航、登记与回读，W06解析、摘要、角色隔离及UNSENT输出。合成站不是产品后端，现有适配器不是已验证在线通道。

最小新增候选：版本化、只读、有界UTF-8/结构化输入契约，明确摘要、授权、版本、调用归属（不能认证则UNKNOWN）、稳定错误及结果。执行端部署、资产交付及MCP到产品连接尚未确定；不承诺永久免费托管。摘要不是身份或授权凭证。

## 后续验证（未授权）

1. V1验收后对照固定输入的CLI与候选接入端语义、摘要、拒绝及只读边界。
2. 主Dot和独立子代理实测真实产品调用及回读，保留主体归属限制。
3. P4-D：项目隔离、公共资产复用、版本及撤销。
4. P4-E：匹配任务比较原始委派、显式增强、主动增强及组合增强；测质量、遗漏、返工、耗时、人工、工具及计算全成本。可见字节和估算Token单列，不冒充平台计量；保留完整上下文对照和失败回退。
5. P5：另获授权后验证本地Windows接入，不替代必要原机验收。

透明控制和精确计量独立研究，不阻塞最小显式增强。真实产品MCP、长期稳定性、部署成本、实际认知增益仍未关闭。报告为对话记录汇编，未重新执行实验或独立复核全部源码及官方文档。

## 战略关联

[灵感库](../inspiration-vault/DF-INSPIRATION-VAULT.md)：043 V1.5（核心前置研究）、044 CLCM（复用与复杂度）、042 ACPN（委派调度）、037 SBEA（自举）、024 CCDI（压缩边界）、025 EAA（显式选择）、005 TPTI（工具接入）。[R5战略总图](../STRATEGY-ATLAS-R5.md)及[ L2基础架构](../active/DF-VISION-R5-L2-FOUNDATION.md)关联CAR/AEM复用，不提前建设完整L2。

官方对照（P4-F提供，未独立复核）：[Dot上下文](https://learn.chatgpt.com/docs/dots/tasks-and-memory#context-and-memory)、[Library](https://help.openai.com/en/articles/20001052-using-library-to-manage-files-in-chatgpt)、[Codex hooks](https://learn.chatgpt.com/docs/hooks#premodelrequest-and-postmodelrequest)、[Responses compaction](https://developers.openai.com/api/docs/guides/compaction)、[Token计量](https://developers.openai.com/api/docs/guides/token-counting)。

不新增V1门槛，不改变PRD、安全边界或自主调度，不自动启动V1.5。
