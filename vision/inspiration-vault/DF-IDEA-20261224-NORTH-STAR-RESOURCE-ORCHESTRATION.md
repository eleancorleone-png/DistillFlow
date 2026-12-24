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


## 8. 2026-12-24 后续讨论合并补充：低成本智能生产与跨媒介价值转化

本节为原有专题的增量，不另立重复灵感。直接关联原始库 037 SBEA、038 IDR、039 FOVC、040 LFAC 及 LCC、041 MNMP 及 MNCC、042 ACPN、011 非参数化增强、044 CLCM、20261222-002 MIGT、20261223-001 HAIE。原条目保留历史语境与未验证状态。

### 8.1 资源分层与可验证收敛
低成本模型不只是随机候选生成器：通过任务降阶、专业工具、结构化上下文、提示词、Skills、Harness、MCP、可执行反馈提高任务适配能力。基层生产、独立复审、反例发现、修订及方法提炼尽量由基层承担；程序负责调度、确定性检查、渲染与重复操作；高智能负责目标、创意、审美、复杂判断、突破及必要验收。不是固定组织编制。多候选生成、局部重组、有限重试与失败升级按净收益选择。独立同概率模型 1-(1-p)^n 仅示意；错误相关、验证器误判、候选拼接冲突、上下文及协调成本均可能使收益消失。不能保证零错漏。免费仍有额度、时间、算力、隐私和商用限制。

### 8.2 负知识、竞争与资源贡献
失败教科书优先采用可复现反例、去重、回归测试、静态规则及有适用域的 Skills；一次失败不证明路径不可行，自动剪枝须验证，避免误杀创新。竞争从独立候选、生产与证伪、红蓝方案比较开始；长期多阵营竞争演化仅远期假设，不提前建设战争或数字文明系统，不进行现实攻击。比较竞争与合作、单代理及简单采样的净收益。亲友或社区贡献闲置计算、工具、知识及合法智能资源须自愿、可撤回、符合服务商明确许可；不集中收集密钥，不以多账户或代理规避免费配额。当前不优先建设资源贡献网络。

### 8.3 文学生产：LFAC/LCC 的具体化
高智能或数据工具研究市场；低成本模型探索题材、大纲、人物候选，高智能选择整合世界观、剧情与人物；按章节、场景、对话、冲突等适当粒度生成多候选，独立复审、修订、组合及整体文风统一。程序维护人物状态、时间线、知识边界、伏笔、版本及可确定的错别字/格式/重复检查；语病、审美、叙事连贯性不能完全确定化。每日免费额度恢复与连载节奏结合，先建立合格库存，不保证额度独立或稳定；不追求低质批量发布。去除模板化表达是文学质量目标，不是规避 AI 检测或披露。方法、正反例、读者反馈形成可复用创作工艺。原始 LFAC 已包含该机制，不另造理论。

### 8.4 视觉生产：MNMP/MNCC 的具体化
Owner 澄清：不是要求免费文本模型原生生成图片/视频，而是给模型装上绘图的手，经 MCP、CLI、API、Harness 操作专业工具，主动构造可编辑资产。一个模型画一笔或做一帧只是极端粒度比喻，不是实施要求。优先共享角色、骨骼、场景、材质、动作、镜头、矢量路径等结构化资产；基层生成绘图/建模/动画指令与候选，程序渲染、插帧、合成、检查，高智能处理艺术方向及复杂一致性。独立逐帧绘图可能闪烁、漂移且开销高；按对象、图层、动作、镜头或关键帧拆分，优先复用成熟程序化组件。文本额度不等于视觉生成额度，渲染算力亦非零成本。候选 Blender Python、Inkscape/SVG、Krita、OpenToonz、Manim、Godot、GSAP、FFmpeg、Pillow/OpenCV；不要求全部接入，不排斥适合的混合生成。

### 8.5 公开研究及复用线索（待复核，不是北辰实测）
- 候选生成与验证：OpenEvolve https://github.com/algorithmicsuperintelligence/openevolve 、AlphaCodium https://arxiv.org/abs/2401.08500 、S* https://aclanthology.org/2025.findings-emnlp.865.pdf 、FunSearch/AlphaEvolve/CEGIS；反面线索 Inference Scaling fLaws、Variation in Verification、VerifierBench、Debate or Vote。需核对原文、实验范围与适用性；弱验证器和相关错误会使抽卡失效。
- 动画：MotionGraphicsBench https://motion-graphics-bench.github.io/ 、https://huggingface.co/datasets/figma-ai/motion-graphics-bench 。对话报告称19模型单次43.5%至32次77.8%，最弱五模型18%至55.4%，确定性验收与人工一致率93.3%；归档时未独立复核数字，不作为已验证事实。仅结构化动画，非电影级质量证明。SceneCraft https://proceedings.mlr.press/v235/hu24g.html 、https://github.com/ahujasid/mcp-for-blender 、https://github.com/remi-kailli/blender-procedural-animation-skill 为构造式生产候选；小模型 SVG 反馈/语法约束可能负收益，原文待定位。
- 文学：DOC https://arxiv.org/abs/2212.10077 、https://github.com/facebookresearch/doc-storygen-v2 ；StoryWriter https://github.com/THU-KEG/StoryWriter ；DOME https://arxiv.org/abs/2412.13575 。分层大纲、状态管理、冲突检测的候选证据，不证明中文长篇商业质量。
- 中文创作工具候选：https://github.com/tpos8/Ai-Novel-Workflow 、https://github.com/Huaji-Wang/novel-engine 、https://github.com/xzstar/novel-agent 、https://github.com/LizardLiang/noveler 、https://github.com/Xiaoyangy/novel-studio 、https://github.com/DuckTraDo/Novel 。归档未重新核实存在性、维护、许可证、功能或实际盈利，不承诺兼容；优先直接使用合适工具，不拼装全部项目。
- 商业渠道线索：番茄小说 https://fanqienovel.com/writer/zone/article/7639950766869839897 、Amazon KDP https://kdp.amazon.com/en_US/help/topic/G200635600 。签约门槛、AI生成内容许可/披露、版权、税务、收款及免费API商用权须投稿前重新核查；不以历史规则或示例版税作为收入预测。短故事、长篇连载、知识动画、原创IP跨媒介复用均为候选，未获真实收入证据。

