"""Foreground, independently approved Windows metadata-only reopen.

This module never creates a profile, enrolls a role, or starts a service.
The trusted entry is loaded only from an independently protected code copy.
"""
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
from secrets import token_hex
import sys
from threading import Lock
from time import monotonic, sleep

from ._local_project_win import Windows, LocalProjectError, require
from .local_project import LocalProjectCoordinator, _scope
from .state import StateError, canonical
from sqlite3 import Error as SQLiteError

_SCHEMA = "DF-FOREGROUND-PROJECT/1"
_KEY = r"SOFTWARE\DistillFlow-LocalProjectForeground104"
_NATIVE_SID = re.compile(r"S-1-5-21(?:-[0-9]{1,10}){4}")
_HEX = re.compile(r"[0-9a-f]{32}")
_ADMIN = "S-1-5-32-544"
_SYSTEM = "S-1-5-18"
_WAIT = 45
_FRAME = 1024
_READY = b"DF104 READY"
_ANSWER = b"DF104 METADATA "
_CHALLENGE = b"DF104 PRESENT "
_ACK = b"DF104 ACK "
_HOLD = "LOCAL_PROJECT_VIEW_UNAVAILABLE"


class _OneView:
    """Consumes one per-connection attempt on entry; not a saved grant."""
    def __init__(self, project_id):
        _scope("reopen", project_id, None)
        self._project_id = project_id
        self._used = False
        self._lock = Lock()

    def resolve(self, *, confirm, live, acknowledge, read):
        with self._lock:
            require(not self._used, "VIEW_CONSUMED")
            self._used = True
        require(live() and confirm(self._project_id) is True and live()
                and acknowledge() is True and live(), "VIEW_UNAVAILABLE")
        answer = _answer(read(self._project_id), self._project_id)
        require(live(), "VIEW_UNAVAILABLE")
        return answer


def _answer(data, project_id):
    require(type(data) is dict and data.keys() == {"project_id", "name", "revision"}
            and data["project_id"] == project_id and type(data["revision"]) is int
            and data["revision"] == 0, "METADATA_NOT_CONFIRMED")
    _scope("create", project_id, data["name"])
    return data


def _profile(raw):
    require(type(raw) is str and 0 < len(raw) <= _FRAME and raw.isascii(),"PROFILE")
    row = json.loads(raw)
    require(type(row) is dict and raw.encode("ascii") == canonical(row)
            and row.keys() == {"schema","broker_sid","candidate_sid","endpoint","root_object"}
            and row["schema"] == _SCHEMA, "PROFILE")
    for role in ("broker_sid","candidate_sid"):
        require(type(row[role]) is str and _NATIVE_SID.fullmatch(row[role]), "PROFILE")
    obj = row["root_object"]
    require(row["broker_sid"] != row["candidate_sid"]
            and type(row["endpoint"]) is str and _HEX.fullmatch(row["endpoint"])
            and type(obj) is list and len(obj) == 5
            and all(type(x) is int and 0 <= x <= 0xffffffff for x in obj)
            and obj[0] and (obj[1] or obj[2]),"PROFILE")
    return row


