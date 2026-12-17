# DF6-W06-INSTALLED-EDIT-INTENT-CLARIFICATION-021 · 固定新旧安装对照

[run 49947757290](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49947757290) attempt 1 四项通过，Windows/Linux 同新包 `17c51dfcb6bd76291864d230357ca716c9740480530730b39b668bac36f32999`。另按旧候选 `1ab554a65ecdcaccf7cabbeba8e517db70160df2` 重建其精确原包 `9b5b0ee8e1cc7cba914e5c8edcf87f84569b59019f9652fcde386cf4f9f1517d`，作为标准用户普通实装 A/B，不是下载了任意旧文件。

- [Windows 普通非管理员同 SID](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49947757290/job/153952137194)，实装两版本。旧 PREPARED 与 PREVIEW 包含原冲突任务，真实两 FILE 回执；新版同规格与原目录钉给澄清，主/双源新工作目录均没建，预览不新建或覆盖。受控守卫观察 FILE 构造、恢复、请求后段与 provider 调用为零，不能写作 preview 读取规格时连路径引擎也完全没触碰或系统级遥测。修正后可正常准备及预览。
- 字节区间覆盖中文 CRLF、重复及反序字面对、九项截断；错 pin 或错误类别先拒绝不诊断。普通中文、明确标记、带 BOM 的不透明文本和未知混合文本的实际旧/新预览逐字节一致。
- [Windows 533 通过](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49947757290/job/153951644577)，[Linux 389 通过 / 144 平台跳过](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49947757290/job/153951644096)，[Linux 非 root 同包安装](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49947757290/job/153951644533)；Linux 未执行上述 Windows native FILE A/B。