### 8.6 可行性筛选与经济闭环
近期应用候选（非当前任务）：增强基层文本生产、多候选筛选、基层复审、反例复用；文学短篇或连载可作为低启动成本的商业验证，结构化矢量动画及固定角色程序动画为后续候选。先直接使用成熟工具，匹配任务与验收比较直接生成、增强生成、多候选及必要高智能参与；计入全成本、真实合格产出、人工分钟、返工、维护及审美盲评。真实读者反馈、合法发布及到账净收入才能支持商业扩张。经济自举：合规生产→真实净收入→经授权再投资→能力提升；不提前建虚拟公司，不假定盈利或指数增长。所有质量、吞吐、成本及收入模拟均非实测；不把此前建议的百分比、天数、代理数作为强制指标。

## 9. Owner 最新战略澄清（2026-12-24）
Owner 原话：“我们讨论回最初的最初，就是我们要先实现我们的distillflow北城。它是我们最大的工业母机，最大的生产力工具。” 结合现有项目名称，此处北城指 DistillFlow North Star · 北辰。
优先实现并完善北辰本身，使模型真实获得更好用的工作环境和生产力。文学、动画、视频、商业自举等是未来应用候选，不与当前母机建设争夺资源，不因今日讨论自动启动。与 MIGT 的高净增益阶段优先增强原则一致，但不设固定版本或商业转向门槛。Dot 自主决定实际技术、成熟工具复用与必要原创；不复活旧产品 PRD，不要求完整实现历史灵感，不以功能数量、代理规模、理论完整性为成功标准。唯一判断标准仍为对模型实际是否更好用。待环境与 Harness 工作完成、适当时机再共同研判应用方向。此次仅原始灵感库增量归档，不改北辰仓库、权限、预算、任务、发布或实施授权。

## 10. 原机优先与 MCP 外部能力：可行性研判补充
Owner 明确已有可在线 Windows 原机，优先作为主生产环境；云计算、外部存储仅按需补充、独立证据及备份，不重复建设。电费为实际运行成本；当前未发现必须新增采购，原机功耗、容量、长期隧道权益未核实。成熟本地持久化、进程管理、数据库、工具安装及备份技术支持原则可行性，不等于本机已验收。
MCP 外部能力：此前北辰 Railway 独立服务原生读取及隧道试验为有界实证；本轮讨论报告的外部线索包括 https://dev.to/apoorvdarshan/how-i-connected-a-chatgpt-dot-to-my-mac-with-mcp-2f1o 、https://cdevroe.com/2026/11/10/dots-custom-mcp/ 、https://github.com/Ashveil1/dot-mcp 、https://github.com/openai/tunnel-client 、https://developers.openai.com/api/docs/guides/secure-mcp-tunnels 、https://github.com/uezo/dots-bridge 。社区案例与官方文档线索本次归档未重新核实，不作为 Windows 原机完整控制的独立证据。外部程序可通过获准接口封装为 MCP，平台权限、工具发现、审批、异步事件及额度仍有限制。重复审批社区故障线索 openai/codex #70316、#70213、#70070、#70105、#49562，根因及修复状态未核实。原机优先使用受限账户、独立工作目录和安全隧道，不开放无限制权限。两方向判定为原则可行、具体原机端到端 NOT_RUN；不启动部署、不新增预算、不改变北辰任务。后续重点检查无人值守重启、登录会话与GUI、网络重连、凭证恢复、任务中断幂等、资源争用、备份恢复及平台接续边界。

## 11. 自主接续与授权可靠性研判（候选，NOT_RUN）
Owner 指出旧自主工作流在收敛期出现异常，北辰无固定 PRD、由 Dot 自主修改工作流，亦出现接续异常。目标是长时间有效自主推进而非永久在线；Owner 愿在异常时支援，不要求 Dot 为维持运行而制造任务。候选组合：Dot 自主工作流、原机持久状态、MCP Events、独立 Watchdog、有限重试与人工通知。区分主动休息、正常结束、等待任务/额度/授权与异常停滞；事件投递成功不等于实际接续，验证触发、上下文恢复、有效工作、失败发现与通知。外部线索 https://developers.openai.com/plugins/build/mcp-events 与 https://github.com/uezo/dots-bridge ，Plus 权益、隧道兼容、延迟、额度恢复、原会话接续未实测。社区报告及先前引用本次未重新核实。
授权：Owner 希望常规研发长期授权，避免守窗口；高风险或未知操作人工确认。候选为官方持久授权、真实 MCP annotations、细粒度接口、原机受限预授权任务、独立权限策略、手机通知。GitHub 会话级批准此类操作体验作为对照，CAR/North Star Pilot 可作为候选对照；自定义插件是否能获得同等原生按钮未证实，未发现公开按钮配置接口。Codex 审批配置不能假定适用于 Dot。参考 https://help.openai.com/en/articles/20001495-managing-app-permissions-in-chatgpt 、https://developers.openai.com/plugins/build/mcp-server 、https://developers.openai.com/plugins/build/plugins 。不自动代替平台强制人工审批，不伪造工具风险属性。成熟外部机制存在，平台原生审批异常尚无可靠彻底解决证据。未发现必须新增采购；未实施、未改变北辰工作流、未扩大授权或预算。由 Dot 自主选择是否采用。


