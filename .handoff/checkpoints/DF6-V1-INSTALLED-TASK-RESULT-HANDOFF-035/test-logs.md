# 035 云端实装、回归与同件交接

[Actions 49986753715](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49986753715) 五项首轮通过。候选 `b898165a4e5dff57dbfadcb7b02375e7522072b8`，0.31.0，796816 B / 77 文件，包 SHA-256 `1f4f4693fb886b47f9e221bd622c356657e9b00178dee66ca1cb945cac5f915b`。

- [Windows 回归](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49986753715/job/154080536159) 620/620；[Linux 回归](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49986753715/job/154080536528) 469 通过、151 平台跳过；新增 10 项方法，其中 3 项仅 Windows。
- [Windows 普通用户](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49986753715/job/154080967837) 无管理员或提升、清理无失败。Firefox 真实既有两次分开确认；基线 [2,2] 1/2，候选 [2,3] 2/2，同交易只读状态 VERIFIED。默认和批准前取消未产生交接件；显式选择后，正常退出才首次读取，移开原路径，再用异目录新进程只读核对。不是系统级隔离或物理读写计量。
- [Linux 同包初装](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49986753715/job/154080536531)，[Linux 下游消费](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49986753715/job/154084160259) 非 root 从 Windows 同次白名单中继实际获得 1799 B，SHA-256 `041703b9a64d3efc0d3215fca37ee5048fcb6ff63d9c0eb4d27450be8f23cda6`，不是用预期值造一份替代。另建安装后读取，错钉及改件均拒，无 Linux 界面。
- 固定公开投影只说明内容与锚点一致或等于另留摘要，来源仍未证，不证明作者、唯一运行、独立保管、授权或正式结果。写不明保留现场；未发布不等于没有私有暂存，不能据此重跑。
