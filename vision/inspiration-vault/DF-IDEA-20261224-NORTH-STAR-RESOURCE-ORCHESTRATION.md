# 2026-12-24 专题灵感：北辰的开放能力组合与资源受限智能工程网络

状态：capture_only / deferred / NOT_RUN。来源：2026-12-24 Owner 与 Chat 当日讨论的可见上下文及前段讨论摘要。此为专题整理而非逐字聊天记录。Owner 授权归档，待额度恢复、Dot 完成工作环境及 Harness 配置后，再单独整理本日灵感并共同探讨是否成为北辰未来方向。不得自动转为 PRD、任务、架构决议、预算或实施授权。旧 DistillFlow 产品路线不复活；北辰由 Dot 自主决定，唯一判断标准是对模型实际是否更好用。

## 1. 模型优先与弗兰肯斯坦路线
成熟开源优先，直接使用优于无必要集成；按需安装、调用、组合、引用 SDK、提取合法独立模块、轻量 MCP 封装、解耦/Fork，最后才必要原创。不要求统一 Harness，不以安装数量、原创比例或实验轮数评价。通过真实工程 dogfooding 发现摩擦，保留有效部分、淘汰负收益部分。Claude Code 核心专有，不拆取闭源核心；可经授权调用、使用独立许可组件或依据公开设计独立实现。开源模块仍需审查许可证、依赖耦合、安全及维护成本。候选统一沙箱项目 https://github.com/boldblackai/harness 。不预设可直接移植宿主内部上下文、系统提示词、运行循环。

## 2. 环境、接续与外部资源
持久化环境、MCP 能力扩展与 MCP Events 可并行配置；Harness 下载可提前，人工提供登录、绑定和资源授权。成熟工具部署不等于从零研发；以真实可用检查为准，不承诺具体工期。复用已验证的窄范围 Railway MCP tunnel 与独立 server 接入经验，按需本地/云端执行；原机、Google Cloud、AWS、Railway、GitHub、Drive 为候选资源，具体权益、余额、授权与成本另核实。自主接续由既有工作方法、外部持久状态和 MCP Events 互补；外部任务无需 Dot 在线等待。事件投递、原有会话恢复、额度耗尽行为分别验证，不绕过平台限制。官方线索 https://developers.openai.com/plugins/build/mcp-events ；https://github.com/Ashveil1/dot-mcp 。异步任务由程序维护状态、依赖、结果和决策队列；Dot 保留方向、创造、判断和验收。外部接续不等于控制内部运行循环或永久维持同一会话。

## 3. 分层异构智能工程网络
Owner 原始构想：Dot 为总管/Project Owner；可调配约六个直属高能力代理承担困难工程、拆解、集成和审查；基层免费/低价模型承担边界清晰的简单代码、测试、转换、信息处理；确定性程序负责无需智能的计算、调度、验证。六个角色与层数仅示例，不固定编制。人类为发起者、资源支持与实际账户授权者。所有层级按任务获得 Harness、MCP、Skills、计算与专业工具；免费模型不必配重量级框架，不支持原生工具调用时可经结构化输出和受控执行反馈增强。共享基础设施不等于共享权限或全部上下文。独立代理默认不需相互通信，盲评和独立审查主动隔离；只并行可独立的任务，接口依赖明确。高能力代理处理难题而非重写全部基层成果。程序先验证，限次修复，必要时升级；关键资金计算、安全、架构需适当独立审查。任务提交、查询、取回、取消、重试为候选最小接口。当前资源不足以长期调动大量顶级代理，不追求复杂智能社会；70项并行工作不等于70个高价模型。未来可扩展但不预支资源。

## 4. 免费及低价智能资源
候选 OpenRouter（https://openrouter.ai/docs/api_reference/limits ）、Groq（https://console.groq.com/ ）、Google AI Studio（https://aistudio.google.com/rate-limit ）、Cloudflare Workers AI（https://developers.cloudflare.com/workers-ai/ ）、Mistral、Cohere、NVIDIA NIM、Cerebras、Ollama/llama.cpp。第三方免费资源目录 https://github.com/mnfst/awesome-free-llm-apis 。此前对话引用 OpenRouter 免费请求政策、Groq、Cloudflare 等公开资料，均需重新核对当前官方规则及实际账户权益；免费不等于无限、可商用、可处理私有数据或可自动化。Google AI Plus 与 Developer API 权益分离；云赠金不等于模型额度。账户截图观察到 Gemma、Flash Lite、Decision、Embedding、Antigravity 等免费层候选，其中部分显示较高 RPD；不公开账户截图、项目名、精确个人配额、凭证或支付资料。逐模型显示额度的算术和不等于实际可用总额度；共享限制、模型可调用性、输入 TPM、输出速度、并发、失败重试、数据政策均未实测。Decision/Live/Embedding/Antigravity 不等同通用文本推理。禁止默认付费回退、越权、规避配额；按免费白名单、预算、限速、任务复杂度、实测质量路由。订阅登录不等于 API 权益，多 Harness 不会凭空增加同账户额度。

