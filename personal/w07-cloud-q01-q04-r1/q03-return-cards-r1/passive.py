"""Read-only Q03 card. Python -I -B. No ETW calls, file writes, uploads, or subprocesses."""
from pathlib import Path
import struct,sys,hashlib,json
PIN={'FILE':'aaa6c57feb81b80257dfdf49bb73d3a3ae3f5b1dedddec19daccd591875e0169',
     'RT':'8296658e49687d301c860ee1705daa498b101700f9b5e108e47d115441f54509'}
def guard(c):
    if not c: raise ValueError('HOLD')
def main(args):
    guard(len(args) in [1,2] and args[0] in PIN)
    k=args[0]
    d=json.loads(Path(__file__).with_name('pins.json').read_text('ascii'))[k]
    guard(d['workflow_sha256']==PIN[k] and not d['original_run_authorized'])
    r=dict(lane=k,source_commit=d['commit'],reference_build=26100,
           workflow_readback='not_supplied',system=sys.platform,
           python=list(sys.version_info[:3]),process_bits=struct.calcsize('P')*8,
           native_machine='unverified',etw_called=False,source_permissions_verified=False,
           one_shot_grant_verified=False,acquire=False,retry=False,decision='HOLD')
    if len(args)==2:
        guard(args[1]=='--verify-workflow-stdin')
        raw=sys.stdin.buffer.read(65537)
        guard(len(raw)<=65536 and hashlib.sha256(raw).hexdigest()==PIN[k])
        guard(hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==d['blob'])
        r['workflow_readback']='pinned_workflow_bytes_match_only'
    if sys.platform=='win32':
        import ctypes as c
        dll=c.WinDLL('kernel32.dll',winmode=0x800)
        get=dll.GetCurrentProcess
        get.restype=c.c_void_p;get.argtypes=[]
        wow=dll.IsWow64Process2
        u=c.c_ushort;p=c.POINTER(u);proc,host=u(),u()
        wow.argtypes=[c.c_void_p,p,p];wow.restype=c.c_int
        guard(wow(get(),c.byref(proc),c.byref(host)))
        hz=c.c_longlong()
        f=dll.QueryPerformanceFrequency
        f.restype=c.c_int;f.argtypes=[c.POINTER(c.c_longlong)]
        guard(f(c.byref(hz)) and hz.value>0)
        build=sys.getwindowsversion().build
        r.update(native_machine=host.value,process_machine=proc.value,
                 native_x64=host.value==0x8664 and proc.value==0 and r['process_bits']==64,
                 qpc_frequency=hz.value,reported_build=build,build_matches_reference=build==26100)
    print(json.dumps(r,sort_keys=True))
if __name__=='__main__':
    try:main(sys.argv[1:])
    except (OSError,ValueError,KeyError,AttributeError,TypeError):
        print('{"decision":"HOLD","reason":"input_or_capability_unverified","acquire":false}')
        raise SystemExit(2)
