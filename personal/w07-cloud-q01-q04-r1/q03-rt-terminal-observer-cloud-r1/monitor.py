"""Win64 only. Isolated hosted synthetic provider. Independent wait/read observations,
not independent control or custody. No credential access. Only two ACK bits
can be signalled by the observer; it cannot change the watched objects via the
supplied handles. Fixed event slots last through this single invocation.
https://learn.microsoft.com/en-us/windows/win32/sysinfo/acquiring-high-resolution-time-stamps
https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-getprocessidofthread
https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-waitforsingleobject
"""
import ctypes as C, os, sys, subprocess as sp, time, re, json, threading, queue
from pathlib import Path
H,D,I=C.c_void_p,C.c_uint32,C.c_int
K=C.WinDLL('kernel32',use_last_error=True)
def api(name,res,*args):
    f=getattr(K,name); f.argtypes=args; f.restype=res
    return f
def require(b, reason):
    if not b: raise RuntimeError('HOLD '+reason+' last_error_snapshot='+str(C.get_last_error()))
wait=api('WaitForSingleObject',D,H,D)
close=api('CloseHandle',I,H)
signal=api('SetEvent',I,H)
qpc=api('QueryPerformanceCounter',I,C.POINTER(C.c_longlong))
freq=api('QueryPerformanceFrequency',I,C.POINTER(C.c_longlong))
def counter(f=qpc):
    x=C.c_longlong()
    require(f(C.byref(x)) and x.value>0,'QPC')
    return x.value
def observe(pid,tid,bound,received,ack,stopped,proc,worker):
    require(len({bound,received,ack,stopped,proc,worker})==6 and
            api('GetProcessId',D,H)(proc)==pid and os.getpid()!=pid and
            api('GetProcessIdOfThread',D,H)(worker)==pid and
            api('GetThreadId',D,H)(worker)==tid,'identity')
    def live():
        require(wait(proc,0)==258 and wait(worker,0)==258,'not live')
    def exitcode(h,kind):
        x=D()
        require(api('GetExitCode'+kind,I,H,C.POINTER(D))(h,C.byref(x)) and x.value==0,kind+' exit')
        return x.value
    live()
    r=dict(observer=os.getpid(),controller=pid,consumer_thread=tid,frequency=counter(freq),
           qpc_bound=counter(),trusted=False,callback_exit_proven=False)
    require(signal(bound),'bound ACK')
    require(wait(received,14000)==0,'pre-stop signal')
    r['qpc_received']=counter()
    live()
    r['qpc_ack']=counter()
    require(signal(ack),'pre-stop ACK')
    # Simultaneous signals are resolved by index, not by actual OS event time.
    # Receipt ticks are upper observations, not exit times or callback proof.
    wm=api('WaitForMultipleObjects',D,D,C.POINTER(H),I,D)
    pending={'stop_notice':stopped,'consumer_thread':worker,'controller':proc}
    until=time.monotonic()+22
    while pending:
        n=len(pending)
        millis=int((until-time.monotonic())*1000)
        require(millis>0,'deadline')
        j=wm(n,(H*n)(*pending.values()),0,millis)
        require(j<n,'terminal wait')
        label=list(pending)[j]
        r['qpc_observed_'+label]=counter()
        del pending[label]
    r['worker_exit']=exitcode(worker,'Thread')
    r['controller_exit']=exitcode(proc,'Process')
    for h in (bound,received,ack,stopped,proc,worker):require(close(h),'observer close')
    print(json.dumps(r,sort_keys=True),flush=True)