## 5. 开源资源索引（候选，非完整审计）
通用工程： [Codex](https://github.com/openai/codex)、[Pi](https://github.com/earendil-works/pi)、[OpenCode](https://github.com/anomalyco/opencode)、[OpenHands](https://github.com/OpenHands/OpenHands)、[Goose](https://github.com/block/goose)、[Aider](https://github.com/Aider-AI/aider)、[Gemini CLI](https://github.com/google-gemini/gemini-cli)、Claude Code（专有）。
代理： [Deep Agents](https://github.com/langchain-ai/deepagents)、[LangGraph](https://github.com/langchain-ai/langgraph)、[Agents SDK](https://github.com/openai/openai-agents-python)、[OpenClaw](https://github.com/openclaw/openclaw)、[Hermes](https://github.com/NousResearch/hermes-agent)、[CrewAI](https://github.com/crewAIInc/crewAI)、[AG2](https://github.com/ag2ai/ag2)、[Pydantic AI](https://github.com/pydantic/pydantic-ai)、[Microsoft Agent Framework](https://github.com/microsoft/agent-framework)、AutoGen（维护状态复核）。
调度：Temporal、Prefect、Dagster、Kestra、Ray、Celery、Dask；工具：FastMCP、MCP Python SDK、Docker MCP Gateway、Playwright MCP、Browser Use、Stagehand、Open Interpreter、[LiteLLM](https://github.com/BerriAI/litellm)；记忆：Mem0、Letta、Graphiti、LlamaIndex、LightRAG、Qdrant、LLMLingua；科研：DSPy、Inspect AI、Promptfoo、DeepEval、Langfuse、MLflow、Optuna、PySR、Z3、Lean 4。
重点上层编排候选：
- [Paperclip](https://github.com/paperclipai/paperclip)：组织、任务、预算、适配器。
- [MOCO](https://github.com/moco-ai/moco)：多级委派。
- [Fractal](https://github.com/plasma-ai/fractal)：递归工程代理、隔离工作区。
- [Stoneforge](https://github.com/stoneforge-ai/stoneforge)：Director/Worker/Steward、并行开发与集成，早期项目。
- [AgentForge](https://github.com/sekacorn/AgentForge)：成本分层候选。
- OpenHands Agent Canvas：多 Harness 统一运行候选；旧 CLI 维护状态需核实。
- [ACP](https://agentclientprotocol.com/protocol/v1/overview)：外部程序控制兼容代理的候选协议；MCP 负责工具接入，MCP Events 负责事件通知候选。三者不等价。
- 社区线索：https://www.reddit.com/r/ClaudeAI/comments/1rl11b4/i_built_an_opensource_orchestrator_for_running/ ；https://www.reddit.com/r/openrouter/comments/1wvr9mf/one_openrouter_key_four_models_one_decision_model/ ；https://github.com/SeeRay11/OpenFlow 。目录 https://github.com/ShakeLv/oar-awesome-agent-orchestrators ；https://github.com/gileshall/bradAGI-awesome-cli-coding-agents 。
以上为当日对话报告的公开文档与社区线索，未在归档时重新逐项核验；不把 README 功能声明、作者自述、链接或兼容性推断当成独立实验证据。尤其需核查项目存在性、维护、许可证、实际接口、认证、免费额度与 Dot 兼容性。不得把支持 OpenAI API 等同于支持 Plus 或 Dot。优先直接复用，不要求全部安装。

## 6. 原始灵感关联与研究边界
关联 HAIE、IDR、FGAO、PCS、UGCD、AIF、CNIA、FGDAE、SBEA、ACPN、CLCM、DTCO、AMCIA、TPTI、EAA、DHE 等；不自动迁移旧 PRD。无预学习跨模型语义传递（SDST 候选）：自描述原文、实体关系、约束、反例、不确定性与可执行验证；任务相对等价不证明普遍无损，不假定闭源隐藏状态可访问。认知负载外部化：程序管理复杂性，模型解决复杂性；异步认知编排为候选研究名称而非已证明新理论。DF-FR V0.9 可作为真实使用场景，沿既有成果接续，不重做；仅虚拟科研、无真实交易，具体 PRD 需重新读取。现有 FR033/035 为有界合成证据，不证明真实市场收益或新架构加速。

## 7. 后续讨论入口
等待 Dot 完成环境、Harness 配置及额度恢复；届时只整理本日专题，与 Dot 共同讨论是否成为北辰未来方向。候选验证：一个真实可拆分任务，对照单 Dot/现有工作流与分层执行，比较有效产出、正确性、总时间、模型额度、费用、返工、人工介入、维护负担；验证异步提交、独立权限、免费路由、失败升级、成果集成与事件接续。无固定轮次、无预设成功倍数、无必须实施的框架。允许否证、放弃或直接采用成熟工具。唯一标准：对模型实际是否更好用。

state: captured
disposition: deferred / dormant / NOT_RUN
owner_decision: 仅归档；待额度恢复且 Dot 环境配置完成后共同探讨；不启动研究、部署、付费、发布或修改北辰路线。
