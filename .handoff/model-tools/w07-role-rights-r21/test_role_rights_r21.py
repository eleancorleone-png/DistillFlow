"""Original Windows single-user ordinary-file access observations, never provisioning."""
import ctypes as C
from ctypes import wintypes as W
from dataclasses import replace
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0,str(Path(__file__).resolve().parent))
from role_rights_r21 import (INVALID, Hold, apis, bind, current_token_pin,
                             measure_filesystem_rights, readonly_observer_object)
from held_acl_r20 import sample_held_windows_object

def ok(condition, label):
    if not condition:
        raise AssertionError(label)

def refuted(code, f, *args):
    try:
        f(*args)
    except Hold as e:
        ok(str(e)==code, ("unexpected refusal", str(e)))
    else:
        raise AssertionError("not refused: " + code)

def main():
    k, _ = apis()
    token=current_token_pin()
    ok(re.fullmatch(r"S-1-(?:[0-9]+-)*[0-9]+",token.sid), "expected a native SID")
    open_file=bind(k,"CreateFileW",W.HANDLE,W.LPCWSTR,W.DWORD,W.DWORD,C.c_void_p,W.DWORD,W.DWORD,W.HANDLE)
    close=bind(k,"CloseHandle",W.BOOL,W.HANDLE)
    sysdir=C.create_unicode_buffer(32768)
    systemdir=bind(k,"GetSystemDirectoryW",W.UINT,W.LPWSTR,W.UINT)
    ok(0 < systemdir(sysdir,len(sysdir)) < len(sysdir), "system directory")
    icacls=Path(sysdir.value)/"icacls.exe"

    def fixture_open(p, share, flags=0x00200000):
        h=open_file(str(p),0x20001,share,None,3,flags,None)
        ok(h and h!=INVALID,"fixture open")
        return h

    def acl(p, *args):
        subprocess.run([str(icacls), str(p), *args], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)

    with TemporaryDirectory(prefix="role21_") as tmp:
        p=Path(tmp)/"synthetic.txt"
        p.write_bytes(b"only isolated fixture\n")
        h=fixture_open(p,7)
        try:
            pin=sample_held_windows_object(h)
            normal=measure_filesystem_rights(h,pin,token)
            ok(all(normal[x]=="OPENED" for x in ("read_data","read_control","write_data")),"allow sample")
            refuted("ACTUAL_TOKEN_MISMATCH",measure_filesystem_rights,h,pin,
                    replace(token,elevated=not token.elevated))
            refuted("ACTUAL_TOKEN_MISMATCH",measure_filesystem_rights,h,pin,
                    replace(token,modified_id=(token.modified_id[0],token.modified_id[1] ^ 1)))
            refuted("MUTATION_DENIAL_NOT_OBSERVED",readonly_observer_object,h,pin,token)
        finally:
            ok(close(h),"close ordinary handle")
        directory=fixture_open(Path(tmp),7,0x02200000)
        try:
            refuted("ORDINARY_FILE_REQUIRED",measure_filesystem_rights,directory,
                    sample_held_windows_object(directory),token)
        finally:
            ok(close(directory),"close synthetic directory")
        h=fixture_open(p,1)
        try:
            sharing=measure_filesystem_rights(h,sample_held_windows_object(h),token)
            ok(sharing["write_data"]=="UNKNOWN","sharing is not an access-control denial")
        finally:
            ok(close(h),"close deliberately sharing-restricted handle")
        sid="*"+token.sid
        acl(p,"/deny",sid+":(WD,AD)")
        try:
            h=fixture_open(p,7)
            try:
                denied=measure_filesystem_rights(h,sample_held_windows_object(h),token)
                ok(denied["read_data"]=="OPENED" and denied["write_data"]=="ACCESS_DENIED"
                   and denied["append_data"]=="ACCESS_DENIED","actual deny under current token")
            finally:
                ok(close(h),"close after denial observation")
        finally:
            acl(p,"/remove:d",sid)
        ok(p.read_bytes()==b"only isolated fixture\n","payload changed")
    print(json.dumps({"status":"PASS","host":"WINDOWS_RUNTIME","fixture":"ORDINARY_SYNTHETIC",
        "passed":["actual_token_comparison","modified_token_pin_refused","actual_allow","excess_write_refused",
        "directory_refused","sharing_not_a_deny","actual_file_write_and_append_denied","payload_unchanged"],
        "installed_role":False,"independence_proved":False,"accepted":False},sort_keys=True))

if __name__=="__main__":
    main()
