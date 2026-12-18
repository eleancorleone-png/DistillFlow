# 072 固定测试证据

[GitHub Actions 50369692156，尝试 1](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50369692156)；产品 `630a6ec8152e69618e5bcc1f0ecdbcc8dab23231`，套件 0.65.0 / 87 文件 / 1,024,634 B / SHA-256 `9713147326bd47c06f8c00ad55222e7ef757b6036435d73387d952d75e8e2212`。

| 作业 | 结论 |
|---|---|
| [regression (windows-2022)](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50369692156/job/155393028789) | SUCCESS |
| [regression (ubuntu-24.04)](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50369692156/job/155393029386) | SUCCESS |
| [linux-package](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50369692156/job/155393029758) | SUCCESS |
| [windows-package](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50369692156/job/155395539020) | SUCCESS |
| [linux-result-read](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50369692156/job/155408631387) | SUCCESS |

Windows 源码回归 730/730；Linux 577 通过、153 平台跳过。Windows 安装、非提升普通用户 Firefox 真实浏览器点选：原确认链保留，无点选时无结果，提前、错误、旧及重复 nonce 被拒，见证换父目录 ACL 后固定结果未写入，实际监听会话到期无结果。单独点选留存 2,506 字节，SHA-256 `8cb9590e38b651c478f8e3da6fd70c9afa80baa9abac4c92cd77fdaec89e2e8a`；前后观测 1/2 → 2/2。原路径移开后新已安装进程 069 只读查看相同摘要与两行真实观测，拒绝错摘要和重钉错误内容，页面标明来源 UNVERIFIED。旧 047/064/069/074 同包验证保留；账户、浏览器和监听完成清理。

Linux 非 root 安装和既有只读能力通过，Windows 首用入口在 Linux 拒绝且未启动浏览器。仅 1799 字节原有 035 合成回执按已授权同仓路径传输；072 新结果没有传输。不证明 ADS/MOTW、恶意同账户竞态、真人点击、物理观测、真实来源或原机资格。