## 12. 能力吸纳调查与候选筛选（2026-12-24，capture_only / NOT_RUN）
本阶段只研究 Dot 自身使用其他技术的功能，不以调用其他 LLM 代替 Dot；未来分层智能网络仍是独立远期灵感。直接使用、SDK/CLI/MCP 适配、合法模块提取、完整有效功能组合、公开源码分析、二次开发、必要独立原创均可选。若原功能依赖模型/宿主协同，允许整体迁移有效组合并尝试以 Dot 替代智能主体；若仍失效或收益不足，改进或淘汰，不要求通用移植。外部工具不能假定控制 Dot 原生推理循环、隐藏状态、缓存、内部上下文或 Hooks。
调查候选（当日对话报告的线索，本次归档未逐项重新联网核验，项目存在性、维护、许可证、数字及兼容性均须实际核查）：
- 工程工具分离：https://github.com/agynio/codex-tools-mcp 、https://github.com/hypnguyen1209/codex-free 、https://github.com/zjx20/codex-mcp-server 、https://github.com/xyTom/coding-tools-mcp 。候选补丁、进程、版本校验、回滚、计划、工具发现；不假定继承原 Harness 智能表现。
- 仓库理解：https://aider.chat/docs/repomap.html 、https://github.com/oraios/serena 、https://github.com/Tomatio13/repo-map-skill 、https://github.com/fkenmar/atlas 、https://github.com/yoavkozokabab-blip/atlas-repo 、https://github.com/raymondchins/agentmap 。Tree-sitter/LSP/图排序等独立能力；作者自报小样本对照不证明普遍增益。
- Harness/技能：https://pi-agent-docs.pages.dev/sdk 、https://github.com/langchain-ai/deepagents 、https://github.com/openhands/software-agent-sdk/ 、https://agentskills.io/home 、https://github.com/microsoft/skills 、https://github.com/K-Dense-AI/scientific-agent-skills 。技能知识与脚本可研究复用，宿主触发与权限不能自动迁移。
- 外部执行、异步与动态发现：https://github.com/BudEcosystem/taskgraph 、https://github.com/tommypj/mcp-job-queue 、https://github.com/uezo/dots-bridge 、https://github.com/docker/mcp-gateway 、https://blog.cloudflare.com/code-mode-mcp/ 、https://github.com/Open330/context-compress 。外部结果索引/检索可选，不强行优化 Dot 内部上下文；动态加载、Code Mode 等实验性功能可研究改进，不视为生产可靠性证明。
- 原始开发者经验线索：https://demianbrecht.com/posts/the-harness-within-the-harness/ 、https://demianbrecht.com/posts/dude-how-does-this-help-me/ 、https://www.reddit.com/r/ClaudeAI/comments/1s4s8fc 。调查应追踪 Issues、PR、失败案例、放弃原因、独立实现及真实对照，而非仅 README。后台任务持久不等于模型记住任务 ID；工具描述膨胀、宿主耦合、动态状态及命名冲突为待核实风险。此前对话中的具体性能数字、星数及社区引文未在归档时独立核验，不作为实证。
- 广义专业能力候选（远期按真实需求，不要求覆盖 V1—L4）：DVC/DataLad/RO-Crate/W3C PROV/RDFLib/Soufflé/NetworkX/OpenAlex；Z3/cvc5/OR-Tools/MiniZinc/SymPy/PySR/egg/Lean/Rocq/TLA+/Alloy/CVXPY/CasADi；Hypothesis/mutmut/CrossHair/CBMC/KLEE/Daikon/AFL++/Inspect AI/OpenTelemetry/ReproZip；DEAP/pyribs/pymoo/Optuna/Nevergrad/Mesa/GUDHI/OpenSpiel/SimPy；Jupyter/Papermill/MLflow/Snakemake/MADSci；Blender/FreeCAD/CadQuery/OpenUSD/OpenTimelineIO/FFmpeg/Manim/Godot/VTK/Typst/vectorbt/LEAN/OpenFOAM/FEniCSx/KiCad/ngspice/ROS2/MuJoCo。LLM 依赖的 OpenEvolve/ScienceEvolve 仅研究可独立机制，不默认调用其他模型。以上未逐项审计或部署。
筛选以能力为单位而非项目：独立有效则保留；需要适配或组合则评估；有价值但不成熟则可二次开发；依赖不可访问机制或净收益不足则暂缓/淘汰。不存在必须吸纳的名单。

## 13. 两轮反方审查及 Owner 逐条澄清
第一轮曾将通用数学化、自主科研、内部上下文优化等远期灵感与近期工程混同，导致难度高估。Owner 澄清：不强行优化 Dot 内部上下文；自动数学化、自主科研、持续自主增强均为非常后期的实验候选，不要求实现。近期目标为 Dot 使用现有 Harness、选择性吸纳、逐步改进和减少人工操作；不要求无人值守或永久会话。第二轮按此范围审查：
1. 主体平台依赖：当前只有 Dot，接受约束，后期再考虑其他主体；独立资产有助迁移，不提前建设通用架构。平台变更、额度、权限及生命周期仍不可控。
2. 技术提取可能保留功能却丢失价值：Owner 提出整体带入有效组合、尝试替换智能主体为 Dot；失效则改进或寻找其他技术。外部程序不能假定可主动控制 Dot 内部循环。可移植性是筛选条件而非必须攻克的通用问题。
3. Dogfooding 自我评价偏差：必须真实使用；以 Dot 原生及使用其他 Harness 的前期表现为基准，与北辰集成后对照。历史对照受任务、模型及上下文变化影响，关键场景可同期比较，不强制每次正式实验。轮次、字节、测试通过数不等于净生产力。
4. 复杂性：Owner 主张按需吸纳、冲突出现再解决。反方指出依赖升级、漏洞、接口及数据格式变化可使冲突复发。候选独立环境、容器、uv/venv、锁文件、版本回滚、CI 与局部维护；不要求预建复杂架构。
5. 维护：Owner 认为大量工作可交给程序。确定性健康检查、备份、重启、扫描、回归可自动化；常规修复由程序与 Dot 协作；重大行为变化、替换和风险判断仍需智能。候选 Renovate、Dependabot、OSV-Scanner、pytest、GitHub Actions、Restic；未新增部署。持续维护及上游变化可能吞噬收益。
6. 人工 Watchdog：Owner 明确愿意作为唯一人类发起者承担必要工作，常规自动 Watchdog 与人工询问、审批、资源支持互补。目标减少人工频率、耗时和技术复杂度，不消除人类。MCP Events 不完美不否定基础环境；仍须验证实际触发、接续和人工负担是否下降。
7. 原机安全：Owner 愿承担实验风险，提出先把候选能力放云端，云端检查和 Dot 使用验证通过后再部署原机。采用隔离试验、无生产凭证、确切版本、原机兼容性检查、基础权限隔离和回滚；云端通过不证明绝对安全或 Windows 兼容，不能忽略关联云账户及项目资产风险。现有云资源按需，非新增预算授权。
8. 经济合理性：Owner 明确不盲目收集好技术，先调查研判、低成本试用、有效保留、无效淘汰。收益包含新增可达能力而非仅时间；计入额度、返工、维护及人工操作。无法预先保证投资回收。
反方最强剩余假设：可被 Dot 有效吸纳且长期净收益为正的能力可能较少；北辰可能成为维护自身的系统而非真实生产工具。单项失败不否定整个选择性路线，但真实任务产出不改善、人工负担不下降或维护成本持续超过收益，可否定相应价值主张。直接成熟工具/简单脚本仍是合理竞争基线，但不能假定 Dot 已可直接使用。两轮仅逻辑与工程研判，未新增实测、未完整重审全部历史实验；主观难度不作为统计概率。

