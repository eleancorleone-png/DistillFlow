# Q01 原机交接 · 仅核对，不启动

**先看登记，不重跑。** 仅从已登记渠道只读核对安装/注册委托、独立保留的根指纹与撤销来源，以及最新尝试、消费和撤销记录。无来源或历史不明即 HOLD；查不到不等于从未运行。已有尝试只对账，已认证空历史才准备首次登记。不得重发、注册或启动候选。

**可选离线自检**（并非原机实测）：在可信、完整、未改换行的公开快照 `7f6aad7ef06b73b7e45fb3bf6e884a896635d145` 根目录，用 PowerShell 手动运行。摘要锁定后直接检查同一份内存字节；不打开私有材料。预期退出 79、REFERENCE_AND_FIXTURES_ONLY、missing_expected_pin。出现任一差异就停，不重试。

```powershell
@'
from pathlib import Path
from hashlib import sha256
import json,sys
def raw(path,pin):
    with Path(path).open("rb") as f:
        b=f.read(65537)
    if len(b)>65536 or sha256(b).hexdigest()!=pin: raise SystemExit("HOLD: source drift")
    return b
i,t={},{}
p="personal/w07-cloud-q01-q04-r1/q01-original-inventory-r1/"
exec(raw(p+"inventory.py","0128786f14c60b6583af25c458ab8d572dba9956528b95ef10b8e4e5e98e8a59"),i)
exec(raw(".handoff/model-tools/q01-terminal-intake-r1/terminal_intake.py","2389db6d4391bb79a7d97916153e4f0911acb8fe26d6780fe95472d37ae39efa"),t)
c=raw(p+"contract.json",i["CONTRACT"])
a={k:raw(k,v) for k,v in json.loads(c)["archive_sha256"].items()}
x=i["inspect"](c,a)
y=t["inspect"](None,None,None)
print(json.dumps(dict(inventory=x,terminal=y),sort_keys=True))
sys.exit(79)
'@ | python -I -B -S -
```

**原件仍 HOLD。** 两个模块没有读取真实私有凭证的 CLI。只允许保管端按 manifest.json 中的内存 API 核对同次同代的 116 字节 Q01END02 与原始发送 ACK，不能以控制 ACK 代替。五个受保护存储函数仍无可核验证明。不要发送原件、指纹或密钥到聊天或公开仓库。
