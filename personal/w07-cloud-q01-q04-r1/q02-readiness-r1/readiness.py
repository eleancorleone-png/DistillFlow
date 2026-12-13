"""Q02 bounded inventory of a fixed consumer surface; no trace calls or host CLI."""
import ctypes as c
import hashlib,json,os,re,sys

BASIS={
 "49151720078":"4827724941951b9b4975c801e53f8343af7ff8ec22f7550e67d4f564c6fcf23b",
 "49154176572":"bf1b7268bdfe83d06c9bf85ba746a52808beb11bf7a737284097ab631130244e",
 "49149590512":"4aea3c5d7a535d41b36fb2a4d99e4645fdcc6fd7a3a103dc6c210bdcc712badb"}
TARGETS={
 "sechost.dll":("OpenTraceFromFile","OpenTraceFromBufferStream",
                "ProcessTraceAddBufferToBufferStream","ProcessTrace","CloseTrace"),
 "tdh.dll":("TdhGetManifestEventInformation",),
 "kernel32.dll":("GetFileInformationByHandleEx","ReOpenFile")}
API={dll+"!"+name for dll,group in TARGETS.items() for name in group}
HOLD=dict(gate="HOLD_SOURCE_SCOPE",allow_capture=False,acceptance=False,
          kernel="not_run",tdh_query="not_run",authenticated=False,source_proven=False,
          handle_identity="unverified",sdk="not_checked",auto_retry=False)
def need(x):
    if not x: raise ValueError("outside_contract")
def wire(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode("ascii")

def surface():
    # Calling process only. No addresses, tokens, file names or machine identifiers leave.
    need(sys.platform=="win32")
    k=c.WinDLL("kernel32.dll",winmode=0x800)
    proc=k.GetCurrentProcess
    proc.argtypes=[]
    proc.restype=c.c_void_p
    machine=k.IsWow64Process2
    machine.argtypes=[c.c_void_p,c.POINTER(c.c_ushort),c.POINTER(c.c_ushort)]
    machine.restype=c.c_int
    pm,nm=c.c_ushort(),c.c_ushort()
    need(machine(proc(),c.byref(pm),c.byref(nm)))
    addr=k.GetProcAddress
    addr.argtypes=[c.c_void_p,c.c_char_p]
    addr.restype=c.c_void_p
    exports={}
    for dll,names in TARGETS.items():
        try:
            module=c.WinDLL(dll,winmode=0x800) # LOAD_LIBRARY_SEARCH_SYSTEM32
        except OSError:
            module=None
        for name in names:
            exports[dll+"!"+name]=("dll_unavailable" if module is None else
                "present" if addr(module._handle,name.encode("ascii")) else "export_unavailable")
    return dict(version_log=list(sys.getwindowsversion()[:3]),pointer_bytes=c.sizeof(c.c_void_p),
                process_machine=pm.value,native_machine=nm.value,exports=exports)

def compare(raw,domain,attempt,program):
    """Pins from independent caller, NOT the supplied record. No authenticated admission."""
    out=dict(HOLD,comparison="invalid_or_unavailable")
    try:
        need(type(raw) is bytes and 0<len(raw)<=4096)
        obj=json.loads(raw.decode("ascii"))
        need(type(obj) is dict and wire(obj)==raw and set(obj)=={
            "schema","domain","attempt","program_sha256","basis","surface"})
        need(type(domain) is str and domain in ("hosted_r1","future_owner_readonly_r1"))
        need(type(attempt) is str and re.fullmatch("[0-9a-f]{32}",attempt) and int(attempt,16))
        need(type(program) is str and re.fullmatch("[0-9a-f]{64}",program) and int(program,16))
        need(obj["schema"]=="DF-Q02-CAPS-1" and obj["domain"]==domain and
             obj["attempt"]==attempt and obj["program_sha256"]==program and obj["basis"]==BASIS)
        d=obj["surface"]
        need(type(d) is dict and set(d)=={"version_log","pointer_bytes","process_machine","native_machine","exports"})
        v=d["version_log"]
        need(type(v) is list and len(v)==3 and all(type(x) is int and 0<=x<65536 for x in v))
        need(v[0]>0 and v[2]>0)
        need(type(d["pointer_bytes"]) is int and d["pointer_bytes"] in (4,8))
        need(all(type(d[k]) is int and 0<=d[k]<=65535 for k in ("process_machine","native_machine")))
        exp=d["exports"]
        need(type(exp) is dict and set(exp)==API and
             all(x in ("present","export_unavailable","dll_unavailable") for x in exp.values()))
        for dll,names in TARGETS.items():
            need(sum(exp[dll+"!"+n]=="dll_unavailable" for n in names) in (0,len(names)))
        missing=sorted(k for k in exp if exp[k]!="present")
        amd64=(d["pointer_bytes"],d["process_machine"],d["native_machine"])==(8,0,0x8664)
        reason=("different_abi" if not amd64 else "missing_exports" if missing else
                "recheck_build" if v!=[10,0,26100] else "fixed_exports_only")
        out.update(comparison=reason,unavailable=missing,same_logged_build=v==[10,0,26100],
                   native_x64_reported=amd64,report_sha256=hashlib.sha256(raw).hexdigest())
    except (ValueError,TypeError,OverflowError,RecursionError):
        pass
    return out

def main():
    need(sys.argv[1:]==["--hosted-r1"] and sys.platform=="win32")
    need(os.getenv("GITHUB_REPOSITORY")=="eleancorleone-png/DistillFlow" and
         os.getenv("GITHUB_REF")=="refs/heads/personal/w07-cloud-q01-q04-r1" and
         os.getenv("GITHUB_RUN_ATTEMPT")=="1" and os.getenv("RUNNER_ENVIRONMENT")=="github-hosted")
    attempt=os.environ["Q02_ATTEMPT"]
    program=os.environ["Q02_PROGRAM"]
    raw=wire(dict(schema="DF-Q02-CAPS-1",domain="hosted_r1",attempt=attempt,
                  program_sha256=program,basis=BASIS,surface=surface()))
    result=compare(raw,"hosted_r1",attempt,program)
    print("DF_Q02_READINESS_RESULT "+wire(dict(result,manifest=raw.decode("ascii"),
          original_host="not_run",run=os.environ["GITHUB_RUN_ID"],sha=os.environ["GITHUB_SHA"])).decode("ascii"))
    return 0 if result["comparison"]=="fixed_exports_only" else 1

if __name__=="__main__": raise SystemExit(main())