class _ForegroundWindows(Windows):
    """104 Windows adapter. Does not change the 101 entry or its wire."""
    def __init__(self):
        super().__init__()
        c,w = self.c_module(), self.w
        kernel = c.WinDLL("kernel32", winmode=0x800, use_last_error=True)
        for name, sig in [
            ("PeekNamedPipe",[w.HANDLE,w.LPVOID,w.DWORD,w.LPVOID,w.LPVOID,w.LPVOID]),
            ("ProcessIdToSessionId",[w.DWORD,c.POINTER(w.DWORD)]),
            ("GetConsoleMode",[w.HANDLE,c.POINTER(w.DWORD)]),
            ("FlushConsoleInputBuffer",[w.HANDLE]),
        ]:
            fn = getattr(kernel,name)
            fn.argtypes,fn.restype = sig,w.BOOL
            setattr(self,name,fn)

    @staticmethod
    def c_module():
        import ctypes
        return ctypes

    def profile_acl(self,key,row):
        c,w = self.c_module(), self.w
        owner,acl,sd = (c.c_void_p() for _ in range(3))
        try:
            require(self.GetSecurityInfo(int(key),4,5,c.byref(owner),None,
                                         c.byref(acl),None,c.byref(sd)) == 0 and
                    self.sid(owner.value) in (_SYSTEM,_ADMIN) and acl.value, "PROFILE_ACL")
            ctl,rev = w.WORD(),w.DWORD()
            require(self.GetSecurityDescriptorControl(sd,c.byref(ctl),c.byref(rev))
                    and ctl.value & 0x1000 and self.IsValidAcl(acl),"PROFILE_ACL")
            size = c.c_ushort.from_address(acl.value + 2).value
            count = c.c_ushort.from_address(acl.value + 4).value
            require(8 <= size <= 4096 and 1 <= count <= 32,"PROFILE_ACL")
            readable = 0
            for i in range(count):
                ace = c.c_void_p()
                require(self.GetAce(acl,i,c.byref(ace)) and
                        acl.value + 8 <= ace.value <= acl.value + size - 16,"PROFILE_ACL")
                kind,flags = (c.c_ubyte * 2).from_address(ace.value)
                length = c.c_ushort.from_address(ace.value + 2).value
                require(kind == 0 and flags == 0 and
                        16 <= length <= acl.value + size - ace.value,"PROFILE_ACL")
                sid = self.sid(ace.value + 8)
                mask = w.DWORD.from_address(ace.value + 4).value
                if sid == row["candidate_sid"]:
                    require(mask & ~0x20019 == 0,"PROFILE_ACL")
                    readable |= mask
                else:
                    require(sid in (_SYSTEM,_ADMIN,row["broker_sid"]),"PROFILE_ACL")
            require(readable & 0x20001 == 0x20001,"PROFILE_ACL")
        finally:
            if sd.value:
                self.LocalFree(sd)

    def endpoint_pid(self,pipe,server):
        c = self.c_module()
        value = self.w.DWORD()
        pid = self.GetNamedPipeServerProcessId if server else self.GetNamedPipeClientProcessId
        require(pid(pipe,c.byref(value)) and value.value != os.getpid()
                and value.value > 0,"PEER_ID")
        return value.value

    @contextmanager
    def admitted(self,pipe,server,sid):
        pid = self.endpoint_pid(pipe,server)
        with self.handle(self.OpenProcess(0x101000,False,pid)) as process:
            start = self._process_start(process)
            expected = (sid,server,server)
            c = self.c_module()
            session = self.w.DWORD()
            require(self._token(process) == expected
                    and self.ProcessIdToSessionId(pid,c.byref(session)),"PEER_ID")
            if server:
                self._file_security(pipe,sid,directory=False)

            def live():
                current_session = self.w.DWORD()
                return (self.api.WaitForSingleObject(process,0) == 258 and
                        self.ProcessIdToSessionId(pid,c.byref(current_session)) and
                        current_session.value == session.value and
                        self.endpoint_pid(pipe,server) == pid and
                        self._process_start(process) == start and
                        bool(self.PeekNamedPipe(pipe,None,0,None,None,None)))

            require(live(),"PEER_ID")
            yield pid,start,live

    def connect_profile(self,address,deadline):
        c = self.c_module()
        while monotonic() < deadline:
            handle = self.CreateFileW(address,0x120083,0,None,3,0x40100000,None)
            if handle != self.invalid:
                return handle
            require(c.get_last_error() in (2,231),"PEER_UNAVAILABLE")
            sleep(0.05)
        raise LocalProjectError("PEER_UNAVAILABLE")


@contextmanager
def _bound_profile(win):
    import winreg

    def current(handle):
        raw,kind = winreg.QueryValueEx(handle,"Profile")
        require(kind == winreg.REG_SZ and winreg.QueryInfoKey(handle)[:2] == (0,1),
                "PROFILE")
        row = _profile(raw)
        win.profile_acl(handle,row)
        return row

    rights = winreg.KEY_READ | winreg.KEY_WOW64_64KEY
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,_KEY,0,rights) as handle:
        approved = current(handle)
        def still():
            # Reopen the approved name so a removed/replaced key does not
            # survive just because the original object has an open handle.
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,_KEY,0,rights) as fresh:
                return current(handle) == current(fresh) == approved
        yield approved,still


def _address(row):
    return r"\\.\pipe\DistillFlowForeground104-" + row["endpoint"]


def _request_body(project_id):
    return {"project_id":project_id,"purpose":"REOPEN_METADATA_ONLY"}


@contextmanager
def _foreground(win):
    import msvcrt
    c = win.c_module()
    with open("CONIN$","r",encoding="utf-8") as cin, open("CONOUT$","w",encoding="utf-8") as cout:
        ih,oh = (msvcrt.get_osfhandle(f.fileno()) for f in (cin,cout))
        mode = win.w.DWORD()
        require(win.GetConsoleMode(ih,c.byref(mode)) and win.GetConsoleMode(oh,c.byref(mode)),
                "FOREGROUND_REQUIRED")

        def notice(message):
            print(message,file=cout,flush=True)

        def confirm(project_id,sid,deadline,live):
            require(win.FlushConsoleInputBuffer(ih),"FOREGROUND_REQUIRED")
            nonce = token_hex(4)
            notice(f"Request: {project_id} (principal {sid})")
            notice("Read-only reopen: disclose only project ID, name and revision.")
            notice(f"Type ALLOW {nonce} then Enter to approve this request; Enter alone declines.")
            value = ""
            while monotonic() < deadline and live():
                if not msvcrt.kbhit():
                    sleep(0.05)
                    continue
                key = msvcrt.getwch()
                if key in ("\r","\n"):
                    return value == f"ALLOW {nonce}"
                if key == "\b":
                    value = value[:-1]
                elif len(value) >= 32 or not key.isascii() or not key.isprintable():
                    return False
                else:
                    value += key
            return False

        yield notice,confirm


