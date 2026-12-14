"""Future approved synthetic test only. No elevation, user, ACL or trust change."""
import ctypes as c
from ctypes import wintypes as w
import hashlib, json, os, pathlib, re, subprocess, sys

PINS = json.loads("{\"file_workflow_r1.py\":\"6b132099ac3ccd3c751b8e222d811370c6db29fc0d9bc4dd904ad64e7f742a82\",\"native_file_ports_r1.py\":\"c5bddf8a281aecbf8a5504c9232f76a6b1f0dbc7189124b478a6a0fcbc4cb1dc\",\"run_file_test.py\":\"2451104982ae9e5ff617532f5353b2b956bc3bf0796ae13887008a2cdefaba3b\",\"file_archive_seal_r1.dll\":\"e34afc1a0994f1d0f6bb2a8801359223b344aae08baf862ec6f33ca88182ac3d\",\"file_archive_readback_r1.dll\":\"a6f8a6d135c20e6acb00cd48cdb51113ec5258f6e97cce90cd8aebfe11a83a5c\"}")
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def api(lib, name, out, args):
    f=getattr(lib,name); f.restype=out; f.argtypes=args; return f

TOKEN_TYPE = 8
TOKEN_ELEVATION = 20

def query_token_dword(get_info, token, info_class):
    """Query a fixed-size DWORD-sized token payload; never infer a value from failure."""
    out = w.DWORD()
    required = w.DWORD()
    size = c.sizeof(out)
    c.set_last_error(0)
    ok = get_info(token, info_class, c.byref(out), size, c.byref(required))
    error = c.get_last_error()
    if not ok:
        raise RuntimeError(f"GetTokenInformation class={info_class} win32={error} bytes={required.value}")
    if required.value != size:
        raise RuntimeError(f"GetTokenInformation class={info_class} wrong size={required.value} expected={size}")
    return out.value


def token_gate(expected):
    if os.name!="nt" or c.sizeof(c.c_void_p)!=8:
        raise RuntimeError("Windows x64 Python required")
    adv=c.WinDLL("advapi32.dll",use_last_error=True,winmode=0x800)
    k=c.WinDLL("kernel32.dll",use_last_error=True,winmode=0x800)
    close=api(k,"CloseHandle",w.BOOL,[w.HANDLE])
    thread=api(k,"GetCurrentThread",w.HANDLE,[])
    process=api(k,"GetCurrentProcess",w.HANDLE,[])
    open_thread=api(adv,"OpenThreadToken",w.BOOL,[w.HANDLE,w.DWORD,w.BOOL,c.POINTER(w.HANDLE)])
    open_process=api(adv,"OpenProcessToken",w.BOOL,[w.HANDLE,w.DWORD,c.POINTER(w.HANDLE)])
    info=api(adv,"GetTokenInformation",w.BOOL,[w.HANDLE,c.c_int,c.c_void_p,w.DWORD,c.POINTER(w.DWORD)])
    convert=api(adv,"ConvertSidToStringSidW",w.BOOL,[c.c_void_p,c.POINTER(c.c_void_p)])
    free=api(k,"LocalFree",c.c_void_p,[c.c_void_p])
    class SAA(c.Structure):
        _fields_=[("sid",c.c_void_p),("attributes",w.DWORD)]
    t=w.HANDLE()
    if open_thread(thread(),8,True,c.byref(t)):
        close(t)
        raise RuntimeError("Thread impersonation refused")
    if c.get_last_error()!=1008 or not open_process(process(),8,c.byref(t)):
        raise RuntimeError("Token not verifiable")
    def sid(p):
        out=c.c_void_p()
        if not p or not convert(p,c.byref(out)):
            raise RuntimeError("SID decode failed")
        try:return c.wstring_at(out)
        finally:free(out)
    def get(n):
        size=w.DWORD()
        ok=info(t,n,None,0,c.byref(size))
        if ok or c.get_last_error()!=122 or not 0<size.value<=262144:
            raise RuntimeError("Unknown token response")
        b=c.create_string_buffer(size.value)
        if not info(t,n,b,size.value,c.byref(size)):
            raise RuntimeError("Token query failed")
        return b
    try:
        user_buf, integrity_buf=get(1),get(25)
        user=sid(SAA.from_buffer_copy(user_buf).sid)
        integ=sid(SAA.from_buffer_copy(integrity_buf).sid)
        elevated=query_token_dword(info,t,TOKEN_ELEVATION)
        primary=query_token_dword(info,t,TOKEN_TYPE)==1
        groups=get(2)
        count=w.DWORD.from_buffer_copy(groups).value
        offset=c.alignment(SAA)
        if offset+count*c.sizeof(SAA)>len(groups):
            raise RuntimeError("Token group bounds")
        admin=any(sid(SAA.from_buffer_copy(groups,offset+i*c.sizeof(SAA)).sid)=="S-1-5-32-544"
                  for i in range(count))
        class Luid(c.Structure):
            _fields_=[("low",w.DWORD),("high",w.LONG)]
        class Priv(c.Structure):
            _fields_=[("id",Luid),("flags",w.DWORD)]
        look=api(adv,"LookupPrivilegeValueW",w.BOOL,[w.LPCWSTR,w.LPCWSTR,c.POINTER(Luid)])
        sensitive=set()
        for name in ("SeDebugPrivilege","SeTcbPrivilege","SeBackupPrivilege","SeRestorePrivilege",
                     "SeTakeOwnershipPrivilege","SeImpersonatePrivilege","SeAssignPrimaryTokenPrivilege",
                     "SeLoadDriverPrivilege"):
            v=Luid()
            if not look(None,name,c.byref(v)):raise RuntimeError("Privilege map unknown")
            sensitive.add((v.low,v.high))
        priv=get(3)
        qty=w.DWORD.from_buffer_copy(priv).value
        if 4+qty*c.sizeof(Priv)>len(priv):raise RuntimeError("Privilege bounds")
        present=any((v.id.low,v.id.high) in sensitive for v in
                    (Priv.from_buffer_copy(priv,4+i*c.sizeof(Priv)) for i in range(qty)))
        if user!=expected or integ!="S-1-16-8192" or elevated or not primary or admin or present:
            raise RuntimeError("W07Runner primary non-admin medium token not proven")
        return {"exact_runner_sid":True,"thread_impersonation":False,
                "non_elevated":True,"medium_integrity":True,"admin_sid_present":False,
                "sensitive_privilege_present":False}
    finally: close(t)

