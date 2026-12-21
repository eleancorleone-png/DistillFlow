# DF6-W09-W11-PACKAGED-EXACT-VERSION-READER-146

以 145 的固定提交 `8af1e61184c192417a3771361bca59c8855c52f0` 为基线，只解决一个用户交付问题：证明 145 精确版本 reader 不仅在源码测试中可用，而且随固定、经独立核验的个人离线产品候选交付，并在没有 checkout 回退时由安装树真实装载和运行。

复用 `tools/build_personal_cloud_bundle.py`、`tools/bundle_installer.py`、现有 manifest 与 `verify-installed`；从明确提交构建非发布候选，固定 source/provenance、ZIP SHA-256 与独立安装器 pin，普通 Windows / 非 root Linux GitHub-hosted，先核验安装树和 manifest 对 reader 模块的覆盖。归档版本标签不得暗示已有 0.92.0 ZIP 内容不变或正式发布。如能复用 Windows 源码不可达见证（`check_installed_custody_reopen.py` 与其 workflow），取其安装、隔离和装载来源检查即可；本轮不调用 guarded reopen。

在无项目、无 checkout 的独立工作目录从 fresh Python `-I -B -S` 进程调用安装版 `verify_retained_version`；测试脚手架留在产品之外，只注入经核验安装根，不注入源码路径。使 checkout/source 构建位置对子进程不可用；核对 reader、包及自有依赖的解析来源均是该安装树，reader 文件 SHA-256 等于 manifest 条目。输入使用固定合成 pin/reserve 与单独捕获的 fixture bytes；至少验证匹配仅返回 LOCAL_RETAINED_VERSION_MATCH，错版本、缺失版本、同尺寸篡改、截断、错 occurrence 均 UNKNOWN。通过卸去安装根的 fresh-process 对照，确认同一导入不能从源码／用户 site 中成功；在安装后校验处独立验证缺失或篡改模块的安装副本被拒，拒绝后不载入。日志留下 OS、提交、归档/模块摘要、来源校验和判定，不打印原始信封；核对安装工作区未被 reader 写入并清理临时资源。

不重跑 VS Code，不增加 CLI、网络、AWS、真实模型、认证或权限能力，不改历史 UNKNOWN，不将验证保留件写成当前项目重开或独立保管证明。不发 Release、不做正式验收。优先做实质安装见证，允许自主选择现有最小脚手架；任一平台无法证明来源或加载就记具体 HOLD，不回退 checkout，不用重复预检代替证据。交付固定提交、两个原始作业日志与独立冷评材料。
