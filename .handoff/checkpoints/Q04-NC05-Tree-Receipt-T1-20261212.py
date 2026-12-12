"""Q04 NC05 T1: synthetic trace consistency only. Python >=3.10, stdlib.
No launcher, no native handles or private C frames serialized. No network or
filesystem access. In-memory semantic labels are NOT evidence. All paths HOLD.
Run python -I -B <this_file>; self-check success exits 79; internal failure 64.
This does NOT replace NC05 slot checks, image provenance, continuous custody,
WRITE_RESTRICTED validation, or authorization. It rejects early exit profiles;
normal terminal and owned expiry recovery are separate examples, not retries.
Refs: https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects
https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-jobobject_basic_accounting_information
"""
from json import dumps

PINS = (
    "3f7e0195c7cf8ebb94f86e1b9a4e209b2165d391f96a9250d0e3e3d27188fd0e", # H2a header
    "7a39d44a16836101bc69c067d5923156d8208e6e7bed1aff423e1f354dea73fb", # D1a
    "e383f5ffc10c254ecb92b3a1c390e287d5b3f3597370c9575e353a4cdf4324cd", # Exec R1
    "2455271919b4c674fef8ec9ead7a1f4febb64a83974ceac6a0520ded9df4599c", # owner intake R1
)
S = 10**9
LIMIT = (1 << 64) - 1


def _fixed(x, y):
    # Unlike ==, do not accept bool for int, int for float, list for tuple.
    if type(x) is not type(y):
        return False
    if type(y) is tuple:
        return len(x) == len(y) and all(_fixed(a,b) for a,b in zip(x,y))
    return x == y


def _uint(x):
    return type(x) is int and 0 < x <= LIMIT


def _check(t):
    # Internal shape for fixed synthetic fixture, not an untrusted parser.
    if type(t) is not dict or set(t) != {"base","window","cuts","terminal"}:
        return "shape"
    base = ("synthetic_only", PINS, "fixture-boot-A", "fixture-attempt-A",
            "fixture-observer", "fixture-executor", "fixture-Job", "fixture-root")
    if not _fixed(t["base"],base):
        return "binding"
    if type(t["window"]) is not tuple or len(t["window"]) != 2:
        return "window"
    issue, deadline = t["window"]
    if not (_uint(issue) and _uint(deadline) and 10*S < deadline-issue <= 30*S):
        return "window"
    cuts = t["cuts"]
    if type(cuts) is not tuple or len(cuts) != 3:
        return "generation"
    prior = ()
    prev = issue
    for g, cut in enumerate(cuts,1):
        if type(cut) is not tuple or len(cut) != 5:
            return "cut"
        first, before, members, after, last = cut
        if not (_uint(first) and _uint(last) and prev <= first <= last < deadline-10*S):
            return "reserve"
        prev = last
        # Written out: job binding, active process limit, exact two flags,
        # TotalProcesses, ActiveProcesses, TotalTerminatedProcesses.
        job = (base[6], 3, ("ACTIVE_PROCESS","KILL_ON_JOB_CLOSE"), g, g, 0)
        if not (_fixed(before,job) and _fixed(after,job)):
            return "job"
        if type(members) is not tuple or len(members) != g:
            return "count"
        if not _fixed(members[:-1],prior):
            return "prefix"
        seen = set()
        for index, m in enumerate(members,1):
            if type(m) is not tuple or len(m) != 7:
                return "member"
            pid,birth,token,modified,member_index,job_id,diagnostic = m
            if not all(_uint(x) for x in (pid,birth,token,modified)) or pid > 0xffffffff or pid in seen:
                return "identity"
            seen.add(pid)
            if not _fixed((member_index,job_id,diagnostic),
                          (index,base[6],("held_live_member","D1_METADATA_ONLY_HOLD",0,"AMD64"))):
                return "metadata"
        prior = members
    final = t["terminal"]
    if type(final) is not tuple or len(final) != 5:
        return "terminal"
    at, mode, stops, exits, final_job = final
    if not _uint(at) or not prev <= at <= deadline:
        return "reap_time"
    if _fixed(mode,"normal"):
        if not _fixed(stops,()):
            return "unexpected_stop"
    elif _fixed(mode,"timed_cleanup"):
        if not _fixed(stops,("owned_stop",base[6],deadline-10*S)) or at < deadline-10*S:
            return "missing_stop"
    else:
        return "mode"
    # Process handles signaled, not Job handle or completion port alone.
    if not _fixed(exits,tuple((m[0],m[1],"process_handle_signaled","process_refs_released") for m in prior)):
        return "exits"
    # Observe all process exits, record identities and release process references
    # BEFORE final accounting. Keep the independently held Job for this readback.
    # TotalTerminatedProcesses counts limit violations, not ordinary exits.
    if not _fixed(final_job,(base[6],3,0,0,"admission_closed","observer_readback")):
        return "terminal_accounting"
    return "synthetic_shape_only"