def main():
    base=pathlib.Path(__file__).resolve().parent
    meta=json.loads((base/"prep.json").read_text(encoding="utf-8-sig"))
    if meta.get("schema")!="W07_SYNTHETIC_PREP_V1" or not meta.get("provisioned_only"):
        raise RuntimeError("Approved preparation manifest required")
    expected=meta.get("runner_sid","")
    if not re.fullmatch(r"S-1-5-21-(?:[0-9]+-){3}[0-9]+",expected):raise RuntimeError("Missing approved runner SID")
    checks=token_gate(expected)
    root=base.parent
    scratch=(root/"scratch").resolve(strict=True)
    if (not root.name.startswith("DistillFlow-W07-Synthetic-") or scratch.parent!=root or
            scratch.name!="scratch" or base.name!="input" or
            pathlib.Path(meta.get("scratch","")).resolve(strict=True)!=scratch):
        raise RuntimeError("Scratch boundary unverified")
    for n,d in PINS.items():
        p=base/n
        if p.resolve(strict=True)!=p or sha(p)!=d:raise RuntimeError("Kit digest mismatch: "+n)
    env=os.environ.copy()
    env.update(TMP=str(scratch),TEMP=str(scratch),TMPDIR=str(scratch))
    boot=("import pathlib,runpy,sys,tempfile; "
          "want=pathlib.Path(sys.argv[1]).resolve(strict=True); "
          "actual=pathlib.Path(tempfile.gettempdir()).resolve(strict=True); "
          "sys.exit('Wrong synthetic scratch') if actual!=want else None; "
          "script=sys.argv[2]; sys.argv=[script]; runpy.run_path(script,run_name='__main__')")
    result=subprocess.run([sys.executable,"-I","-B","-c",boot,str(scratch),str(base/"run_file_test.py")],
        cwd=scratch,env=env,capture_output=True,text=True,encoding="utf-8",errors="replace")
    if result.returncode:
        sys.stderr.write(result.stderr[-2000:])
        print(json.dumps(dict(test_exit=result.returncode,token=checks,
              status="HOLD_NO_RETRY",scope="SYNTHETIC_ONLY")))
        raise SystemExit(1)
    result_doc=json.loads(result.stdout)
    if result_doc.get("BR004")!="PASS" or result_doc.get("real_independence_or_etw") is not False:
        raise RuntimeError("Expected ordinary synthetic receipt not produced")
    print(json.dumps(dict(test_exit=0,token=checks,result=result_doc,
        verified_kit_member_sha256=PINS,independent_domain_proven=False)))

if __name__=="__main__":
    main()
