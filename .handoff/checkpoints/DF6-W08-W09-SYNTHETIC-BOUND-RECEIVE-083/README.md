# DF6-W08-W09-SYNTHETIC-BOUND-RECEIVE-083

在既有同次合成授权下，W09 只读接收 W08 的指定版本。它复用已获准的原上下文字段，不借用旧 W09 执行端点。读取后若撤销或停止，不给成功回执。成功只返回 `RECEIVED_UNSENT` 和未派发状态，不返回正文，不写项目历史、不发送。

[固定验证](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50412369532)；普通 Windows 和非 root Linux 同包，双端各 15 个用例。没有扩大正式资格或运行权限。