def report(t):
    return {"diagnostic":_check(t), "activation":79, "native":"not_run",
            "synthetic_only":True, "admission":False, "personal_acceptance":False,
            "formal_acceptance":False}


def fixture():
    job = "fixture-Job"
    cuts = []
    members = ()
    for g in (1,2,3):
        acc = (job,3,("ACTIVE_PROCESS","KILL_ON_JOB_CLOSE"),g,g,0)
        members += ((100+g,200+g,300+g,400+g,g,job,
                     ("held_live_member","D1_METADATA_ONLY_HOLD",0,"AMD64")),)
        cuts.append((g*S,acc,members,acc,g*S+1))
    end = (4*S,"normal",(),tuple((m[0],m[1],"process_handle_signaled","process_refs_released") for m in members),
           (job,3,0,0,"admission_closed","observer_readback"))
    return {"base":("synthetic_only",PINS,"fixture-boot-A","fixture-attempt-A",
                   "fixture-observer","fixture-executor",job,"fixture-root"),
            "window":(S,31*S),"cuts":tuple(cuts),"terminal":end}


def edit(x,path,value):
    if not path:
        return value
    i = path[0]
    replacement = edit(x[i],path[1:],value)
    if type(x) is dict:
        return {**x,i:replacement}
    return x[:i]+(replacement,)+x[i+1:]


def selfcheck():
    t = fixture()
    timed = {**t,"terminal":(22*S,"timed_cleanup",("owned_stop","fixture-Job",21*S),*t["terminal"][3:])}
    cases = [
        (("base",0),"actual_run"),(("base",1,0),"unbound"),(("base",2),"changed"),
        (("base",3),"other"),(("base",4),"fixture-executor"),(("window",0),0),
        (("window",0),True),(("window",1),31*S+1),(("window",1),11*S),
        (("cuts",),t["cuts"][:2]),(("cuts",1,0),S),(("cuts",2,4),21*S),
        (("cuts",2,2,0,1),888),(("cuts",2,2,1,2),888),(("cuts",2,2,1,3),888),
        (("cuts",2,2,2,0),101),(("cuts",2,2,2,0),2**32),(("cuts",2,2,2,5),"other"),
        (("cuts",2,2,2,6,2),False),(("cuts",2,2,2,6,2),1),
        (("terminal",0),31*S+1),(("terminal",1),"timed_cleanup"),
        (("terminal",3,0,2),"job_signaled"),(("terminal",3,1,2),"port_notification"),
        (("terminal",3,2,1),202),(("terminal",4,0),"other"),(("terminal",4,1),4),
        (("terminal",3,1,3),"process_refs_retained"),(("terminal",4,2),1),(("terminal",4,3),3),(("terminal",4,5),"self_report")
    ]
    for i in range(3):
        for cut in (1,3):
            for index, bad in enumerate(("other",4,("ACTIVE_PROCESS",),7,0,1)):
                cases.append((("cuts",i,cut,index),bad))
    counterexamples = [edit(t,p,b) for p,b in cases]
    counterexamples += [edit(timed,("terminal",2,1),"other"),
                        edit(timed,("terminal",0),5*S),{**t,"authority":"granted"}]
    for obj in (t,timed,*counterexamples):
        r=report(obj)
        if r["activation"]!=79 or r["admission"] or r["formal_acceptance"] or r["personal_acceptance"]:
            raise AssertionError("activation")
        if (r["diagnostic"]=="synthetic_shape_only") != (obj is t or obj is timed):
            raise AssertionError("diagnostic")
    return {"positive":2,"negative":len(counterexamples),"native":"not_run","activation":79}


if __name__ == "__main__":
    try:
        print(dumps(selfcheck(),sort_keys=True))
    except Exception:
        raise SystemExit(64)
    raise SystemExit(79)