def bootstrap():
    sync,modify=0x100000,2
    owned=[]
    def keep(h):
        require(h,'create/open')
        owned.append(h)
        return h
    def reduced(src,mask):
        h=H()
        me=api('GetCurrentProcess',H)()
        require(api('DuplicateHandle',I,H,H,H,C.POINTER(H),D,I,D)(
            me,src,me,C.byref(h),mask,False,0),'duplicate')
        return keep(h.value)
    def spawn(args,hs):
        si=sp.STARTUPINFO()
        si.lpAttributeList={'handle_list':hs}
        for h in hs:os.set_handle_inheritable(h,True)
        try:
            return sp.Popen(args+list(map(str,hs)),startupinfo=si,close_fds=True,
                            stdout=sp.PIPE,stdin=sp.DEVNULL,stderr=sp.STDOUT,bufsize=0)
        finally:
            for h in hs:os.set_handle_inheritable(h,False)
    ctl=watch=None
    lines=[]
    until=time.monotonic()+47
    def remaining():
        return max(.01,until-time.monotonic())
    try:
        create=api('CreateEventW',H,H,I,I,C.c_wchar_p)
        slots=[keep(create(None,True,False,None)) for _ in range(4)]
        cm=[reduced(h,m) for h,m in zip(slots,(sync,modify,sync,modify))]
        om=[reduced(h,m) for h,m in zip(slots,(modify,sync,modify,sync))]
        ctl=spawn([str(Path('probe.exe').resolve(strict=True))],cm)
        started=queue.Queue(1)
        def read_lines():
            try:
                for _ in range(100):
                    data=ctl.stdout.readline(1024)
                    if not data:break
                    if not data.endswith(b'\n'):break
                    line=data.decode('ascii').strip()
                    lines.append(line)
                    print(line,flush=True)
                    if re.fullmatch('bind_tid=[1-9][0-9]{0,9}',line):started.put_nowait(int(line.split('=')[1]))
            finally:
                if not any(x.startswith('bind_tid=') for x in lines):started.put_nowait(None)
        stream=threading.Thread(target=read_lines,daemon=True)
        stream.start()
        tid=started.get(timeout=12)
        require(tid and ctl.poll() is None,'controller bind')
        # Only this still-live created child and its own announced consumer.
        ph=keep(api('OpenProcess',H,D,I,D)(sync|0x1000,False,ctl.pid))
        th=keep(api('OpenThread',H,D,I,D)(sync|0x800,False,tid))
        require(api('GetProcessIdOfThread',D,H)(th)==ctl.pid and ctl.poll() is None,'foreign thread')
        watch=spawn([sys.executable,'-I','-B',str(Path(__file__).resolve()),'observe',str(ctl.pid),str(tid)],om+[ph,th])
        out,_=watch.communicate(timeout=remaining())
        require(len(out)<=2048,'output bound')
        print('observer_raw='+out.decode('ascii').strip(),flush=True)
        require(ctl.wait(timeout=remaining())==0 and watch.returncode==0,'process status')
        stream.join(timeout=2)
        require(not stream.is_alive() and 1<len(lines)<100,'log')
        r=json.loads(out)
        require(r['observer']==watch.pid and r['consumer_thread']==tid and r['controller']==ctl.pid
                and r['frequency']==counter(freq) and r['trusted'] is False and r['callback_exit_proven'] is False,
                'observer binding')
        def item(name):
            found=re.findall(r'(?:^| )'+name+r'=([0-9]+)(?= |$)',' '.join(lines))
            require(len(found)==1,'field '+name)
            return int(found[0])
        # No cross-thread chronology asserted at +/- one QPC tick.
        for a,b in [(item('qpc_callback'),item('qpc_signal')),
                    (item('qpc_signal'),r['qpc_received']),
                    (r['qpc_ack'],item('qpc_ack_seen')),
                    (item('qpc_stop_end'),r['qpc_observed_stop_notice']),
                    (item('qpc_return'),r['qpc_observed_consumer_thread']),
                    (item('qpc_stop_end'),r['qpc_observed_controller'])]:
            require(a>0 and b-a>1,'ambiguous or reversed observation')
        require(r['qpc_bound']<=r['qpc_received']<=r['qpc_ack'] and
                item('qpc_ack_seen')<=item('qpc_stop_begin'),'handshake')
    finally:
        for h in owned:require(close(h),'bootstrap close')
        for p in (ctl,watch):
            if p is not None and p.poll() is None:p.wait(timeout=remaining())
    print('observed_terminal=1 live_before_stop=1 qualified=0 callback_exit_proven=0',flush=True)

if __name__=='__main__':
    if len(sys.argv)==1:bootstrap()
    elif len(sys.argv)==10 and sys.argv[1]=='observe':observe(*map(int,sys.argv[2:]))
    else:raise SystemExit(79)
