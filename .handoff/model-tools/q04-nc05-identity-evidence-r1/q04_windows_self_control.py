import ctypes as c, json
from ctypes import wintypes as w
k=c.WinDLL('kernel32',use_last_error=True)
a=c.WinDLL('advapi32',use_last_error=True)
k.GetCurrentProcess.argtypes=[]; k.GetCurrentProcess.restype=w.HANDLE
k.CloseHandle.argtypes=[w.HANDLE]; k.CloseHandle.restype=w.BOOL
compare=c.WinDLL('KernelBase.dll',use_last_error=True).CompareObjectHandles
compare.argtypes=[w.HANDLE,w.HANDLE]; compare.restype=w.BOOL
op=a.OpenProcessToken
op.argtypes=[w.HANDLE,w.DWORD,c.POINTER(w.HANDLE)]; op.restype=w.BOOL
qi=a.GetTokenInformation
qi.argtypes=[w.HANDLE,c.c_int,w.LPVOID,w.DWORD,c.POINTER(w.DWORD)]; qi.restype=w.BOOL
out={'self_only':True}; held=[]
try:
 p=k.GetCurrentProcess()
 for label,rights in [('query_1',8),('query_2',8),('no_query',0)]:
  h=w.HANDLE()
  if not op(p,rights,c.byref(h)):
   out[label]={'token_opened':False,'win32':c.get_last_error()}
   continue
  held.append((label,h))
  v=w.DWORD(); n=w.DWORD()
  ok=bool(qi(h,8,c.byref(v),c.sizeof(v),c.byref(n)))
  out[label]={'token_opened':True,'read_primary':ok and n.value==c.sizeof(v) and v.value==1,'win32':0 if ok else c.get_last_error()}
 d=dict(held)
 out['same_token_object']=bool(compare(d['query_1'],d['query_2'])) if 'query_1' in d and 'query_2' in d else False
finally:
 statuses=[bool(k.CloseHandle(h)) for _,h in held]
 out['all_owned_handles_closed']=bool(statuses) and all(statuses)
print(json.dumps(out,sort_keys=True))
