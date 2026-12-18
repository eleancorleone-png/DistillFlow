# 076 固定云端证据

[50387536075 尝试 1](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50387536075)：产品 P `eca4147052618cc6786e718a5e75dffb1a1f337b`，工具 T `dd1955683880ba62654ebe6986ea22035629cd75`，四成员外包 1056353 B / SHA-256 `7d04de0864fc77748c0df373d0827ffb805b09447356bfb4e11e36f7a4a0fa0e`；内包 1,031,845 B / 87 文件 / 0.66.0 / SHA-256 `f8ee200c0c73c70b5c65105178f6a01cff3a334b33de13f2e3c290cf343d9b51`。Windows、Linux 独立本地重建，匹配同一先得外钉；只跨作业传四项元数据。

- [kit-076-metadata](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50387536075/job/155456485686) SUCCESS
- [kit-076-native-consumers (ubuntu-24.04)](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50387536075/job/155456643589) SUCCESS
- [kit-076-native-consumers (windows-2022)](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50387536075/job/155456643644) SUCCESS

Windows 在实际非提升普通用户隔离内消费套件；原生拒绝读取生产检出，错钉先于解包；原目标不覆盖。真实 Firefox 正链点击留存实际 2506 B，SHA-256 `8cb9590e38b651c478f8e3da6fd70c9afa80baa9abac4c92cd77fdaec89e2e8a`；点击前无叶，先停止生产进程，再由新 069 浏览器读取原留存叶，pin MATCH，来源 UNVERIFIED，不重拟合或重跑。普通用户临时轮廓精确清理。Linux 移除生产检出，非 root 安装/doctor、同版本拒绝覆盖、错误外钉与篡改包解包前拒绝，实际证实 Windows 首用无绑定/子进程，目录未改。

首跑 50386860908 的 Windows 消费探针在 Python 异常的 winerror 判据处 HOLD。仅见证改用 Win32 CreateFileW 请求最低读权限并要求原生拒绝；产品与 ACL 策略不改，不推断旧 CRT 异常根因。旧版套件与四个历史作业保留（本分支不适用，真实 SKIP）。不把本轮说成独立签名、广域审计、公有发布、原机或正式验收。
