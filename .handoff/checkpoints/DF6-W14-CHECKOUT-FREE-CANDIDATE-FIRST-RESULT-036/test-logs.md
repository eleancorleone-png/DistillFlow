# 036 云端预验证：同摘要套件，非远端下载

[最终作业 49991309186](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49991309186) 036 Windows/Linux 两项通过，019 两项因分支跳过。候选产品 `b898165a4e5dff57dbfadcb7b02375e7522072b8` 原样；工具 `36388bd376ca567066f8837a061c1a68df7aca85`。

- 两端各两次固定重建，同外包 821387 B、SHA-256 `428d3572091ead3f8fa5e65dd0a4fbcc249fd8401711597d92573fe90112d005`、预计算 Git blob OID `153afd38aa0bc267715597ab281161435d843a35`，并未写入该 blob。内包 `1f4f4693fb886b47f9e221bd622c356657e9b00178dee66ca1cb945cac5f915b` 0.31.0 / 796816 B / 77 项加清单，安装器 SHA-256 `68420946ac158e5dcdfd57722d19e49fb4d61e08fb89dd59e326d2de03627ba3`。
- [Windows](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49991309186/job/154095370528) 普通临时 SID，无管理员提升，独立 profile 清理成功。原生外钉先于打开，内包与安装器钉先于执行，已装 doctor 和拒覆盖。真实 Firefox 两次分别确认，旧 [2,2] 1/2 对新 [2,3] 2/2，可信本地状态 VERIFIED；正常退出后取件，新进程在原路径移开后只读。
- [Linux](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49991309186/job/154096311114) 非 root，同摘要本地套件安装、doctor；4 项套件回归，重复或多余成员拒绝实测在 Linux。实际同次 Windows 留存原字节核读通过；1799 B SHA-256 `041703b9a64d3efc0d3215fca37ee5048fcb6ff63d9c0eb4d27450be8f23cda6`。错误钉与改件拒，来源未证；Linux 未运行 Windows 界面。
- [首次失败](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49990967164) 与 [第二次失败](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49991193324) 均未通过。日志仅指失败阶段：Windows 误检查还存在的默认空 workspace，实际原检出在另一路径；Linux 将 pins.json 重定向到要求为空的生产目录。第二次另收紧公开仓条件，最后用实际原路径和外部见证目录修复，两端重验。保留两次旧证据，不用旧钉冒充最后件。
- 公开领取未授权，三次 workflow 无制品上传与权限变更，没有真正的远端同件下载、用户原机或正式验收。
