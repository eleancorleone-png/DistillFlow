# Q04 #17 绑定摘要的离线兼容验证

这是纯序列化见证：C 产出规范字节，Python 计算 SHA-256 并与冻结 Python 实现对照。不是另一个回执哈希，也不能签发、撤销、查询系统、访问真实原件或接入执行链。

复现：将 [冻结参考文件](https://github.com/eleancorleone-png/DistillFlow/blob/689a746d8fc8c993ecb6a626fd13a5877cdcfcd0/.handoff/model-tools/q04-nc05-native-fixed-entry-r1/nc05_consume.py) 回读到本目录为 `nc05_consume.py`；校验 SHA-256 为 `3b5f7a3d0a6b3f3ffcbb5f6a26f194b22ac589beeb4d5b1a88968113eb98ff00`。然后运行：

```sh
cc -std=c11 -Wall -Wextra -Werror -pedantic -O2 -shared -fPIC codec.c -o codec.so
python3 -B test_codec.py
```

实际 Linux 结果：195 项摘要匹配、30 项共同拒绝、1 项 C 缓冲容量拒绝。未在 Windows 编译或运行，未绑定登记、历史、撤销或六/七接口的真实提供方。历史 UNKNOWN 不变。独立复审状态另记。