## 14. 自举式能力吸纳与 Harness 自然演化
Owner 要求不一次性集成全部能力，而是缓慢接入、逐步 dogfooding，避免越接越无法接。使用现有 Harness 建立经验及基准→调查有效机制→选择性吸纳→真实使用验证→改进缺陷→逐渐形成更适合 Dot 的 Harness→必要原创。各活动可交叉、回退、替换，不是固定阶段或 PRD。开源优先不等于拒绝自研，实验性不等于淘汰；例如 MCP 动态管理已有候选实验机制，可在其基础上研究工具注册表、状态持久化、命名空间、按需发现、版本与故障回退，具体平台可行性未验证。
已吸纳的代码分析、依赖分析、验证、维护自动化等能力可以帮助下一次吸纳；自举净收益为待验证假设，不承诺持续加速或指数增长。Dogfooding 是发现摩擦的方法，不是独立成功证明。复杂性、维护及评价偏差须保留反证；允许缩小、简化和直接使用成熟工具。无需覆盖全部 V1—L4，不预先设计最终 Harness。关联 SBEA/CLT/ACPN/CLCM/IDR/HAIE/MIGT，仅思想参考，不复活旧 PRD。

## 15. 本轮收敛与归档决定
2026-12-24 Owner 认为继续抽象反驳与调研的边际效益已低，授权总结并归档。近期工程判断：持久化、MCP、成熟技术选择性吸纳与渐进改进原则可行，多属成熟工程；具体原机、平台审批和 Events 仍有条件，复杂组件移植难度因组件而异。未发现必须先取得重大原创科学突破的近期门槛，不等于证明项目成功。剩余重点证据：外部能力可达性、移植后实际净收益、自主接续可靠性及长期维护/人工负担/生产力变化。待真实使用后再针对性研究，不继续空转。
状态 capture_only / deferred / NOT_RUN；此次只补充旧 DistillFlow vision-archive 专题灵感，保留此前原文及反方风险。不改变 North Star 仓库、任务、架构、权限、预算、发布或实施授权；不强制 Dot 阅读或执行，不转 PRD。唯一判断标准仍为对模型实际是否更好用。


