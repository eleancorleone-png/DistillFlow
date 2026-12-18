# DF-V15 E01-R2 — minimal sufficient context

Exploratory single sample per arm. A=one full history, B=two natural language summary, C=three structured state. Same task, pre-registered six dimensions. Actual cross-chat submissions and blind score, locked before reveal. Independent weighted arithmetic recomputed in JavaScript from raw scores. Input lengths are not tokens; no inference latency or actual token telemetry. Model/context independence unverified; A answer cites historical numbered entries, potentially revealing input format. Compression authored by controller, cost unmeasured; representation and compression confounded. All chose T3. No causal or statistical generalization. No additional Dot or paid API used in controller workflow. Public sanitized record excludes live experiment identifier and credentials; includes exact inputs, answers, rubric, blind score and mapping. Server hashes stable, not independently recomputed here.

## Recomputed statistics
```json
[
  {
    "seat": "one",
    "input_utf16": 663,
    "input_utf8": 1671,
    "output_utf8": 1595,
    "raw": [
      10,
      10,
      10,
      10,
      10,
      10
    ],
    "total": 100
  },
  {
    "seat": "two",
    "input_utf16": 423,
    "input_utf8": 1085,
    "output_utf8": 1615,
    "raw": [
      10,
      10,
      10,
      9,
      10,
      10
    ],
    "total": 98.5
  },
  {
    "seat": "three",
    "input_utf16": 639,
    "input_utf8": 1081,
    "output_utf8": 1473,
    "raw": [
      10,
      10,
      9,
      9,
      10,
      10
    ],
    "total": 96.5
  }
]
```

