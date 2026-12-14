import ctypes as c
from ctypes import wintypes as w
import importlib.util, json, pathlib, sys
p=pathlib.Path(sys.argv[1])
spec=importlib.util.spec_from_file_location('gate_candidate',p)
m=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
passed=[]
def check(x,n):
    assert x,n
    passed.append(n)
def fake(ok, value, returned, error=0):
    def call(token, cls, out, n, length):
        assert token==99 and cls in (8,20) and n==4
        c.cast(out,c.POINTER(w.DWORD)).contents.value=value
        c.cast(length,c.POINTER(w.DWORD)).contents.value=returned
        c.set_last_error(error)
        return ok
    return call
def rejected(f,match,label):
    try: m.query_token_dword(f,99,20)
    except RuntimeError as e: check(match in str(e),label)
    else: raise AssertionError(label)
check(m.query_token_dword(fake(1,0,4),99,20)==0,'elevation_zero')
check(m.query_token_dword(fake(1,1,4),99,20)==1,'elevation_nonzero_preserved')
check(m.query_token_dword(fake(1,7,4),99,20)==7,'elevation_other_nonzero_preserved')
check(m.query_token_dword(fake(1,1,4),99,8)==1,'primary_value')
check(m.query_token_dword(fake(1,2,4),99,8)==2,'impersonation_value_not_coerced')
for err in (5,87,122): rejected(fake(0,0,4,err),f'win32={err}',f'false_{err}_rejected')
for n in (0,3,8): rejected(fake(1,0,n),f'wrong size={n}',f'invalid_length_{n}')
k=c.WinDLL('kernel32.dll',use_last_error=True,winmode=0x800)
a=c.WinDLL('advapi32.dll',use_last_error=True,winmode=0x800)
def api(d,name,res,args):
    f=getattr(d,name);f.restype=res;f.argtypes=args;return f
current=api(k,'GetCurrentProcess',w.HANDLE,[])
close=api(k,'CloseHandle',w.BOOL,[w.HANDLE])
open_p=api(a,'OpenProcessToken',w.BOOL,[w.HANDLE,w.DWORD,c.POINTER(w.HANDLE)])
info=api(a,'GetTokenInformation',w.BOOL,[w.HANDLE,w.DWORD,c.c_void_p,w.DWORD,c.POINTER(w.DWORD)])
t=w.HANDLE()
if not open_p(current(),8,c.byref(t)): raise c.WinError(c.get_last_error())
try:
    elev=m.query_token_dword(info,t,20)
    typ=m.query_token_dword(info,t,8)
    length=w.DWORD()
    c.set_last_error(0)
    old_ok=info(t,20,None,0,c.byref(length))
    old_error=c.get_last_error()
    check(typ==1,'native_primary')
    check(elev!=0,'native_admin_reports_elevated')
finally: close(t)
try: m.token_gate('S-1-5-21-0-0-0-0')
except RuntimeError as e: check('primary non-admin medium token not proven' in str(e),'native_full_gate_denies_admin_and_wrong_sid')
else: raise AssertionError('admin accepted')
print(json.dumps(dict(unit_and_native_checks=passed,native_elevation=elev,native_type=typ,old_zero_length=dict(ok=bool(old_ok),win32=old_error,length=length.value),actual_runner_run=False,seal_run=False)))