## 16. 异构智能资源组织与动态智能升级（2026-12-24）
状态 capture_only / deferred / NOT_RUN。继基础环境与选择性能力吸纳讨论后，Owner 明确单个 Dot 不足以承担未来全部生产需求，提出程序、独立抽卡、分层管理相结合。此为未来资源组织研究，不改变当前能力吸纳阶段“不以其他 LLM 代替 Dot”的约束，不授权调用付费模型或新增资源。Dot 为关键决策主体；高阶智能可承担独立工作域；基层智能池承担适合的低成本任务；确定性程序负责依赖、预算、并发、状态、计算及可验证筛选。基层独立工作，不强制互相通信；按任务需要决定组织形式。
### 16.1 外部研究线索及反证
当日对话报告的文献与实现线索如下；本次归档未逐项重新联网核验，先前报告的具体数字、发布日期、成本和效果须回原文核查，不视为本项目实证。
- Large Language Monkeys https://arxiv.org/abs/2407.21787 ：多次采样提高正确候选覆盖率，oracle/pass@k 不等于实际选择器成功率。
- CodeMonkeys https://github.com/ScalingIntelligence/codemonkeys ：代码候选、测试驱动搜索、选择与组合；完整实验成本及实际验收边界须核实。
- Google Research https://research.google/blog/towards-a-science-of-scaling-agent-systems-when-and-why-agent-systems-work/ ：并行任务与强顺序任务的多智能体收益可能相反，协调开销和错误传播须计入。
- FrugalGPT https://arxiv.org/abs/2305.05176 、RouteLLM https://arxiv.org/abs/2406.18665 与 https://github.com/lm-sys/RouteLLM ：模型级联及路由的成本质量权衡。
- Adaptive test-time compute https://arxiv.org/abs/2408.03314 ：按难度分配推理预算，不能假定小模型在所有任务上可替代大模型。
- FunSearch https://deepmind.google/blog/funsearch-making-new-discoveries-in-mathematical-sciences-using-large-language-models/ 、AlphaEvolve https://deepmind.google/blog/alphaevolve-a-gemini-powered-coding-agent-for-designing-advanced-algorithms/ ：候选生成、程序评价、进化积累、异构模型分工；明确评价函数领域的成功不等于开放式通用能力。
- LLMCompiler https://github.com/SqueezeAILab/LLMCompiler ：计划与确定性依赖调度分离；Anthropic 多智能体 Research 工程经验作为并行研究及成本对照线索。
- OpenEvolve https://github.com/algorithmicsuperintelligence/openevolve 、DSPy https://github.com/stanfordnlp/dspy 、https://github.com/open-multi-agent/open-multi-agent ：候选进化、指标驱动优化、分层路由候选，未审计。
- Debate or Vote https://github.com/deeplearning-wisc/debate-or-vote 、Minority Sentinel https://arxiv.org/abs/2606.29270 、Why Do Multi-Agent LLM Systems Fail? https://arxiv.org/abs/2503.13657 ：辩论未必优于独立投票，多数可能错误，目标错位、验证及协调失败。后两项具体实验数字未重核。
- 社区反面经验线索：https://www.reddit.com/r/aiagents/comments/1rpq0cy/lessons_from_running_a_12_agent_coordination/ 、https://www.reddit.com/r/AI_Agents/comments/1t49k7p 、https://www.reddit.com/r/ArtificialInteligence/comments/1s5xekx 、https://www.reddit.com/r/ollama/comments/1ss19jx 。未经独立审计或本次重核，重点调查管理成本、状态丢失、竞争条件、过度分解、权限和回滚。
### 16.2 动态智能升级扩展为动态求解策略选择
初始候选：程序直接求解、基层单次、基层多候选、高阶分析、Dot 关键决策。智能资源分层不意味着任务必须逐级执行。执行前按任务类型、风险、历史表现、预算直接路由；验收失败可同级重试、换模型、补知识、调用专业工具、重新分解、跨级升级或停止。通过可靠验收即结束。程序维护经验表、任务状态、依赖、成本、耗时、重试、验收及高阶介入记录。初期规则与统计即可，后期可研究多臂老虎机、策略优化等；不要求先训练路由模型。独立验收优先于多数投票，开放式任务允许高阶或人工审查及 UNKNOWN。强顺序/强耦合任务可直接单主体处理。
相关线索：AutoMix https://www.cse.iitd.ac.in/~mausam/papers/neurips24.pdf 、UCCI https://arxiv.org/abs/2605.18796 、Is Escalation Worth It? https://arxiv.org/abs/2605.06350 、LiteLLM https://docs.litellm.ai/docs/proxy/auto_routing 。本次未重新核验论文及实现细节。候选 Temporal、Optuna、DSPy、RouteLLM、LLMCompiler、pytest、Z3 等，未部署。任务队列、预算、失败恢复、模型接入及规则路由属成熟工程类别；通用最优资源分配、未知难度预测、开放式评价仍是研究问题。主观成熟度不等于实测成功率。
### 16.3 简化经济模型与边界
若高阶直接成本 CH、基层单次 CL、抽卡 n 次、验证调度 CV、可靠验收比例 q，且未通过者升级成本等于 CH，则期望成本 n*CL+CV+(1-q)*CH，节省条件 n*CL+CV<q*CH。独立同概率 p 的 n 次采样至少一份正确概率 1-(1-p)^n；相关错误使独立假设失效。模型不含误验损失、维护、排队、返工、额度机会成本及不同质量价值，不能当作实测。免费资源只降低部分边际调用成本，仍需验证总净收益。对照高阶直接执行、程序直接执行、单次基层、固定抽卡、动态路由；按任务类别及真实质量、耗时、成本、人工介入衡量，不以模型数量或轮次为成果。
### 16.4 近期工程与远期研究明确分离
近期（基础环境及 Harness 可用后按真实需求逐步实施，非当前强制任务）：异构资源池；确定性程序优先；独立抽卡；可验证领域程序验收；分层智能管理；异步依赖、并行、持久状态及故障恢复；动态路由、重试、跳级、升级、停止；预算、额度及并发约束；历史能力表现记录；独立成果审查。先用成熟实现再吸纳改进，不追求通用最优。Dot 原生结果接收与自主接续仍有平台依赖，须实际验证。
远期（研究候选，非近期前置条件）：全局智能资源优化、未知任务难度预测、基层智能外部持续增强、自适应抽卡及探索策略、开放式成果评价、跨层语义保真、自主组织演化、自动数学化、自主科研、生产力持续自举。允许延后、缩小、替换、淘汰，不承诺全部实现。近期可积累证据以支持远期研究。
Owner 于本轮明确要求区分现在需要实现与未来需要实现并归档。此处“近期”是相对研究成熟度与需求的工程候选，不是要求 Dot 立即执行或新增 PRD；不改变 North Star 仓库、架构、权限、预算、发布或当前研发任务。无源码全面审计、复现、实际调用或 Dot 集成验证。唯一判断标准为对模型实际是否更好用。


## 17. 相对客观成果评价与筛选（ROES）及研究收敛
状态 capture_only / deferred / NOT_RUN。Owner 要求相对客观、较低误判率、保持效率与较高准确率，不追求绝对客观，评价不得反而成为主要耗时环节。统一评价接口、证据规范、误差管理，不强制统一评分标准。服务原生 Dot、Dot+既有 Harness、Dot+北辰、各层模型及程序成果的比较和筛选，并为动态调度提供经验数据。
### 17.1 外部研究与复用线索
当日讨论报告 Trust or Escalate https://arxiv.org/abs/2407.18370 、JEV-as-a-Judge https://arxiv.org/abs/2609.26550 、AutoMetrics https://auto-metrics.tech/ 、Inspect AI https://inspect.aisi.org.uk/ 、Promptfoo https://www.promptfoo.dev/docs/guides/llm-as-a-judge/ 、AlpacaEval https://github.com/tatsu-lab/alpaca_eval 、JudgeBench https://github.com/ScalerLab/JudgeBench 。另有 Arize 轻量裁判厂商报告、METR 2025 开发者随机对照研究线索。上述链接及此前报告数字本次未重新核验，不作为北辰实证。轻量评价、选择性升级、相对盲评、确定性断言、评价器校准已有研究或工程基础；复杂迷惑性错误及主观生产力偏差是反证。未审计、部署或复现。
### 17.2 Owner 修正：评价本身就是动态分配的任务
不另建评价智能组织。复用第16节统一动态求解策略、资源池、预算、异步调度与经验记录。生产与评价分别按复杂度、风险、可验证性分配，允许直接跳级；复杂开放式成果不应默认交给基层智能生成或评价。生产难度与评价难度不必相同，复杂数学证明可能可由程序验证，简单文章可能需要复杂事实核查。评价专业能力仅提供适用标准、判断依据、独立验证、误差校准、证据与低成本方法。PASS/FAIL/UNKNOWN；避免将模型自报置信度当作已校准概率。关注误放行、误淘汰、覆盖率、成本及耗时；按风险抽检、保留独立样本，防止评价器自证。日常生产筛选与阶段性 Harness 对照分开，后者按匹配任务比较质量、时间、成本、返工、人工介入，不要求每次完整对照。近期复用程序验证、轻量筛选、盲评、误差抽检及高阶疑难审查；通用开放式自动评价、最优评价标准、跨域迁移和自主增强属远期候选，不阻塞近期。评价体系自身必须接受净收益检验。
### 17.3 收敛与下一研究议题
Owner 明确本轮先归档，不再继续抽象讨论评价能力；认为平台约束不值得当前继续反复讨论，尤其担忧的是 OpenAI 放弃 Dot 的情形。此为研究优先级判断，不是平台稳定性保证，既有权限、额度、接续等实测边界仍保留。下一重点：净生产力，研究新增能力的实际收益是否超过集成、调度、评价、维护、返工及机会成本；具体机制待讨论，不预设结论或强制指标。仅归档，不改变北辰当前任务、架构、预算、权限或发布，不建立新 PRD。


