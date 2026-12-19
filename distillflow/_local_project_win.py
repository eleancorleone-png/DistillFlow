"""Windows identities, protected folder handles and one-shot local native pipe."""
import ctypes as c
from contextlib import ExitStack, contextmanager
import os
from time import monotonic, sleep

class LocalProjectError(ValueError):
    pass

def require(condition, reason):
    if not condition:
        raise LocalProjectError(reason)

class Windows:
    def __init__(self):
        require(os.name == "nt", "WINDOWS_REQUIRED")
        import _winapi
        from ctypes import wintypes as w
        self.api = _winapi
        self.w = w
        kernel, adv = (c.WinDLL(x, winmode=0x800, use_last_error=True)
                       for x in ("kernel32", "advapi32"))
        self.invalid = c.c_void_p(-1).value
        d, p, h, s, b = w.DWORD, w.LPVOID, w.HANDLE, w.LPCWSTR, w.BOOL
        dp, pp, hp = c.POINTER(d), c.POINTER(p), c.POINTER(h)

        def bind(dll, name, sig, result):
            fn = getattr(dll, name)
            fn.argtypes, fn.restype = sig, result
            setattr(self, name, fn)

        for name, sig, result in [
            ("CloseHandle", [h], b), ("LocalFree", [p], p),
            ("OpenProcess", [d, b, d], h), ("GetCurrentProcess", [], h),
            ("GetNamedPipeClientProcessId", [h, dp], b),
            ("GetNamedPipeServerProcessId", [h, dp], b),
            ("GetDriveTypeW", [s], w.UINT),
            ("CreateFileW", [s,d,d,p,d,d,h], h),
            ("CreateDirectoryW", [s,p], b),
            ("CreateNamedPipeW", [s,d,d,d,d,d,d,p], h),
            ("GetFinalPathNameByHandleW", [h,w.LPWSTR,d,d], d),
            ("GetFileInformationByHandle", [h,p], b),
            ("GetProcessTimes", [h,p,p,p,p], b),
        ]:
            bind(kernel, name, sig, result)
        for name, sig, result in [
            ("OpenProcessToken", [h,d,hp], b), ("GetTokenInformation", [h,d,p,d,dp], b),
            ("GetSecurityInfo", [h,d,d,pp,pp,pp,pp,pp], d),
            ("GetSecurityDescriptorControl", [p,c.POINTER(w.WORD),dp], b),
            ("IsValidAcl",[p],b), ("GetAce",[p,d,pp],b),
            ("IsValidSid",[p],b), ("ConvertSidToStringSidW",[p,c.POINTER(w.LPWSTR)],b),
            ("ConvertStringSecurityDescriptorToSecurityDescriptorW",[s,d,pp,dp],b),
            ("ConvertStringSidToSidW",[s,pp],b), ("CheckTokenMembership",[h,p,c.POINTER(b)],b),
            ("DuplicateToken",[h,d,hp],b),
        ]:
            bind(adv, name, sig, result)

    @contextmanager
    def handle(self, handle):
        if handle in (None, 0, self.invalid):
            code = c.get_last_error()
            if code:
                raise c.WinError(code)
            raise LocalProjectError("HANDLE")
        try:
            yield handle
        finally:
            self.CloseHandle(handle)

    def sid(self, ptr):
        require(ptr and self.IsValidSid(ptr), "SID")
        result = self.w.LPWSTR()
        require(self.ConvertSidToStringSidW(ptr, c.byref(result)), "SID")
        try:
            return result.value
        finally:
            self.LocalFree(c.cast(result, c.c_void_p))

    def token(self, pid=None):
        if pid is None:
            return self._token(self.GetCurrentProcess())
        with self.handle(self.OpenProcess(0x1000, False, pid)) as handle:
            return self._token(handle)

    def _token(self, process):
        w = self.w
        read, impersonation, used = w.HANDLE(), w.HANDLE(), w.DWORD()
        require(self.OpenProcessToken(process, 0x000A, c.byref(read)), "TOKEN")
        with self.handle(read.value):
            user, elevated = c.create_string_buffer(256), w.DWORD()
            require(self.GetTokenInformation(read, 1, user, len(user), c.byref(used))
                    and self.GetTokenInformation(read, 20, c.byref(elevated),
                                                 c.sizeof(elevated), c.byref(used)), "TOKEN")
            sid = self.sid(c.cast(user, c.POINTER(c.c_void_p))[0])
            require(self.DuplicateToken(read, 2, c.byref(impersonation)), "TOKEN")
            with self.handle(impersonation.value):
                admin_sid, is_admin = c.c_void_p(), w.BOOL()
                require(self.ConvertStringSidToSidW("S-1-5-32-544", c.byref(admin_sid)), "TOKEN")
                try:
                    require(self.CheckTokenMembership(impersonation, admin_sid, c.byref(is_admin)), "TOKEN")
                    return sid, bool(elevated.value), bool(is_admin.value)
                finally:
                    self.LocalFree(admin_sid)

    @contextmanager
    def security(self, sddl):
        class Security(c.Structure):
            _fields_ = [('length', self.w.DWORD), ('descriptor', c.c_void_p),
                        ('inherit', self.w.BOOL)]
        sd = c.c_void_p()
        require(self.ConvertStringSecurityDescriptorToSecurityDescriptorW(
            sddl, 1, c.byref(sd), None), "SECURITY_DESCRIPTOR")
        try:
            yield c.byref(Security(c.sizeof(Security), sd, False))
        finally:
            self.LocalFree(sd)

    def _file_security(self, handle, owner_sid, directory=True):
        owner, acl, sd = (c.c_void_p() for _ in range(3))
        try:
            require(self.GetSecurityInfo(handle, 1, 5 if directory else 1,
                        c.byref(owner), None, c.byref(acl) if directory else None, None,
                        c.byref(sd)) == 0 and self.sid(owner.value) == owner_sid, "OBJECT_OWNER")
            if not directory:
                return
            control, revision = self.w.WORD(), self.w.DWORD()
            require(self.GetSecurityDescriptorControl(sd, c.byref(control), c.byref(revision))
                    and control.value & 0x1000 and self.IsValidAcl(acl), "PRIVATE_DACL")
            size = c.c_ushort.from_address(acl.value + 2).value
            count = c.c_ushort.from_address(acl.value + 4).value
            require(8 <= size <= 4096 and 1 <= count <= 32, "PRIVATE_DACL")
            owner_full = False
            for index in range(count):
                ace = c.c_void_p()
                require(self.GetAce(acl,index,c.byref(ace))
                        and acl.value + 8 <= ace.value <= acl.value + size - 16, "PRIVATE_DACL")
                typ, flags = (c.c_ubyte * 2).from_address(ace.value)
                length = c.c_ushort.from_address(ace.value + 2).value
                require(typ == 0 and 16 <= length <= acl.value + size - ace.value, "PRIVATE_DACL")
                who = self.sid(ace.value + 8)
                require(who in (owner_sid, "S-1-5-18", "S-1-5-32-544"), "PRIVATE_DACL")
                mask = self.w.DWORD.from_address(ace.value + 4).value
                owner_full |= who == owner_sid and not flags & 8 and bool(
                    mask & 0x10000000 or mask & 0x1f01ff == 0x1f01ff)
            require(owner_full, "PRIVATE_DACL")
        finally:
            if sd.value:
                self.LocalFree(sd)

    @contextmanager
    def protected(self, path, sid):
        # Same fixed-drive, non-junction, live object and restricted-owner
        # checks as 047, but applied to the trusted coordinator's separate root.
        require(path.is_absolute() and path != type(path)(path.anchor)
                and self.GetDriveTypeW(path.anchor) == 3, "DIRECTORY_SCOPE")
        name = c.create_unicode_buffer(32768)
        d, f = self.w.DWORD, self.w.FILETIME

        class Info(c.Structure):
            _fields_ = [('attrs',d),('created',f),('accessed',f),('written',f),
                        ('volume',d),('size_high',d),('size_low',d),('links',d),
                        ('index_high',d),('index_low',d)]

        with ExitStack() as held:
            for ancestor in reversed(path.parents):
                check = held.enter_context(self.handle(self.CreateFileW(
                    str(ancestor),0x81,3,None,3,0x02200000,None)))
                facts = Info()
                require(self.GetFileInformationByHandle(check,c.byref(facts))
                        and facts.attrs & 16 and not facts.attrs & 0x400,"DIRECTORY_SCOPE")
            handle = held.enter_context(self.handle(self.CreateFileW(
                str(path),0x20081,3,None,3,0x02200000,None)))
            info = Info()
            require(self.GetFileInformationByHandle(handle,c.byref(info)) and
                    info.attrs & 16 and not info.attrs & 0x400 and info.volume and
                    (info.index_high or info.index_low), "DIRECTORY_OBJECT")
            require(0 < self.GetFinalPathNameByHandleW(handle,name,len(name),0) < len(name)
                    and name.value == "\\\\?\\" + str(path), "DIRECTORY_OBJECT")
            self._file_security(handle,sid)
            yield [info.volume, info.index_high, info.index_low,
                   info.created.dwHighDateTime, info.created.dwLowDateTime]

    def create_private_child(self,path,sid):
        with self.security(f"O:{sid}D:P(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)(A;OICI;FA;;;{sid})") as sa:
            if not self.CreateDirectoryW(str(path),sa):
                code = c.get_last_error()
                if code in (80,183):
                    raise LocalProjectError("CREATE_NO_OVERWRITE")
                raise c.WinError(code)

    def server(self,name,broker_sid,candidate_sid):
        # Exact SID ACE without FILE_CREATE_PIPE_INSTANCE; first local instance.
        mask = "0x120083"
        with self.security(f"O:{broker_sid}D:P(A;;GA;;;{broker_sid})(A;;{mask};;;{candidate_sid})") as sa:
            # The CPython connector below explicitly uses overlapped I/O.
            # WRITE_THROUGH has no effect on this local, byte-mode pipe.
            pipe_reject_remote_clients = 0x00000008  # Win32 SDK; not exported by _winapi
            open_mode = (self.api.PIPE_ACCESS_DUPLEX | self.api.FILE_FLAG_OVERLAPPED
                         | self.api.FILE_FLAG_FIRST_PIPE_INSTANCE)
            return self.CreateNamedPipeW(name, open_mode, pipe_reject_remote_clients,
                                         1, 2048, 2048, 0, sa)

    def connect_server(self,handle,deadline):
        try:
            job = self.api.ConnectNamedPipe(handle, overlapped=True)
        except OSError as exc:
            if exc.winerror == 535:  # pipe connected before ConnectNamedPipe
                return
            raise
        _, status = self.finish(job,deadline)
        require(status in (0,535), "PIPE_CONNECT")

    def connect_client(self,name,broker_sid,broker_pid,deadline):
        while True:
            handle = self.CreateFileW(name,0x120083,0,None,3,0x40100000,None)
            if handle != self.invalid:
                break
            require(c.get_last_error() in (2,231) and monotonic() < deadline,"PIPE_CONNECT")
            sleep(0.05)
        try:
            pid = self.w.DWORD()
            require(self.GetNamedPipeServerProcessId(handle,c.byref(pid))
                    and pid.value == broker_pid, "PIPE_SERVER")
            # Windows enforces pipe object owner. Candidate cannot create an
            # object owned by the separate administrator SID.
            self._file_security(handle,broker_sid,directory=False)
            return handle
        except BaseException:
            self.CloseHandle(handle)
            raise

    def _process_start(self,process):
        created,exit_time,kernel,user = (self.w.FILETIME() for _ in range(4))
        require(self.GetProcessTimes(process,c.byref(created),c.byref(exit_time),
                                     c.byref(kernel),c.byref(user)), "PROCESS_START")
        return created.dwHighDateTime << 32 | created.dwLowDateTime

    def exited(self,pid,start):
        handle = self.OpenProcess(0x101000,False,pid)
        if not handle:
            return c.get_last_error() == 87  # PID no longer assigned
        with self.handle(handle) as process:
            return (self._process_start(process) != start
                    or self.api.WaitForSingleObject(process,0) == 0)

    @contextmanager
    def peer(self, handle, expected_pid, expected_start, sid):
        pid = self.w.DWORD()
        require(self.GetNamedPipeClientProcessId(handle,c.byref(pid))
                and pid.value == expected_pid,"PIPE_CLIENT_PID")
        # Keep this particular kernel process object, not just its PID,
        # through the admitted operation.
        with self.handle(self.OpenProcess(0x101000,False,expected_pid)) as process:
            require(self._process_start(process) == expected_start
                    and self.api.WaitForSingleObject(process,0) == 258
                    and self._token(process) == (sid,False,False),"PIPE_CLIENT_IDENTITY")
            yield process

    @contextmanager
    def transition_guard(self,path,*,creating):
        """The protected permanent file is only a native sharing guard."""
        d,f = self.w.DWORD,self.w.FILETIME
        class Info(c.Structure):
            _fields_ = [('attrs',d),('created',f),('accessed',f),('written',f),
                        ('volume',d),('size_high',d),('size_low',d),('links',d),
                        ('index_high',d),('index_low',d)]
        with self.handle(self.CreateFileW(str(path),0x40020081 if creating else 0x20081,
                                         0,None,1 if creating else 3,
                                         0x00200080,None)) as handle:
            facts = Info()
            require(self.GetFileInformationByHandle(handle,c.byref(facts))
                    and not facts.attrs & (16 | 0x400)
                    and not (facts.size_low or facts.size_high) and facts.links == 1
                    and facts.volume and (facts.index_high or facts.index_low),
                    "PROJECT_GUARD")
            yield [facts.volume,facts.index_high,facts.index_low,
                   facts.created.dwHighDateTime,facts.created.dwLowDateTime]

    def finish(self,job,deadline):
        wait = max(0, int((deadline - monotonic()) * 1000))
        waited = self.api.WaitForSingleObject(job.event,wait)
        if waited != 0:
            try:
                job.cancel()
                job.GetOverlappedResult(True)
            except OSError:
                # Cancellation commonly completes with Win32 995. Preserve
                # the already observed wait failure, not the teardown error.
                pass
            raise LocalProjectError("PIPE_TIMEOUT" if waited == 258 else "PIPE_WAIT_FAILED")
        return job.GetOverlappedResult(False)

    def _read_exact(self,handle,deadline,size):
        data = bytearray()
        while len(data) < size:
            require(monotonic() < deadline,"PIPE_TIMEOUT")
            job,error = self.api.ReadFile(handle,size-len(data),overlapped=True)
            require(error in (0,997),"PIPE_READ")
            count,status = self.finish(job,deadline)
            require(status == 0 and 0 < count <= size-len(data),"PIPE_READ")
            raw = job.getbuffer()
            require(len(raw) == count,"PIPE_READ")
            data.extend(raw)
        return bytes(data)

    def read(self,handle,deadline,limit):
        size = int.from_bytes(self._read_exact(handle,deadline,2),"big")
        require(0 < size < limit,"PIPE_FRAME")
        return self._read_exact(handle,deadline,size)

    def send(self,handle,data,deadline):
        require(0 < len(data) <= 2048,"PIPE_FRAME")
        data = len(data).to_bytes(2,"big") + data
        job,error = self.api.WriteFile(handle,data,overlapped=True)
        require(error in (0,997),"PIPE_WRITE")
        count,status = self.finish(job,deadline)
        require(status == 0 and count == len(data),"PIPE_WRITE")


    def expect_close(self,handle,deadline,limit):
        try:
            job,error = self.api.ReadFile(handle,limit,overlapped=True)
            if error in (109,232,233):
                return
            require(error in (0,997),"PIPE_CLOSE")
            _,status = self.finish(job,deadline)
            require(status in (109,232,233),"PIPE_CLOSE")
        except OSError as exc:
            if exc.winerror not in (109,232,233):
                raise
