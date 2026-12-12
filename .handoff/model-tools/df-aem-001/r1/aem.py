"""Local DF-AEM-001 CLI. Does not launch work, publish bytes, or close any project."""
import argparse
import json
import sqlite3
from pathlib import Path
import locate
import nav
import registry
import storage

LIMIT = 8 * 1024 * 1024

def bounded(path, limit=LIMIT):
    with Path(path).open("rb") as f:
        data = f.read(limit + 1)
    if len(data)>limit:
        raise ValueError("input too large")
    return data

def adapter(store):
    def read(row):
        h, n, tier = row["sha256"], row["size"], row["access"]
        if row["location"] != f"cas:{tier}:sha256:{h}" or n > LIMIT:
            raise OSError("unbound local locator")
        try:
            return store.read_bytes(h, n, tier)
        except storage.Hold as e:
            if str(e) == "NOT_IN_THIS_STORE":
                raise FileNotFoundError from e
            if str(e) in ("STORE_ACCESS_POLICY","PUBLIC_NOT_APPROVED"):
                raise PermissionError from e
            raise OSError from e
        except sqlite3.Error as e:
            raise OSError from e
    return read

def main():
    p=argparse.ArgumentParser(__doc__)
    sub=p.add_subparsers(dest="command",required=True)
    n=sub.add_parser("index"); n.add_argument("heads")
    n=sub.add_parser("init-private"); n.add_argument("store")
    n=sub.add_parser("recover-local")
    for x in ("store","project","task","version","sha256","size","source"):
        n.add_argument(x,type=int if x=="size" else str)
    n=sub.add_parser("gate-local"); n.add_argument("store")
    n.add_argument("phase",choices=("start","review","close"))
    n.add_argument("snapshot"); n.add_argument("pin"); n.add_argument("--review-pin")
    n.add_argument("--public-digest",action="append",default=[])
    a=p.parse_args()
    code=0
    try:
        if a.command=="index":
            out=nav.index(registry.decode(bounded(a.heads)))
        elif a.command=="init-private":
            storage.Store.create(a.store)
            out={"status":"initialized_local_private_store"}
        elif a.command=="recover-local":
            if not 0 <= a.size <= LIMIT:
                raise ValueError("input limit")
            pin=locate.Pin(a.project,a.task,a.version,a.sha256,a.size)
            data=bounded(a.source,a.size)
            sink=locate.StoreSink(storage.Store(a.store))
            out=locate.recover(pin,[locate.Candidate("operator",pin,data=data)],
                               {"operator"},sink=sink)
            code=0 if out.get("status")=="archived_bytes_verified" else 79
        else:
            document=registry.decode(bounded(a.snapshot))
            out=registry.gate(document,a.phase,adapter(storage.Store(a.store,public_allow=a.public_digest)),
                              pin=a.pin,review_pin=a.review_pin)
            code=0 if out["allowed"] else 79
    except (ValueError,TypeError,RecursionError,OSError,sqlite3.Error,storage.Hold) as e:
        out={"status":"HOLD","error_class":type(e).__name__}
        code=79
    out.update(deployed=False, formal_acceptance=False, task_closed=False)
    print(json.dumps(out,sort_keys=True))
    return code

if __name__=="__main__":
    raise SystemExit(main())
