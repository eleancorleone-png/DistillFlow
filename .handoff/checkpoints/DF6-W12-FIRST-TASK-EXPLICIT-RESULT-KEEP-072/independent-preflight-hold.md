# DF6-W12-FIRST-TASK-EXPLICIT-RESULT-KEEP-072

Clause C: HOLD。只读评审，未执行、未改 Git、未开工。锚点：归档 ef84579c752b8c01450d97c3fcdf6c6f2df19ca7，产品 4c28c229e75799d38112ec14b37eff2f7472146b。

实读 workspace_preview.py:98–143、687–731：first-task 校验精确的 bootstrap 尾缀、启动目录、pin 及 pinned-data-only runner，之后与普通工作台共同调用 _private_home；退出分流发生在把 pinned_retention 绑定为 pinned and first_task is None。_private_home:57–93 在所选目录下另建随机 df24-* 子目录，且要求真实解析一致、祖先无 .git，使用受保护 DACL。产品缺口成立：这不是重做 064/069，而是有真实终态却不能留存的首用入口断点。仅凭共用建目录并不能证明从显式排除改为允许属于既有授权；不能一行改成 pinned。

实读 workspace_half.py:252–316、465–490 和 task_result_handoff.py:92 起：064 的结果是固定公开合成 DF.PUBLIC.HALF.PINNED.RESULT/1，只接受同次固定验证、显式终态 POST 和同一受保护 home 下的不可覆盖固定叶。这里的普通工作台留存能力不能转授首用。069 固定安装见证未独立核实；不影响否决。

决定性原文：归档 ef84579c752b8c01450d97c3fcdf6c6f2df19ca7 的 .handoff/checkpoints/DF6-W14-INSTALLED-FIRST-TASK-FROM-PRIVATE-DIRECTORY-047/execution-prompt.md:13（第 4 条）明确「允许原样继承这一次初始化，不得增加预批准用户项目、留存结果、报告或旁路副作用。」所以 first_task 的显式排除符合原始写入契约，不是待接线的兼容性遗漏。额外当次点击本身不能替代或覆盖该契约。HOLD 仅限把 064 留存接到 047 首用路径；原有首用、普通 064/069 和其他产品工作不受阻。

最小恢复条件：需要 Owner 明确且单独修订 047 写入契约，精确授权在原 047 已建立的同一受保护随机子目录中，仅对同次固定公开合成已验证终态，以一次当前确认复用原 064 主体和固定新叶；现授权不涵盖。若将来获此授权，再独立检查 MOTW/安装器的原有边界及 069 固定见证。任何扩大路径、降低 ACL、解除 MOTW 或改作默认留存均不在此范围内。

另获明确授权后才可评审一个具体流程：普通 Windows 用户从不同启动目录凭原 047 契约进入固定公开样例，保留两个原审批和已验证终态；之前、错误/陈旧确认、停止/超期均不留存；当前显式独立确认只调用原 064 主体一次，不接受外来路径/nonce、不替换文件、不重试未知。复用既有 Windows 工作流和 069 对同一真实产物的只读见证；移走源目录，不重跑，固定摘要独立核对；普通 064/069 和 Linux 原路径不改。无新作业，无真实数据、模型、网络外发、原机、付费、OD02、额外源码执行、写入路径或 ACL 变化；041/053 与正式资格保持原状。