## 18. 净生产力与复杂度代谢
状态 capture_only / deferred / NOT_RUN。Owner 修正：边际收益递减应触发删减、整合、替换、优化，而非因噎废食停止进步。区分能力规模、模型认知负担、维护复杂度；增加、减少、组合、替换均可能产生净收益。净收益须在可比质量、任务与资源边界下衡量，计入集成、运行、维护、调度、评价、返工和机会成本；时间、金钱、质量不可直接相加。简化回收模型为初始投入 I、周期收益 B、维护 M，若 B>M 则回收周期 I/(B-M)，不含风险、折现及探索价值。低频安全/恢复能力不得仅凭频率淘汰。渐进式替换、隔离试验、回归、回滚、按需加载；复用既有调度与评价，不另建庞大组织。防止自我优化吞噬外部生产。近期为冗余检测、模块化、替换、维护自动化及相对净收益评价；远期为自主复杂度代谢、协同发现、全局演化与持续复合增长，均未实证。
外部线索（此前讨论报告，本次未重新核验数字、源码或论文）：Google SRE Simplicity https://sre.google/workbook/simplicity/ 、Sensenmann https://testing.googleblog.com/2023/04/sensenmann-code-deletion-at-scale.html 、Toil Management、技术债务与持续重构研究（亦有重构缺陷风险反证）、Uber Piranha https://github.com/uber/piranha 、Vulture、deptry、Anthropic Advanced Tool Use https://www.anthropic.com/research/advanced-tool-use 、March 1991 exploration/exploitation、Strangler Fig https://martinfowler.com/bliki/StranglerFigApplication.html 、SPACE/DevEx、METR 2025及2026后续研究。概念增长曲线及回收模拟非实际数据；不预设无限增长。

## 19. TPTI 专项研究
原始灵感 DF-IDEA-20261218-005（已实际回读）：任务感知型工具主动注入与就绪管理，主调/副调类比，程序预测需求、主动递交最小必要指南、准备依赖和资源，保留模型拒绝与自主检索。区分指南供应、真实工具暴露、执行环境就绪；按当前阶段补充与撤回，不要求一次预测全任务。推荐不等于授权，不提前执行未经批准的有副作用操作。优先规则、任务属性、关键词、依赖和历史经验；复杂匹配复用动态调度，效果复用评价。工具库可增长而工作台保持精简，维护负担仍需代谢。
外部候选线索（此前报告，本次未重新核验）：OpenAI Agents SDK MCP filtering https://openai.github.io/openai-agents-python/mcp/ 、Tool Search https://developers.openai.com/api/docs/guides/tools-tool-search 、LangChain dynamic tools、MCP notifications/tools/list_changed、ChatGPT Use dynamic tools、DynMCP https://github.com/hugyu/dymcp 、FastMCP Gateway https://github.com/Ultrathink-Solutions/fastmcp-gateway 、Agent Skills、Kubernetes readiness/init containers、MCP Events、PASTE https://arxiv.org/abs/2603.18897 、TomasuLLM https://arxiv.org/abs/2609.38201 。反证线索 ToolRet https://aclanthology.org/2025.findings-acl.1258/ 、多工具检索完整性 https://arxiv.org/abs/2610.41905 。检索可能遗漏依赖，预测性执行属远期，非近期必要。协议与SDK支持不等于 Dot 原生热更新或内部状态可见；固定代理入口为候选降级路径。近期规则匹配、注册表、最小指南、依赖检查、按需加载、安全预取；远期长程预测、未知工具理解、最优组合、隔离预测执行。此前独立 Harness 90–95、Dot 80–85 为主观工程研判而非成功概率；无部署、复现、源码审计或净收益实测。

## 20. 研究盘点与下一议题
工具相关理论讨论暂收敛。工具使用经验资产化与既有 AEM、能力画像重合，不必另建系统。下一重点为工具组合与认知确定化：从已验证的重复工具序列提取稳定规律、参数化并封装为可复用程序，减少未来智能需求；关联 PCS、UGCD、SBEA。之后讨论生产力持续释放与再投资，关联 MIGT、问题驱动成长循环，动态权衡自我增强、外部任务、商业生产、优化与开放研究，不预设固定周期。Owner 同意先归档再详细讨论。本节及18–19仅捕获研究，不改变北辰任务、架构、权限、预算、发布，不建立新 PRD；NOT_RUN。


## 21. 工具组合与认知确定化专项研究
capture_only / deferred / NOT_RUN。将成功轨迹中的稳定操作、数据依赖、参数与规则提取为可复用技能、工作流、程序或求解器；保留必要智能判断与 UNKNOWN 回退，不强制逐级升级。关联 PCS/UGCD/IDR/SBEA，复用 TPTI、ROES、动态调度、CLCM；以未见任务、反例、独立验证、适用边界及净收益验收。简化成本模型：原单次 B，编译投入 I，程序成本 R，回退比例 p，则 N 次成本 I+N(R+pB)，回收条件 B>R+pB；未计维护、误判及风险。近期参数化脚本、复合工具、稳定规则、混合工作流与回退；远期通用归纳、自动数学化、跨域抽象及自主优化。此前90–95/100为主观近期工程研判，不是成功概率。
外部研究线索（此前讨论报告，本次未重新核验论文、数字或源码）：AWM https://proceedings.mlr.press/v267/wang25bx.html 、SkillWeaver https://arxiv.org/abs/2504.07079 、DreamCoder https://www.pldi21.org/poster_pldi.355.html 、Microsoft PROSE https://www.microsoft.com/en-us/research/project/prose-framework/ 、FlashScript https://arxiv.org/abs/2610.33876 、ReTrace https://arxiv.org/abs/2611.14492 、TraceCompiler https://arxiv.org/abs/2608.02680 、CUAWright Skill Factory https://github.com/microsoft/CUAWright/tree/main/extensions/skill-factory 、IBM AgenticHarvest https://github.com/IBM/agenticharvest 、AutoCompile https://github.com/mirkokiefer/autocompile 、Voyager https://github.com/MineDojo/Voyager 、PM4Py（许可证需核查）、Anthropic Code execution with MCP https://www.anthropic.com/research/code-execution-with-mcp 、Microsoft CodeAct、经典部分求值 https://raspi.itu.dk/people/sestoft/pebook/ 、SkillLearnBench https://github.com/cxcscmu/SkillLearnBench 。反证：轨迹不等于通用规则，未见分支、搜索空间、编译成本、递归偏移、开放任务泛化困难；局部成功不证明全局净收益。无源码审计、复现、部署或长期测量。Owner 要求先归档再对北辰整体进行尖锐客观反驳；不改变北辰任务、权限、预算、架构或发布。


