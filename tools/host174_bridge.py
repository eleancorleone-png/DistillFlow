"""One disposable synthetic VS Code MCP owner on the fixed hosted Windows fixture."""
import ctypes
from hashlib import sha256
from importlib.metadata import version
from importlib.util import find_spec
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
from threading import Lock
from time import monotonic

REPO = "eleancorleone-png/DistillFlow"
BRANCH = "refs/heads/work/w09-one-shot-synthetic-vscode-dual-read-174"
PREVIEW = "open-reviewed-revision-result"
GOAL = "Count synthetic lantern tags."
CONFIRMED = ("Keep the north stack first.", "Keep the west stack last.")
EXPECTED = dict(status="LOCAL_PREVIEW_ONLY",current="REVISION",draft_status="UNSENT",
                intent=[dict(role="goal",text=GOAL)]+[dict(role="confirmed",text=x) for x in CONFIRMED])
HEX = re.compile(r"[a-f0-9]{64}")
UUID = re.compile(r"[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}")


def need(value):
    if not value:
        raise ValueError("DF174_SCOPE")


def wire(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode("utf-8")+b"\n"


def unique(items):
    result = dict(items)
    need(len(items)==len(result))
    return result


def doc(raw):
    result=json.loads(raw.decode("utf-8"),object_pairs_hook=unique)
    need(type(result) is dict)
    return result


def directory(path):
    info=path.lstat()
    need(path.resolve(strict=True)==path and stat.S_ISDIR(info.st_mode)
         and not getattr(info,"st_file_attributes",0)&0x400)
    return path


def safe_bytes(path, cap):
    info=path.lstat()
    need(path.resolve(strict=True)==path and stat.S_ISREG(info.st_mode) and info.st_nlink==1
         and not getattr(info,"st_file_attributes",0)&0x400 and 0<info.st_size<=cap)
    with path.open("rb") as stream:
        need(os.path.samestat(info,os.fstat(stream.fileno())))
        data=stream.read(cap+1)
        end=os.fstat(stream.fileno())
    late=path.lstat()
    need(os.path.samestat(info,end) and os.path.samestat(info,late)
         and end.st_size==late.st_size==info.st_size==len(data)
         and end.st_mtime_ns==late.st_mtime_ns==info.st_mtime_ns)
    return data


def emit(path, value):
    with path.open("xb") as stream:
        data=wire(value)
        need(stream.write(data)==len(data))


def at_start():
    need(os.name=="nt" and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
         and ctypes.windll.shell32.IsUserAnAdmin()==0 and os.environ.get("GITHUB_ACTIONS")=="true"
         and os.environ.get("RUNNER_ENVIRONMENT")=="github-hosted" and
         os.environ.get("GITHUB_REPOSITORY")==REPO and os.environ.get("GITHUB_REF")==BRANCH and
         os.environ.get("GITHUB_RUN_ATTEMPT")=="1")
    caller=directory(Path.cwd().resolve(strict=True))
    need(caller.name=="caller" and caller.parent.name=="editor-trial"
         and caller.parents[1].name=="scratch")
    trusted=directory(caller.parents[2]/"inputs")
    need(Path(__file__).resolve(strict=True).parent==trusted)
    return caller,trusted


def run():
    caller,trusted=at_start()
    sys.path.insert(0,str(trusted))
    from check_installed_local_confirmed_intent_preview_120 import capture
    home=directory(trusted/"sdk")
    glue=directory(home/"win32"/"lib")
    win32=directory(home/"win32")
    dlls=directory(home/"pywin32_system32")
    sys.path[0:0]=[str(home),str(win32),str(glue)]
    dll_handle=os.add_dll_directory(str(dlls))
    need(version("mcp")=="1.30.0" and Path(find_spec("mcp").origin).resolve(strict=True)==home/"mcp"/"__init__.py")
    import logging
    logging.disable(logging.CRITICAL)
    import anyio
    import production_owned_stdio as route
    from production_read_session import NO_GRANT, READY, TERMINATED, TOOL, DESCRIPTION
    import windows_inherited_byte_pipe as mode

    raw=safe_bytes(caller/"controller.json",8192)
    cfg=doc(raw)
    need(raw==wire(cfg) and set(cfg)=={"launcher","project","locator","revised_binding","first_run","workflow_pin"}
         and cfg["first_run"]=="1" and cfg["workflow_pin"]==os.environ.get("GITHUB_SHA")
         and re.fullmatch(r"[a-f0-9]{40}",cfg["workflow_pin"]))
    scratch=caller.parents[1]
    target=directory(scratch/"selected-private-project")
    launcher=scratch/"installed-workspace"/"distillflow-personal-cloud@0.91.0"/"preview"/"launch.py"
    need(str(target)==cfg["project"] and str(launcher)==cfg["launcher"] and
         bool(safe_bytes(launcher,262144)))
    binding=cfg["revised_binding"]
    args=tuple(cfg["locator"])
    need(len(args)==8 and args[:8:2]==("--directory","--project-id","--expected-original-binding-sha256","--expected-review-sha256")
         and args[1]==str(target) and UUID.fullmatch(args[3]) and all(HEX.fullmatch(x) for x in (args[5],args[7],binding)))
    before=capture(target)
    def actual(pin):
        return subprocess.run([sys.executable,"-I","-B","-S",str(launcher),"local-verify-result",PREVIEW,*args,
                               "--expected-revised-binding-sha256",pin,"--continuation-intent-preview"],
                              cwd=caller,stdin=subprocess.DEVNULL,capture_output=True,timeout=12,check=False)
    wrong="0"*64 if binding!="0"*64 else "1"*64
    denied=actual(wrong)
    need(denied.returncode==2 and not denied.stdout and denied.stderr.rstrip(b"\r\n")==
         b"LOCAL_VERIFY_RESULT_HOLD" and capture(target)==before)
    allow=(caller/"host-discovery-observed")
    seen={"empty":False,"eof":False,"request":None,"result_count":0,"n":0}
    lock=Lock()
    stop_by=monotonic()+75

    class Ports:
        def __init__(self):
            self.used=False
            self.read_completed=False
            self.end=False
            self.ticket=None
            self.payload=None
        def poll_phase(self):
            if self.end or monotonic()>=stop_by:
                return TERMINATED
            if not seen["empty"] or not allow.is_file():
                return NO_GRANT
            need(safe_bytes(allow,16)==b"OBSERVED\n")
            return READY
        def list_tools(self):
            if self.used or self.poll_phase()!=READY:
                return []
            return [dict(name=TOOL,description=DESCRIPTION,
                         inputSchema=dict(type="object",properties={},additionalProperties=False))]
        def eof(self):
            self.end=True
        def invoke(self,name,arguments):
            with lock:
                need(name==TOOL and arguments=={} and not self.used and self.poll_phase()==READY)
                self.used=True
            good=actual(binding)
            source=doc(good.stdout)
            need(good.returncode==0 and not good.stderr and 0<len(good.stdout)<=16384 and
                 good.stdout==wire(source) and capture(target)==before)
            expected=dict(EXPECTED,schema="DF-LOCAL-CONTINUATION-INTENT-PREVIEW/1",
                          binding_sha256=binding,origin="UNVERIFIED",local_verdict="LOCAL_CANDIDATE_MATCHED",
                          verification_scope="BOUNDED_LOCAL_INTEGER_CASES",task_completion="UNKNOWN")
            need(source==expected)
            with lock:
                need(not self.end)
                self.payload={key:source[key] for key in EXPECTED}
                self.read_completed=True
                self.ticket=object()
                return self.ticket
        def take_current(self,ticket):
            with lock:
                need(self.poll_phase()==READY and self.ticket is ticket and self.payload is not None)
                result=self.payload
                self.ticket=self.payload=None
                return result

    class Counted:
        def __init__(self,pipe):
            self.pipe=pipe
            self.tail=b""
        def read_some(self):
            status,data,error=self.pipe.read_some()
            if status is mode.Code.EOF:
                seen["eof"]=True
            if status is mode.Code.DATA:
                self.tail+=data
                while b"\n" in self.tail:
                    raw,self.tail=self.tail.split(b"\n",1)
                    need(0<len(raw)<=16384)
                    request=doc(raw)
                    if request.get("method")=="tools/call":
                        need(seen["request"] is None and type(request.get("id")) in (int,str)
                             and request.get("params",{}).get("name")==TOOL)
                        seen["request"]=(type(request["id"]),request["id"])
                need(len(self.tail)<=16384)
            return status,data,error
        def write_once(self, frame):
            result=doc(frame)
            content=result.get("result",{}).get("content") if type(result.get("result")) is dict else None
            if content is not None:
                need(seen["result_count"]==0 and seen["request"]==(type(result.get("id")),result.get("id"))
                     and type(content) is list and len(content)==1 and content[0].get("type")=="text"
                     and result["result"].get("isError") is False and doc(content[0]["text"].encode("utf-8"))==EXPECTED)
                seen["result_count"]+=1
            state,count,error=self.pipe.write_once(frame)
            if state is mode.Code.WRITTEN and count==len(frame):
                if result.get("result")=={"tools":[]} and not seen["empty"]:
                    seen["empty"]=True
                    emit(caller/"empty-tools.json",dict(empty=True))
                if content is not None:
                    seen["n"]=count
            return state,count,error

    ports=Ports()
    try:
        with mode.inherited_nowait_client_pair(retire_on_native_eof=True) as inherited:
            counted=Counted(inherited)
            async def serve():
                with anyio.fail_after(93):
                    return await route.serve_owned_pair(counted,native_codes=mode.Code,editor=ports,local=ports)
            end=anyio.run(serve)
            if end=="CANCEL":
                until=monotonic()+4
                while not seen["eof"] and monotonic()<until:
                    state,_,_=counted.read_some()
                    need(state in (mode.Code.EOF,mode.Code.EMPTY))
                    if not seen["eof"]:
                        import time
                        time.sleep(.02)
        need(end in ("EOF","CANCEL") and seen["eof"] and ports.read_completed
             and ports.ticket is None and seen["result_count"]==1 and 0<seen["n"]<=16384
             and capture(target)==before)
        emit(caller/"writer-receipt.json",dict(status="PASS",attempts=1,bytes=seen["n"],request_bound=True,
            body_sha256=sha256(wire(EXPECTED)).hexdigest(),wrong_pin_empty=True,eof=True,read_completed=True))
        return 0
    finally:
        dll_handle.close()


def own_child():
    caller,_=at_start()
    with subprocess.Popen([sys.executable,"-I","-B","-S",str(Path(__file__).resolve()),"--owned-child"],
                          cwd=caller,stdin=sys.stdin,stdout=sys.stdout,stderr=sys.stderr,
                          shell=False,close_fds=True) as child:
        try:
            code=child.wait(timeout=101)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait(timeout=5)
            return 74
    emit(caller/"owner-exit.json",dict(exit=code,forced=False))
    return code


if __name__=="__main__":
    try:
        code=run() if sys.argv[1:]==["--owned-child"] else own_child() if sys.argv[1:]==[] else 74
    except Exception:
        code=74
    if code:
        print("DF174_OWNER_HOLD",file=sys.stderr,flush=True)
    sys.exit(code)

