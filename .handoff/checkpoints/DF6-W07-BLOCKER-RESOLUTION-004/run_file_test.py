"""One-shot ordinary Windows receipt trial. Never use real input files."""
from __future__ import annotations
import ctypes as c
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

KIT = Path(__file__).resolve().parent


def load_local(name):
    spec=importlib.util.spec_from_file_location(name,KIT/(name+".py"))
    mod=importlib.util.module_from_spec(spec)
    sys.modules[name]=mod
    spec.loader.exec_module(mod)
    return mod


wf=load_local("file_workflow_r1")
ports=load_local("native_file_ports_r1")


def require_ordinary():
    k=ports._windows()
    a=c.WinDLL("advapi32.dll",winmode=0x800,use_last_error=True)
    f=ports._prototype
    get_process=f(k,"GetCurrentProcess",c.c_void_p,[])
    close=f(k,"CloseHandle",c.c_int,[c.c_void_p])
    token=f(a,"OpenProcessToken",c.c_int,[c.c_void_p,c.c_uint32,c.POINTER(c.c_void_p)])
    info=f(a,"GetTokenInformation",c.c_int,
           [c.c_void_p,c.c_int,c.c_void_p,c.c_uint32,c.POINTER(c.c_uint32)])
    t=c.c_void_p();e=c.c_uint32();n=c.c_uint32()
    if not token(get_process(),8,c.byref(t)):
        raise RuntimeError("无法核对普通进程令牌")
    try:
        if not info(t,20,c.byref(e),c.sizeof(e),c.byref(n)) or e.value!=0 or n.value!=c.sizeof(e):
            raise RuntimeError("测试要求普通非提升令牌。请停止，不要以管理员运行。")
    finally:
        close(t)
    return k, close


def open_plain(k, path, *, writer):
    fn=ports._prototype(k,"CreateFileW",c.c_void_p,
        [c.c_wchar_p,c.c_uint32,c.c_uint32,c.c_void_p,c.c_uint32,c.c_uint32,c.c_void_p])
    h=fn(str(path),0x40000080 if writer else 0x80000000,
         0 if writer else 1,None,1 if writer else 3,0x80,None)
    if h in (None,c.c_void_p(-1).value):
        raise OSError(f"CreateFileW error {c.get_last_error()}")
    return h


def file_identity(k,handle):
    f=ports._prototype(k,"GetFileInformationByHandleEx",c.c_int,
        [c.c_void_p,c.c_int,c.c_void_p,c.c_uint32])
    o=ports._FileId()
    if not f(handle,18,c.byref(o),c.sizeof(o)):
        raise OSError(f"FileIdInfo error {c.get_last_error()}")
    return o.volume,bytes(o.id)


def fixed_binding(artifact):
    p=lambda a:sha256(a).digest()
    return wf.Custody(p(b"BR004 synthetic attempt"),p(b"BR004 synthetic generation"),
                      artifact.object_pin(),artifact.digest,p(b"fixture writer"),
                      p(b"fixture reader"))


def scratch_root():
    return Path(tempfile.gettempdir()).resolve(strict=True)


def child(k,close,name,vol,fileid,count,digest):
    root=scratch_root()
    temp=(root/name).resolve(strict=True)
    if not name.startswith("df-w07-br004-") or temp.parent!=root or temp.name!=name:
        raise RuntimeError("不符合本次合成测试目录")
    file=temp/"ordinary-receipt.bin"
    if file.resolve(strict=True)!=file:
        raise RuntimeError("测试文件路径发生重定向")
    artifact=ports.ReceiptArtifact(int(vol),bytes.fromhex(fileid),int(count),bytes.fromhex(digest))
    binding=fixed_binding(artifact)
    r=open_plain(k,file,writer=False)
    try:
        raw=ports.ReadbackPort(KIT).read_exact(binding,artifact,r)
    finally:
        if not close(r):
            raise RuntimeError("只读句柄关闭未确认")
    print(json.dumps({"synthetic_payload":raw.hex(),"digest":artifact.digest.hex()}))


def parent(k,close):
    root=scratch_root()
    tmp=Path(tempfile.mkdtemp(prefix="df-w07-br004-",dir=root)).resolve(strict=True)
    if tmp.parent!=root or not tmp.name.startswith("df-w07-br004-"):
        raise RuntimeError("测试目录边界未通过")
    journal=tmp/"ordinary-custody.sqlite"
    file=tmp/"ordinary-receipt.bin"
    succeeded=False
    try:
        wf.provision_empty(journal,"custody")
        raw=b"DistillFlow BR004 ordinary synthetic receipt. Not ETL or a real authority."
        h=open_plain(k,file,writer=True)
        try:
            volume,file_id=file_identity(k,h)
            artifact=ports.ReceiptArtifact(volume,file_id,len(raw),sha256(raw).digest())
            binding=fixed_binding(artifact)
            result=ports.WriterPort(KIT).publish(journal,binding,artifact,h,raw)
        finally:
            if not close(h):
                raise RuntimeError("写句柄关闭未确认")
        if result!="FLUSHED_NOT_PUBLISHED":
            raise RuntimeError(f"未确认封存写入: {result}")
        x=subprocess.check_output([sys.executable,"-I","-B",str(Path(__file__).resolve()),
            "--reader",tmp.name,str(volume),file_id.hex(),str(len(raw)),artifact.digest.hex()],
            timeout=20)
        child_result=json.loads(x)
        observed=bytes.fromhex(child_result["synthetic_payload"])
        if observed!=raw or child_result["digest"]!=artifact.digest.hex():
            raise RuntimeError("子进程回验内容不匹配")
        wf.reconcile_readback(journal,binding,binding.reader,
            sha256(b"BR004 synthetic reread receipt"+observed).digest(),observed)
        state=wf.observe_custody(journal,binding.attempt)
        if not state or state[0]!="MATCHED_READBACK":
            raise RuntimeError("未达到软件回读闭环")
        succeeded=True
        print(json.dumps({"BR004":"PASS","scope":"ordinary synthetic Windows file only",
            "writer_flush":True,"writer_handle_closed_before_reader":True,
            "separate_process_reader":True,"digest_matches":True,
            "real_independence_or_etw":False},sort_keys=True))
    finally:
        if succeeded:
            extras=set(x.name for x in tmp.iterdir())-{"ordinary-receipt.bin","ordinary-custody.sqlite"}
            if extras:
                print("测试通过，目录含未识别文件，已保留："+str(tmp),file=sys.stderr)
            else:
                file.unlink()
                journal.unlink()
                tmp.rmdir()
        else:
            print("未完成；保留此普通测试目录，不要自动重跑："+str(tmp),file=sys.stderr)


if __name__=="__main__":
    k,close=require_ordinary()
    if len(sys.argv)==7 and sys.argv[1]=="--reader":
        child(k,close,*sys.argv[2:])
    elif len(sys.argv)==1:
        parent(k,close)
    else:
        raise SystemExit("测试不接收其它路径或原件参数。")