## 22. 第三次整体反方审查、长期战略定位与外部智能增幅依据
capture_only / deferred / NOT_RUN。八项反方：原生平台替代、局部收益不等于整体收益、dogfooding 自我强化偏差、确定化转移维护成本、基础智能上限、无限自我建设、研究领先于实证、简单替代方案可能更优。Owner 反驳：更担忧前沿能力获取分层而非原生替代；模型能力优先、模型使用优先，北辰是外骨骼而非竞争者，模型越强越高兴；局部增幅即使不通用、不持续也值得优化探索；主动积累可掌握的生产资料，即使高阶科研失败也争取经济价值。行业资源集中是风险情景而非确定预测；近期模型开放及限制报道未在本次归档重新核验，不据此宣称全面禁止数学或确定未来趋势。战略选择权：原生能力改善则吸纳替换，开放模型进步则利用，保留合法可迁移工具、程序、知识与方法；不绕过平台安全或访问限制。
冻结权重外部增幅：区分基础模型内在智能与系统任务表现。研究线索（此前讨论，本次未重新核验或复现）：推理时计算扩展、Large Language Monkeys https://arxiv.org/abs/2407.21787 、FunSearch、Same Model Different Harness https://arxiv.org/abs/2608.26218 、Beyond the Model、PAL https://proceedings.mlr.press/v202/gao23f.html 、Reflexion https://proceedings.neurips.cc/paper/2023/hash/1b44b878bb782e6954cd888628510e90-Abstract-Conference.html 、Voyager https://github.com/MineDojo/Voyager 。局部任务表现增强有公开研究支持；不证明通用内在智能增强、无限持续增长、消除所有代差或 Dot 实际增幅。反证包括无可靠反馈的自我纠错退化、Harness 与模型不匹配、额外计算和维护成本。科研与商业循环：增强→外部真实生产→收益与经验→选择性再投资→有效成果资产化；商业收入未验证，不保证市场需求或利润。开源承诺与商业并存，母机优先但不要求完美才生产。保留第三轮反方及 Owner 回应，不修改北辰 README、PRD、任务、架构、权限、预算或发布。


## 23. 商业变现与资源再投资（MIGT/FOVC）
capture_only / deferred / NOT_RUN。延续开源母机与商业产出分离；不必等待母机完美才开展低成本市场试验。候选 COS（Commercial Opportunity Screening）：公开商业情报→资本、合规、渠道、支付、能力硬筛→单位经济性与反方审查→小规模真实付费试验→扩大或停止。候选领域专业自动化、软件、商业情报、文学/IP、跨媒体；Owner 优先考虑 DF-FR 与小说文本，因低成本、高产出、迭代快、本人可直接提供读者反馈。DF-FR 合成实验不证明实盘收益。市场线索：RevenueCat https://www.revenuecat.com/state-of-subscription-apps/ 、Plausible、Blender、Godot、Upwork、Authors Guild、KDP、YouTube、Steam、Gumroad；此前讨论的数字和平台规则本次未重新核验，不作为盈利预测。收入、市场资产与认知资产分别记录；实际回款、获客、留存、平台合规、人工和固定成本均须验证。商业议题暂收束，Owner 已有初步想法。

## 24. RFCA 读者反馈认知资产化与文学迁移
Owner 提议从合法可访问的公开小说评论中提取真实正负反馈，重视具体负面经验，过滤低信息、重复及疑似营销内容，不假定负评必真或正评必假。RFCA（Reader Feedback Cognitive Assetization，候选名称）：来源与信息提纯→细粒度评价对象/语义聚类→机制假设→正负对照及反例→独立验证→可复用概念、方法、教材→未见作品迁移。适用于文学、软件、游戏、商品、影视等；已有评论分析商业品类不证明本方案盈利。尊重平台条款、版权与隐私，不绕付费墙，不批量复制受保护内容。
Owner 强调文学存在潜在跨语言底层共性，市场与文化偏好有别；保留概念化观点、经验与具体教材。候选四层：共享叙事认知、文学方法、文化/市场参数、具体案例；贯穿来源、适用条件、反例、验证状态。比较案例而非仅堆积案例；TPTI 按需供给，避免过度约束。候选对照：原生、仅原则、仅案例、原则+案例、对照教材+动态供给、随机教材、模型自行生成知识；同基础模型、可比预算、未见题材及语言、匿名真人评价，测质量、多样性、成本、人工修订量。
此前联网讨论的研究线索（本次归档未重新核验原文或复现）：Impact & Fiction、Modelling Social Readers、Assessing the Impact of Reading in Online Book Reviews、Mining Goodreads；AppFollow、Enterpret、Chattermill；PyABSA https://github.com/yangheng95/PyABSA 、SetFit、Sentence Transformers、BERTopic、spaCy；The Narrative Arc、小说六类情感轨迹、跨语言叙事原创性与沉浸研究；Gick/Holyoak 1983 Schema Induction and Analogical Transfer、Gentner 2003 Analogical Encoding；LEAP、ExpeL https://arxiv.org/abs/2308.10144 、Thought Propagation、Analogical Prompting、Re3、DOC、Reflexion；反方线索包括规则与案例不一定叠加增益、随机案例可能有效、Help Me Write a Story、LitBench、The Reader is the Metric、Style over Story。保留研究方向而不将未复核数字当成已验证结果。部分叙事共性不等于普遍审美规律；评论是研究线索而非因果证明；冻结权重外部文学增强、跨作品/跨语言迁移及中文适配均 NOT_RUN。

