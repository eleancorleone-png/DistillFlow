"""Read-only SCM access question for this Windows process; never create a service."""
import ctypes as C
from ctypes import wintypes as W
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from role_rights_r21 import apis, bind, current_token_pin, require

def main():
    start = current_token_pin()
    _, a = apis()
    op = bind(a,"OpenSCManagerW",W.HANDLE,W.LPCWSTR,W.LPCWSTR,W.DWORD)
    close = bind(a,"CloseServiceHandle",W.BOOL,W.HANDLE)
    out = {}
    for label, mask in (("connect",1),("create_service_access",2)):
        h = op(None,None,mask)
        if h:
            require(close(h),"SCM_CLOSE_UNKNOWN")
            out[label] = "GRANTED"
        else:
            out[label] = "ACCESS_DENIED" if C.get_last_error()==5 else "UNKNOWN"
    require(start==current_token_pin(),"TOKEN_CUT_CHANGED")
    print(json.dumps({"status":"OBSERVED","host":"WINDOWS_RUNTIME","scope":"CURRENT_TOKEN_LOCAL_SCM",
                      "access":out,"created_service":False,"role_enrollment":False,"accepted":False},
                     sort_keys=True))

if __name__=="__main__":
    main()
