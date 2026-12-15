# 原机执行与恢复说明 · DF.W07.FILE.PERSONAL.LOCAL-CUSTODY/1.0

使用受信 Windows CPython 3.11 和规范的本地项目路径；不要用默认 TEMP 的 8.3 短路径、UNC、网络盘、重解析路径、硬链接、原件之外的未授权路径。数据库扩展名 `.p30db`。一项对象最多 16 MiB。当前发布仅包含新版 FILE 入口，不是旧版 mTLS、三端口或整套 V1 安装器。

```text
python -I -S -B file_personal_r30.py init DB.p30db PROJECT
python -I -S -B file_personal_r30.py admit DB.p30db PROJECT STORE TASK EXPECTED_SHA256 EXACT_BYTE_COUNT
python -I -S -B file_personal_r30.py deliver DB.p30db PROJECT STORE TASK EXPECTED_SHA256 EXACT_BYTE_COUNT AUTHORIZED_FILE
python -I -S -B file_personal_r30.py inspect DB.p30db PROJECT STORE TASK
python -I -S -B file_personal_r30.py retrieve DB.p30db PROJECT STORE TASK
```

PROJECT/TASK 分别为不同的小写 UUIDv4，前缀 `p30:`；只可给真正新工作登记，不得把旧未知任务改绑重发。STORE 是首次 init 返回的固定 pin，后续必须沿用；补齐原件批准摘要和确切长度后才可 admit。可信调用方保存项目、存储与原任务三元组，不从恢复后缺失的记录推导 NEW。retrieve 的 stdout 是二进制，不要用会重新编码的文本重定向；从 Python subprocess 原样收取并核对 inspect 的长度与 SHA-256，只有完整比对才算交付成功。重复取回不会访问原件。

若返回 HOLD、RESERVED、UNKNOWN、路径异常或结果不明，停止交付操作并保留状态，必要时只读 inspect；不要 init 替换、复制数据库重发、新建任务覆盖或静默重试。已知还原/换机不走正常写入。原机 alias 首败是保护拒绝，不是需要关闭 guard；可用规范项目路径进行新的干净隔离验证，不要重新初始化失败留下的未知工件。普通进程崩溃测试不代表系统失电或恶意/未披露全域恢复。