def _decode_request(raw):
    row = json.loads(raw)
    require(type(row) is dict and row.keys() == {"project_id","purpose"}
            and row["purpose"] == "REOPEN_METADATA_ONLY"
            and canonical(row) == raw,"REQUEST")
    _scope("reopen",row["project_id"],None)
    return row["project_id"]


def serve(root):
    win = _ForegroundWindows()
    deadline = monotonic() + _WAIT
    with _bound_profile(win) as (profile,still), _foreground(win) as (notice,confirm):
        broker_sid,candidate_sid = profile["broker_sid"],profile["candidate_sid"]
        require(win.token() == (broker_sid,True,True),"BROKER_ID")
        broker = LocalProjectCoordinator(root,broker_sid=broker_sid,candidate_sid=candidate_sid)
        with win.protected(Path(root),broker_sid) as obj:
            require(obj == profile["root_object"] == broker._root_object,"ROOT_NOT_BOUND")
            with win.handle(win.server(_address(profile),broker_sid,candidate_sid)) as pipe:
                notice("Waiting for one local metadata request.")
                win.connect_server(pipe,deadline)
                with win.admitted(pipe,False,candidate_sid) as (pid,start,native_live):
                    def live():
                        return monotonic() < deadline and native_live() and still()
                    require(live(),"PEER_UNAVAILABLE")
                    # Admission precedes receipt of any application identifier.
                    win.send(pipe,_READY,deadline)
                    project_id = _decode_request(win.read(pipe,deadline,_FRAME))
                    one_view = _OneView(project_id)

                    def ack():
                        challenge = token_hex(16).encode("ascii")
                        win.send(pipe,_CHALLENGE + challenge,deadline)
                        return win.read(pipe,deadline,_FRAME) == _ACK + challenge

                    def read(identity):
                        approved = _scope("reopen",identity,None)
                        # Reuse the exact 101 project seal, guarded read,
                        # previous-close exit and store-scope checks; no
                        # 101 wire stages are disclosed on this new route.
                        return broker._operation(approved,lambda _answer,_frame: None,pid,start)

                    answer = one_view.resolve(confirm=lambda ident:confirm(ident,candidate_sid,deadline,live),
                                              live=live,acknowledge=ack,read=read)
                    require(live(),"VIEW_UNAVAILABLE")
                    win.send(pipe,_ANSWER + canonical(answer),deadline)
                    # Distinguish delivered from unconfirmed without granting
                    # another read. The original connection is the only sink.
                    require(win.read(pipe,deadline,_FRAME) == b"DF104 RECEIVED",
                            "DELIVERY_UNCONFIRMED")


def request(project_id):
    _scope("reopen",project_id,None)
    win = _ForegroundWindows()
    deadline = monotonic() + _WAIT
    with _bound_profile(win) as (profile,still):
        require(win.token() == (profile["candidate_sid"],False,False),"CANDIDATE_ID")
        with win.handle(win.connect_profile(_address(profile),deadline)) as pipe:
            with win.admitted(pipe,True,profile["broker_sid"]) as (_,__,live):
                require(win.read(pipe,deadline,_FRAME) == _READY and live() and still(),
                        "PEER_UNAVAILABLE")
                win.send(pipe,canonical(_request_body(project_id)),deadline)
                frame = win.read(pipe,deadline,_FRAME)
                challenge = frame[len(_CHALLENGE):]
                require(frame.startswith(_CHALLENGE) and len(challenge) == 32
                        and re.fullmatch(b"[0-9a-f]{32}",challenge)
                        and live() and still(),"VIEW_UNAVAILABLE")
                win.send(pipe,_ACK + challenge,deadline)
                raw = win.read(pipe,deadline,_FRAME)
                require(raw.startswith(_ANSWER) and live() and still(),"VIEW_UNAVAILABLE")
                answer = _answer(json.loads(raw[len(_ANSWER):]),project_id)
                require(raw == _ANSWER + canonical(answer),"VIEW_UNAVAILABLE")
                win.send(pipe,b"DF104 RECEIVED",deadline)
                win.expect_close(pipe,deadline,_FRAME)
                return answer


def candidate_main(argv):
    try:
        require(len(argv) == 1,"REQUEST")
        answer = request(argv[0])
    except (OSError, ValueError, KeyboardInterrupt):
        print(_HOLD,file=sys.stderr)
        return 2
    print(json.dumps(answer,ensure_ascii=True,separators=(",",":")))
    return 0


def trusted_main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument("--root",required=True)
    args = parser.parse_args(argv)
    try:
        require(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,
                "ISOLATED_REQUIRED")
        serve(args.root)
        return 0
    except (OSError, ValueError, RuntimeError, StateError, SQLiteError, KeyboardInterrupt):
        print("FOREGROUND_PROJECT_VIEW_HOLD",file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(trusted_main())