## 25. 文学工程、双阶段抽卡与工业母机
Owner 主张先稳定产出中等至中上质量产品，再由市场选择超额收益作品。DSVS（Dual-stage Sampling and Value Selection，候选名称）：内部低成本候选采样、独立质量筛选与修订→合规发行→真实市场选择→收益与反馈→生产能力改进。质量与市场回报不同；不保证盈利，不以低质批量投放代替原创价值；独立同概率抽样公式仅为示意，市场事件存在相关性。关注单位合格产出成本、合格率、质量下限、周期、净回款、人工和获客成本。
Owner 将软件工程迁移至小说：市场需求对应 PRD，世界观对应架构，人物/规则对应契约，分卷章节对应模块，正文对应实现，局部/跨章/回归检查对应测试，独立审稿对应 review。先在创意、大纲、场景等低成本层探索，再选择性生产，不必整部百万字反复生成。免费或低价模型在合法额度内承担可胜任的基层候选生成，程序调度与检查，动态升级处理异常。百万字成本此前仅为假设 Token 模拟，不是实际报价或生产测量。
Owner 修正：文风可前置为短提示词或 Style Skill，随任务提供人物状态、世界规则、叙事视角与局部契约，减少事后旗舰模型统合；不默认全文重写。短提示词跨模型一致性、跨章情绪衔接、实际候选质量仍待验证。复用 RFCA/LCC/LFAC、PCS、TPTI、ROES、ACPN、IDR、FGAO、CNIA、FOVC、SBEA 等已有思想，不强制新系统。
Owner 再次明确北辰工业母机定位：抽卡快、顺手、出货率高；对应吞吐、生产摩擦、合格率、单位合格成本及经验复用。产出可形成产品、认知、生产与经济资产；复利是待证假设，不保证能力叠加收益。商业讨论暂告一段落，后续回到非变现技术难题。以上仅追加历史灵感归档，capture_only / deferred / NOT_RUN；无新增北辰任务、PRD、架构、权限、预算、发布或部署。


## 26. 跨模型认知传递：现有能力吸纳与动态表达
capture_only / deferred / NOT_RUN。Owner 要求大范围审查开源及论文，优先无需修改基础权重、无需访问闭源模型内部状态的方案。研究线索：LLMLingua https://github.com/microsoft/LLMLingua 、DSPy https://github.com/stanfordnlp/dspy 、PromptBridge https://arxiv.org/abs/2512.01420 、ACE https://arxiv.org/abs/2510.04618 、ExpeL https://arxiv.org/abs/2308.10144 、Agent Workflow Memory、MemSkill https://github.com/ViktorAxelsen/MemSkill 、Transfer-Prompting、Agent Skills for Context Engineering。通信层 A2A https://github.com/a2aproject/A2A 、ADOL Internet-Draft；机器原生语言、精简自然语言、JSON、固定动词协议作为候选比较对象。潜空间长期线索 C2C https://github.com/thu-nics/C2C 、KV Cache Alignment、XKV、Universal Context-Reuse Layer、ExpWeaver；可能要求内部状态访问及适配器训练，冻结基础权重不等于零训练。通信成功不等于理解成功，压缩后答对不等于无损。
候选动态认知表达选择：共享原始认知资产及证据，依据任务、接收模型、风险、成本选择精简自然语言、结构化字段、Skill、程序/公式、正负案例或原文入口；按需模型适配，不为每个模型重复建设知识库。ACE 的简洁偏差与上下文坍缩线索支持增量更新、版本及原始证据保留。可直接调用已验证能力时，不必传递全部认知。上述论文与项目来自此前讨论的公开检索线索，本次归档未重新核验原文、数字、源码、许可证或可用性，不将报告收益当作北辰实测。

## 27. 认知充分性、保真度与自动验证
Owner 提醒此前已有自动验证归档；优先复用 CIR、AMCIA-E17/E18、ACS、FGAO、ROES、P079/P082、DF-DRIVE-CHAT-003 等历史研究线索。此前对话提及 E18 243 状态/43 决策错误、P079 27/27 指定事实覆盖及 4092→3386 B、P082 新 Agent 读取交接包；本次未重新核对原始回执，不升级证据等级。
五层验证：数据守恒、约束守恒、决策守恒、操作守恒、未见任务认知迁移。研究线索：KEEP-Bench https://arxiv.org/abs/2610.26827 、Information Preservation https://aclanthology.org/2025.findings-emnlp.949/ 、ASP、AlignScore https://github.com/yuh-zha/AlignScore 、QAFactEval https://aclanthology.org/2022.naacl-main.187/ 、Sufficient Context https://arxiv.org/abs/2411.06037 、Dynamic Context Cutoff、FActScore、SAFE；统计语义评价不等于证明，部分方法需额外模型或内部状态。双向核验必要事实与约束，区分信息不足、接收能力不足、偶然答对及真实执行成功。
成熟候选工具 Z3 https://github.com/Z3Prover/z3 、Hypothesis https://github.com/HypothesisWorks/hypothesis 、CheckList https://github.com/marcotcr/checklist ；SAT/SMT、集合覆盖、整数规划、属性测试、蜕变测试。形式化 A/B 等价可检验 A∧¬B 与 B∧¬A 均 UNSAT，保证仅限正确形式化的范围。最小充分信息集合 S：min C(S)，满足所有指定 q∈Q 的 V(S,q)=1；有限 Q 不证明开放任务通用无损。借鉴 CEGAR 反例引导抽象精化：候选认知包→验证→反例定位→局部补充→再验证；原方法的数学保证不能直接移植到自然语言。保留 UNKNOWN、原文回退、有限重试、必要时模型升级；避免把接收模型能力不足误判为缺信息。综合成本含传递、验证、修复、延迟与错误损失。
Owner 判断该方向已有较高技术成熟度，暂收束专项讨论。成熟的是确定性验证与若干基础组件，而非通用认知充分性、跨模型迁移或严格语义无损。未复现、未集成、未测北辰净收益；此前公开检索的论文数字本次不重新确认。仅历史灵感归档，capture_only / deferred / NOT_RUN，不新增北辰任务、PRD、架构、权限、预算或发布。