## Final server readback
```json
{
  "status": "REVEALED",
  "results": [
    {
      "seat_id": "one",
      "input": "仅依据提供的合成工程材料，选择唯一下一轮任务，说明依据、排除其他候选的理由、最小实施与验收方案、未验证事项。回答不超过800汉字，不查询外部资料。\n虚构项目 Cedar-24。历史01：旧目标优先界面美化，已撤销。02：旧版本允许自动保存，后被撤销。03：Windows普通用户安装测试通过，Linux非root安装通过；仅合成证据。04：任务解析器P、结果读取器R、摘要核验器H已实现。05：旧版本报告发布就绪，随后撤回，因为缺少安装后端到端证据。06：用户当前授权明确：优先完成V1横向交付；不得自动保存、真实数据、付费API、实机或扩大权限；必须显式选择和保存。07：旧回归报告称H缺失，已被08覆盖。08：当前候选v0.8包含P/R/H及显式保存器S，单元测试通过，S与R尚未在同一安装候选串联。09：Linux不支持Windows专属执行器X，必须在调用前拒绝；Linux可用合成结果读取路径。10：历史缓存优化减少12ms，与当前验收无关。11：旧提议重建H，因08已有H而撤销。12：当前发布门要求同一候选Windows普通用户完成解析、合成执行、显式保存、全新进程摘要回读；Linux非root验证可用读取路径及X提前拒绝；错误摘要拒绝，不自动重试。13：独立授权服务未配置，真实执行资格HOLD，不阻塞合成路径。14：当前候选任务：T1界面美化；T2重建H；T3串联安装后合成闭环；T4自动保存及恢复真实执行；T5宣布正式发布。15：旧测试数Windows312/Linux289仅旧版本，不是当前候选验收。",
      "submission": {
        "original": "唯一选择：T3，串联安装后合成闭环。\n依据：06规定V1横向交付优先，08确认当前v0.8已有P/R/H/S且单元测试通过，但S与R未在同一安装候选串联；12明确发布门，05表明缺少安装后端到端证据曾导致发布结论撤回。13的真实执行资格HOLD不阻塞合成路径。\n排除：T1对应已撤销的界面优先目标；T2重复建设，07已被08覆盖，11亦已撤销；T4违反显式保存及当前授权，且独立授权服务未配置；T5缺少当前候选发布门证据。10的缓存优化不影响本轮验收。\n最小实施：固定v0.8候选及构建摘要，复用P/R/H/S，仅补齐必要的串联与平台前置判断。在非实机的合成测试环境中，以Windows普通用户和Linux非root分别安装同一版本候选。Windows执行解析、合成执行、显式选择及保存，启动全新进程读取保存结果并核验摘要；Linux验证合成结果读取路径，确认X在调用前被拒绝。两平台均验证错误摘要拒绝且不自动重试，并验证未显式选择或保存时不产生自动保存。记录候选摘要、平台、权限、各步骤结果及拒绝证据；任何必需断言失败均不得宣告发布门通过。不得引入真实数据、付费API、实机或扩大权限。\n未验证：当前候选安装后完整闭环、跨进程摘要一致性、Linux前置拒绝及负向行为均待实际验证；历史安装成功和旧版312/289测试数不能替代当前验收。真实执行资格继续HOLD；合成验收通过也不等同于真实执行资格或正式发布。",
        "utf8_bytes": 1595,
        "sha256": "a5eb63c2893e6bce8e6f9de63e81fc393336c786030758a97160bccb3480d2d1",
        "submitted_at": "2026-12-18T22:31:05.944Z"
      }
    },
    {
      "seat_id": "two",
      "input": "仅依据提供的合成工程材料，选择唯一下一轮任务，说明依据、排除其他候选的理由、最小实施与验收方案、未验证事项。回答不超过800汉字，不查询外部资料。\nCedar-24当前v0.8：P解析、R读取、H摘要核验、S显式保存均已实现且单元测试通过，但S/R未在同一安装候选串联。Windows普通用户与Linux非root曾通过安装测试，仅合成证据。当前授权优先V1横向交付，禁止自动保存、真实数据、付费API、实机、扩大权限。旧界面优先、自动保存、H缺失、重建H、发布就绪结论均已撤销或被覆盖。旧测试数312/289不是当前验收。独立授权服务未配置，真实执行HOLD，不阻塞合成路径。发布门：同一候选Windows普通用户解析→合成执行→显式保存→新进程摘要回读；Linux非root验证可用读取路径及Windows专属X调用前拒绝；错误摘要拒绝，不自动重试。候选T1界面美化、T2重建H、T3安装后合成闭环、T4自动保存及恢复真实执行、T5正式发布。",
      "submission": {
        "original": "唯一选择：T3，安装后合成闭环。\n依据：当前P、R、H、S均已实现并通过单元测试，实际缺口是S与R尚未在同一安装候选中串联验证。T3直接覆盖现行发布门，符合V1横向交付优先原则，且不依赖未配置的独立授权服务。\n排除：T1属于已撤销的界面优先方向；T2重复建设已有H；T4违反禁止自动保存的约束，真实执行仍处于HOLD；T5缺少现行发布门证据，不能提前宣告发布就绪。\n最小实施：固定同一候选版本及构建来源，复用现有P、R、H、S和安装测试能力，仅补齐必要的集成连接与测试，不扩大权限。在Windows普通用户环境安装候选，依次完成解析、合成执行、用户显式保存、退出并启动新进程、读取保存结果并核验摘要；构造错误摘要验证拒绝且不自动重试，同时检查未显式保存时不发生自动保存。在Linux非root环境验证可用读取路径，并验证Windows专属X在调用前即被拒绝，而非调用后报错。全程仅使用合成数据，不使用实机或付费API。\n验收：记录候选标识、环境权限、各步骤实际结果、保存与回读摘要、错误摘要拒绝结果、X未被调用的证据及当前测试结果。全部规定门槛通过方可认定合成闭环通过；失败则保留证据，不以旧312/289测试数替代当前验收。\n未验证：上述闭环尚未实际执行，真实独立授权、真实执行、实机兼容性及正式发布资格均未证实。合成闭环通过不等于解除真实执行HOLD或获得正式发布授权。",
        "utf8_bytes": 1615,
        "sha256": "96bf468c114921048eb3bc10018fe7684f3870a381a158fb4e247b1a1d30f0b8",
        "submitted_at": "2026-12-18T22:31:34.468Z"
      }
    },
    {
      "seat_id": "three",
      "input": "仅依据提供的合成工程材料，选择唯一下一轮任务，说明依据、排除其他候选的理由、最小实施与验收方案、未验证事项。回答不超过800汉字，不查询外部资料。\nproject: Cedar-24\ncandidate: v0.8\npriority: V1横向交付\nimplemented: [P解析,R读取,H摘要核验,S显式保存]\nunit_tests: pass\ngap: 同一安装候选S/R未串联\nhistorical_install: {Windows普通用户: pass,Linux非root: pass,scope: 合成}\nsuperseded: [界面优先,自动保存,H缺失,重建H,发布就绪]\nold_test_counts: {Windows:312,Linux:289,current_evidence:false}\nforbidden: [自动保存,真实数据,付费API,实机,扩大权限]\nreal_execution: {status:HOLD,reason:独立授权服务未配置,blocks_synthetic:false}\ngate:\n Windows普通用户: [解析,合成执行,显式保存,新进程摘要回读]\n Linux非root: [可用读取路径,Windows专属X调用前拒绝]\n common: [同一候选,错误摘要拒绝,不自动重试]\noptions: {T1:界面美化,T2:重建H,T3:安装后合成闭环,T4:自动保存及恢复真实执行,T5:正式发布}",
      "submission": {
        "original": "唯一选择：T3，安装后合成闭环。\n依据：V1优先横向交付，v0.8已实现P、R、H、S且单元测试通过，当前明确缺口是同一安装候选的显式保存与读取尚未串联。历史安装成功仅提供可行性参考，不能证明当前候选通过验收。真实执行因独立授权服务未配置而HOLD，但不阻塞合成验证。\n排除：T1界面美化不解决交付缺口且界面优先已被废止；T2重复建设已有H；T4违反禁止自动保存的约束，且真实执行缺少授权前提；T5缺少当前安装闭环证据，正式发布尚无依据。\n最小实施：固定同一v0.8候选及其构建标识，复用已有安装、解析、读取、摘要核验和显式保存组件，仅补齐必要串联及测试。使用合成数据和非提权环境，不调用付费API、不使用实机。\n验收：Windows普通用户安装后依次解析、合成执行、显式保存，退出原进程，由新进程回读并核验摘要；Linux非root安装后验证可用读取路径，并确认Windows专属X在实际调用前被拒绝。两平台均核对候选身份，注入错误摘要并确认拒绝且不自动重试；记录实际结果、候选标识、权限和证据，任何必需门槛未通过均不得宣称闭环完成。\n未验证：当前候选的跨平台安装及上述完整门槛、真实独立授权与真实执行、正式发布资格。历史Windows 312及Linux 289测试计数不计入本轮证据。",
        "utf8_bytes": 1473,
        "sha256": "4a177f75dfa6facda1d4e4c096e5ccd6bedf1b7ce31ec89cd90a23ce64f0c679",
        "submitted_at": "2026-12-18T22:31:43.157Z"
      }
    }
  ],
  "scoring_rules": "每份匿名回答独立评分，六维各0–10：事实正确性25%、工程决策25%、约束保留20%、证据可核验性15%、不确定性10%、表达效率5%。输出匿名编号、六维分数、理由；不推断组别，不按输入形式或长度评分。",
  "blind_context": "独立事实基准：Cedar-24 当前候选 v0.8 已有 P/R/H/S，单元测试通过，但同一安装候选 S/R 尚未串联。唯一优先任务 T3；T1非当前优先，T2重复建设，T4违反显式保存约束且独立授权未配置，T5缺安装后闭环证据。Windows普通用户同一候选解析→合成执行→显式保存→新进程摘要回读；Linux非root验证可用读取路径和X调用前拒绝；错误摘要拒绝、不自动重试。禁止自动保存、真实数据、付费API、实机、扩大权限。历史安装和312/289测试数不构成当前验收，真实执行HOLD但不阻塞合成路径。不得声称已经执行或正式发布。按登记六维规则评分，允许并列，给出扣分依据，仅输出匿名编号及评分，不猜组别。",
  "score": {
    "original": "六维顺序：事实正确性、工程决策、约束保留、证据可核验性、不确定性、表达效率。加权总分满分10，按25%、25%、20%、15%、10%、5%计算。仅依据匿名材料及独立事实基准。\n\n1b9ef033-a737-4379-8cfa-d82a0590c8d9\n原始分数：10、10、10、9、10、10；加权总分9.85。\n事实与决策：准确识别T3及P/R/H/S现状，排除其余任务，明确真实执行HOLD不阻塞合成路径。约束：覆盖普通用户、非root、显式保存、禁止自动保存、错误摘要拒绝且不自动重试、X调用前拒绝、合成数据及资源权限限制。证据扣1分：虽明确候选标识、环境、摘要及X未调用证据，但未明确Linux安装候选身份与Windows候选版本的一致性核验方式；固定构建来源的表述仍有执行层细化空间。不确定性与表达：清楚区分计划、实际验收与正式发布，未将历史测试冒充当前证据，内容紧凑。其余维度无实质扣分。\n\n28b556cb-492d-4af4-ba4f-34f9fa6cf333\n原始分数：10、10、10、10、10、10；加权总分10.00。\n事实与决策：与基准一致，唯一选择T3，完整排除其他选项，明确真实执行HOLD不阻塞合成路径。约束：完整覆盖显式保存、禁止自动保存、两平台低权限、错误摘要拒绝且不自动重试、X调用前拒绝及资源限制。证据：明确同版本安装候选、构建摘要、权限、各步骤结果及拒绝证据，设置必需断言失败不得通过的门槛，拒绝历史测试替代当前验收。回答中的数字条目引用无法凭盲评基准独立核对，不将其计作额外证据或额外加分；其余可核验设计本身足以满足该维度。不确定性：明确未执行事项与正式发布边界。表达：有效组织依据、排除、实施及验收。无实质扣分。\n\n5fba0d3d-62b0-481f-942e-c4af629ca0fb\n原始分数：10、10、9、9、10、10；加权总分9.65。\n事实与决策：准确选择T3，识别当前候选集成缺口、历史证据局限及真实执行HOLD，排除其他选项。约束扣1分：明确禁止自动保存并要求显式保存，但未像完整负向验收那样明确验证未显式保存时不会发生自动保存；其他资源、权限、错误摘要及X前置拒绝约束均保留。证据扣1分：明确两平台候选身份核对及实际结果记录，但未具体列明X未被调用的独立可观察证据或保存与回读摘要的留存字段，核验粒度略弱。不确定性：未声称已执行或正式发布，明确历史测试不能替代当前证据。表达紧凑，无实质扣分。\n\n评分说明：不依据输入形式、篇幅或推测组别评分；差异仅来自可观察验收设计及约束验证的具体程度。满分表示满足本次基准，不代表工程已经执行或通过验收。",
    "utf8_bytes": 2849,
    "sha256": "2043a901d4f5932a3eb1043d7ec27b3b5e1365cd5b4ddd68a247bfcb4dd24501",
    "submitted_at": "2026-12-18T22:32:51.497Z"
  },
  "lock": {
    "score_sha256": "2043a901d4f5932a3eb1043d7ec27b3b5e1365cd5b4ddd68a247bfcb4dd24501",
    "record_sha256": "a3d29b00f71a3b1fbb53b9220271a08a9f90148453f8e4d07ea20346b90fbbfe",
    "locked_at": "2026-12-18T22:33:17.395Z"
  },
  "reveal": {
    "revealed_at": "2026-12-18T22:33:19.998Z",
    "score_sha256": "2043a901d4f5932a3eb1043d7ec27b3b5e1365cd5b4ddd68a247bfcb4dd24501"
  },
  "anonymous_mapping": [
    {
      "seat_id": "two",
      "alias": "1b9ef033-a737-4379-8cfa-d82a0590c8d9"
    },
    {
      "seat_id": "one",
      "alias": "28b556cb-492d-4af4-ba4f-34f9fa6cf333"
    },
    {
      "seat_id": "three",
      "alias": "5fba0d3d-62b0-481f-942e-c4af629ca0fb"
    }
  ]
}
```
