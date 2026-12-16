# DF6-W14-OFFLINE-INSTALL-KIT-011 · 离线安装套件，原安装器不重做

固定产品 `56064c07f3c3b056b1347db2f7d0988b3a58d03f` 和 [010 安装证据](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49932313800)。唯一目标：在没有项目 checkout 的普通用户环境，把目前需要用户单独取得的产品 ZIP、现成 `tools/bundle_installer.py` 和安装说明，做成一个可复现的离线交付套件。先定向核对是否有完全等效的成熟内外层固定套件；已有则直接复用并给出固定实证，不能擅自另建。复用精确 `tools/build_personal_cloud_bundle.py` 的内层字节、原安装器和 Quickstart；外层使用最小静态成员允许表，不引入新安装器、引导验证器、自动执行、分发系统或启动任务。只制作候选和测试，不发布二进制或付费存储。

外层 SHA-256 必须由独立可信记录提供，先用系统 SHA 工具核对**再**解包或运行其中的 Python，套件里的清单不是自证；独立核对已批准的内层摘要仍沿用现有安装器。证明两次套件构建字节一致；在不含 checkout/PYTHONPATH/Git 的分离普通账户暂存目录测试，正确外部摘要才能解包并执行原安装器 verify→init→install→doctor；摘要错不得解包或运行 Python/建工作区，即使内部清单自洽；不得覆盖原安装或读用户项目。保留内层 bytes、旧 installer 和既有保护回归。源、双层摘要、run/attempt/真实令牌、失败和冷审归档。不做原机、真实数据模型跨项目、外部服务、签名/真实分发信任或正式 W14/V1 放行。若 GitHub Actions Windows/Linux 初次路径已被可靠覆盖，只交复用结果，不建重复测试。
