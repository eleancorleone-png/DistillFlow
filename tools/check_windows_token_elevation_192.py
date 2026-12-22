import ctypes as c, ctypes.wintypes as w, json, sys
k=c.WinDLL("kernel32",use_last_error=True)
a=c.WinDLL("advapi32",use_last_error=True)
k.GetCurrentProcess.restype=w.HANDLE
k.CloseHandle.argtypes=[w.HANDLE]; k.CloseHandle.restype=w.BOOL
a.OpenProcessToken.argtypes=[w.HANDLE,w.DWORD,c.POINTER(w.HANDLE)];a.OpenProcessToken.restype=w.BOOL
a.GetTokenInformation.argtypes=[w.HANDLE,c.c_int,c.c_void_p,w.DWORD,c.POINTER(w.DWORD)];a.GetTokenInformation.restype=w.BOOL
a.ConvertSidToStringSidW.argtypes=[c.c_void_p,c.POINTER(c.c_wchar_p)];a.ConvertSidToStringSidW.restype=w.BOOL
k.LocalFree.argtypes=[c.c_void_p];k.LocalFree.restype=c.c_void_p
a.GetSidSubAuthorityCount.argtypes=[c.c_void_p];a.GetSidSubAuthorityCount.restype=c.POINTER(c.c_ubyte)
a.GetSidSubAuthority.argtypes=[c.c_void_p,w.DWORD];a.GetSidSubAuthority.restype=c.POINTER(w.DWORD)
class Elevation(c.Structure):
    _fields_=[("TokenIsElevated",w.DWORD)]
def sized(h, info):
    n=w.DWORD()
    c.set_last_error(0)
    ok=a.GetTokenInformation(h,info,None,0,c.byref(n));err=c.get_last_error()
    if ok or err!=122 or not 0<n.value<=65536: raise RuntimeError(f"VARIABLE_{info}_{err}")
    buf=c.create_string_buffer(n.value); out=w.DWORD()
    c.set_last_error(0)
    if not a.GetTokenInformation(h,info,buf,n.value,c.byref(out)) or out.value!=n.value: raise RuntimeError(f"VARIABLE_READ_{info}_{c.get_last_error()}")
    return buf
def sid(buf):
    p=c.cast(buf,c.POINTER(c.c_void_p))[0]
    s=c.c_wchar_p()
    if not a.ConvertSidToStringSidW(p,c.byref(s)): raise RuntimeError("SID")
    try: return s.value
    finally: k.LocalFree(c.cast(s,c.c_void_p))
def integrity(buf):
    p=c.cast(buf,c.POINTER(c.c_void_p))[0]
    cnt=a.GetSidSubAuthorityCount(p)[0]
    if not cnt: raise RuntimeError("INTEGRITY")
    return a.GetSidSubAuthority(p,cnt-1)[0]
def main():
    h=w.HANDLE()
    if not a.OpenProcessToken(k.GetCurrentProcess(),8,c.byref(h)): raise RuntimeError("OPEN_TOKEN")
    try:
        user=sized(h,1); level=sized(h,25)
        n=w.DWORD();c.set_last_error(0)
        probe_ok=bool(a.GetTokenInformation(h,20,None,0,c.byref(n)));probe_error=c.get_last_error()
        # A diagnostic only; the original error is not whitelisted as success.
        e=Elevation();out=w.DWORD();c.set_last_error(0)
        if not a.GetTokenInformation(h,20,c.byref(e),c.sizeof(e),c.byref(out)):
            raise RuntimeError(f"FIXED_ELEVATION_{c.get_last_error()}")
        if out.value!=c.sizeof(e) or c.sizeof(e)!=4 or e.TokenIsElevated not in (0,1):
            raise RuntimeError("FIXED_ELEVATION_SHAPE")
        match=sid(user)==sys.argv[1];rid=integrity(level)
        ordinary=match and rid==8192 and e.TokenIsElevated==0
        control= sys.argv[2]
        if not match or (control=="ordinary" and not ordinary) or (control=="elevated" and (ordinary or rid<12288 or e.TokenIsElevated!=1)):
            raise RuntimeError("CONTROL_MISMATCH")
        print(json.dumps(dict(control=control,sid_match=match,integrity_rid=rid,zero_length_probe_ok=probe_ok,zero_length_probe_error=probe_error,reported_length=n.value,fixed_return_length=out.value,elevated=e.TokenIsElevated,ordinary_admitted=ordinary),sort_keys=True))
    finally: k.CloseHandle(h)
if __name__=="__main__": main()
