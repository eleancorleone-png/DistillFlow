"""External x64 Windows supervisor for one disposable hosted witness."""
import _winapi as win
import ctypes as c
from ctypes import wintypes as w
import os
import subprocess
import sys
import time

kernel = c.WinDLL("kernel32", use_last_error=True)
def api(name, result, *args):
    fn = getattr(kernel, name)
    fn.restype, fn.argtypes = result, args
    return fn

class Basic(c.Structure):
    _fields_ = [("process_time", c.c_int64), ("job_time", c.c_int64),
                ("flags", w.DWORD), ("minimum", c.c_size_t), ("maximum", c.c_size_t),
                ("active_limit", w.DWORD), ("affinity", c.c_size_t),
                ("priority", w.DWORD), ("scheduling", w.DWORD)]

class Extended(c.Structure):
    _fields_ = [("basic", Basic), ("io", c.c_uint64*6), ("memory", c.c_size_t*4)]

class Accounting(c.Structure):
    _fields_ = [("times", c.c_int64*4), ("faults", w.DWORD), ("total", w.DWORD),
                ("active", w.DWORD), ("terminated", w.DWORD)]

create = api("CreateJobObjectW", w.HANDLE, c.c_void_p, w.LPCWSTR)
configure = api("SetInformationJobObject", w.BOOL, w.HANDLE, c.c_int, c.c_void_p, w.DWORD)
assign = api("AssignProcessToJobObject", w.BOOL, w.HANDLE, w.HANDLE)
resume = api("ResumeThread", w.DWORD, w.HANDLE)
terminate = api("TerminateJobObject", w.BOOL, w.HANDLE, w.UINT)
query = api("QueryInformationJobObject", w.BOOL, w.HANDLE, c.c_int, c.c_void_p, w.DWORD, c.c_void_p)

def require(ok):
    if not ok:
        raise RuntimeError("SUPERVISION_HOLD")

def supervise(script, public_args, seconds, env, *, require_natural_zero=False):
    # Only the trusted test runner supplies the fixed script and public switches.
    require(c.sizeof(Extended)==144 and 0 < seconds <= 900 and script.is_absolute())
    deadline = time.monotonic() + seconds
    job = create(None, None)
    require(job)
    proc = thread = None
    assigned = False
    result = 74
    try:
        limits = Extended()
        limits.basic.flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        require(configure(job, 9, c.byref(limits), c.sizeof(limits)))
        cmd = subprocess.list2cmdline([sys.executable, "-I", "-B", "-S", str(script), *public_args])
        proc, thread, _, _ = win.CreateProcess(sys.executable, cmd, None, None, False,
            0x08000004, env, str(script.parent), subprocess.STARTUPINFO())
        # No worker instructions run before containment. No breakaway or fallback.
        require(assign(job, proc))
        assigned = True
        require(time.monotonic() < deadline and resume(thread)==1)
        delay = max(0, int((deadline-time.monotonic())*1000))
        status = win.WaitForSingleObject(proc, delay)
        require(status in (0,258))
        if status == 0:
            result = win.GetExitCodeProcess(proc)
        if require_natural_zero:
            if status != 0:
                raise RuntimeError("NATURAL_JOB_EXIT_UNKNOWN")
            # Observe natural drain separately; existing bounded forced
            # cleanup below still runs on every exit or interrupted wait.
            natural = Accounting()
            natural_end = min(deadline, time.monotonic() + 3)
            while True:
                if not query(job, 1, c.byref(natural), c.sizeof(natural), None):
                    raise RuntimeError("NATURAL_JOB_EXIT_UNKNOWN")
                if natural.active == 0 and natural.total > 0:
                    break
                if time.monotonic() >= natural_end:
                    raise RuntimeError("NATURAL_JOB_EXIT_UNKNOWN")
                time.sleep(.01)
    finally:
        try:
            if proc is not None:
                if assigned:
                    require(terminate(job,74))
                else:
                    win.TerminateProcess(proc,74)
                end = time.monotonic()+3
                require(win.WaitForSingleObject(proc,2000)==0)
                stats = Accounting()
                while True:
                    require(query(job,1,c.byref(stats),c.sizeof(stats),None))
                    if stats.active==0:
                        break
                    require(time.monotonic()<end)
                    time.sleep(.01)
        finally:
            for handle in (job,thread,proc):
                if handle is not None:
                    win.CloseHandle(handle)
    return result, stats.total, stats.active
