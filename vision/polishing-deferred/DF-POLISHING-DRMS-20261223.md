# 打磨期候选 07：Dot 动态资源管理与调度（DRMS）
状态：DEFERRED / NOT_RUN / NON_BINDING
Owner 授权独立归档。继承同目录 DF-POLISHING-CANDIDATES-20261223.md 的隔离原则：不修改现行 PRD、工作流、治理、索引或提示词，不主动通知 Dot，不影响当前选题；初号机完成后由 Dot 自主评估采纳、合并、延期或拒绝。编号不是优先级。

## 目标
Dot 保持唯一研发管理者，在 Owner 目标、预算和授权范围内，通过辅助系统管理其六个原生子代理、外部模型 API、程序、工具、Codex、Work。程序负责资源画像、任务依赖、分配建议、异步队列、状态/结果汇集、预算约束、异常与恢复；Dot 保留战略、分配、调整与监督决策。统一管理不强求统一调用：平台原生资源由 Dot 原生调用，外部资源通过合法授权接口调度。与候选06程序化选题及技术评估互补。

## 优先继承路线（非选型）
现有自主接续、全线并行、独立冷评、提示词生成/修订、全局方向校准、证据归档；LangGraph/SQLite 检查点、Inspect AI、AEM/Git、MCP/Skills。将研发轮次演化为管理周期：读取资源/任务状态，处理已完成、空闲、异常、依赖解除等事项，按需派发，不强制等待全部任务结束，保留独立验收和授权。程序可在具备独立后台宿主时跨周期执行。
3A：利用现有自主接续周期性管理资源；3B：外部任务异步执行与动态补位；3C：外部事件直接触发个人 Dot。3C 不作为前两者前置条件。不得假设个人 Dot 有公开唤醒 API、精确席位控制或实时额度接口；原生子代理跨周期存活、Work/Codex 状态查询、订阅权益与持续接续均需实测。不得绕过平台限制或扩大授权。

## 成熟技术候选与研究线索
Temporal（持久化任务、事件、队列、恢复）、LangGraph（已有状态恢复基础）、LiteLLM（外部 API 网关、路由及预算）、OpenAI Agents API（独立计费的代理编排）、Workspace Agents API Trigger（不能推定个人 Dot 同样支持）、MCP（管理接口）。优先判断已有实现是否足够，不默认安装全部组件。Temporal 与 LangGraph 集成、许可证、安全、部署维护成本及具体平台权限须重新核验；此前聊天中的官方支持描述未在本次归档独立核验，不视为验收证据。
参考入口：https://help.openai.com/en/articles/20001530-getting-started-with-your-dot ; https://docs.temporal.io/ai ; https://docs.litellm.ai/docs/routing ; https://developers.openai.com/api/docs/guides/agents-api/overview ; https://developers.openai.com/cookbook/examples/chatgpt/workspace_agents/workspace-agents-api-trigger

## 已有证据与验证建议
015 固定回执 https://github.com/eleancorleone-png/DistillFlow/blob/19fa9afc749c143c606632b964457d5ac22f8d5f/research/full-capability-composition/DF-COMB-015-receipt.json 证明限定跨进程接续，不证明通用调度。016 https://github.com/eleancorleone-png/DistillFlow/blob/89c1d02578a5fdcf3f3978c96d1424abb6da1e70/research/full-capability-composition/DF-COMB-016-receipt.json 证明限定资产复用与能力视图修复。现有自主接续是候选继承基础，不保证无限运行。
未来按真实需求对照现有工作流：合格产出、资源利用、全成本、等待、重复派发、恢复、人工干预、独立评估、维护开销；验证任务身份/权限、预算硬约束、停止取消、未知状态对账及外部副作用幂等。不可获取的资源额度标 UNKNOWN，不按零或无限处理。无新增付费授权，无实际安装或运行，无 G2 或整体能力验收声明。
