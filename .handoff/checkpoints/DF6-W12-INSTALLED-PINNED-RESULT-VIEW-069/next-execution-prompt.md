# DF6-W06-INSTALLED-REVIEW-GOAL-CHANGE-070

独立 C：PASS_AFTER_REVISION。仅审提示词；未运行、未改 Git，不自动启动。工程归档 d61d155161407c841b88175130dba3d7b367e179；产品基线 4ac27ec1d20d74328f4318bd87223c6cf5a6c0bf。

**事实与修订。** `intent.py` 的角色语法要求第一条为唯一目标，值及半开字节范围来自原文；`selected_task_intent.py` 严格本地生成 structured/UNSENT。057（1b407df154befd706499acc8ff149ec5497116b3）以固定 packet + source 重新生成并比较；058（549ef1cf8a92bb7ed810afd58de06520bbff0a71）以固定 capsule 重新生成历史稿；063（d03694eed8b746d8351b9554a3b48f34fea12984）在 capsule 入口新增 review pin，直接输出同一次编译的修订 packet。`preview/launch.py` 既有安装入口和 `task_intent_review._compare` 共用，不做第二条审核管线。现有 063 witness 132–147 只证明替换目标后要求与字面量仍相同、旧 pin 因源摘要不同而拒绝；它以已改需求的 revised 为起点，不能证明独立目标变更令总布尔值为 false。下列新固定用例补这一缺口，不把完整摘要绑定误称为授权漏洞。

**实施。** 当两个本地再生的 structured 投影之目标文本按精确字符串不同，沿既有 `_projection → _compare` 输出唯一可选 `goal_change`，含 before/after 各自的原目标文本及其唯一半开源字节范围；并将其计入 `projected_content_changed`，即使要求或字面量也有变化。取现有 goal record，不重解析文本，不规范化目标，不按路径推测；异常目标基数或范围形状明确走既有 HOLD，不能变成 traceback。文本相同、仅范围移动不新增字段，现有同输入回执和 pin 逐字节不变。原有 CLARIFY、opaque、输出边界、单次读取与编译、审阅与生成分离、其他 pin/路径拒绝保持。审阅只认 canonical + LF；同一修订经匹配的新审阅 pin 后返回普通 056 原生 UNSENT 字节（含平台换行），不是授权、派发、执行或自动修改目标。

**安装验收。** 复用 063 Windows 普通用户／Linux 非 root 既有安装见证及 057/058 回归，不增 job。取一组固定公开 UTF-8 合成数据：基线稿与修订稿只替换一个同 UTF-8 字节宽的目标，其他字节全等、目标内不引入不同受保护字面量。用准确固定的 063 或 069 既有安装产物取得旧对同一已选 capsule/revision 的 canonical LF 报告，确认无目标栏且总值 false；不得拿不同修订源的旧 pin，亦不得把 063 现有历史 058 relay 当成 063。新安装对相同输入报告 true、前后文本与半开范围逐字节正确、要求字面量投影和输入三 pin 不变；新安装在旧报告 pin 下仅 HOLD、无可用 payload，在新 pin 下与旧/新普通 056 prepare 的原生 UNSENT 逐字节相等，所有权限标志仍 false。保留旧未改目标样本对同一输入的 canonical LF 回执和 pin、原控制和全回归。用现有提交前核对核见证声明、两平台隔离下实际加载的 sibling 位置及两端成对版本标签；不新建工具/流程。如果拿不到固定旧安装，缺证 HOLD，不伪造旧报告。

仅限公开合成有界纯数据、云端既有安装验证。无真实外部/系统/模型动作、私有或保护数据、跨项目、原机、费用、OD02、R51 或正式资格更新；041/053 HOLD 保持。