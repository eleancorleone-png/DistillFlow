"""Reusable host asset admission. Fixed bytes and finite redacted stage errors."""
from contextlib import contextmanager
import hashlib
import os
from pathlib import Path
import re
import stat
import subprocess

STAGES=frozenset({"INPUT","ARCHIVE_OBJECT","ARCHIVE_SHA","ARCHIVE_LAYOUT","HOST_EXE_SHA",
                  "WITNESS_BLOB","SDK_LOCK_BLOB","STAGING","SDK_INSTALL"})
HEX40=re.compile(r"[0-9a-f]{40}")
HEX64=re.compile(r"[0-9a-f]{64}")
LEAF=re.compile(r"[A-Za-z0-9_.-]{1,128}")
LOCK_PATH="tools/local_mcp_preview_126_windows.lock"
LOCK_OBJECT="0f54dee5590e9c46d7b3109c3f346bd2b437ebbe"
LOCK_SHA="f81a5f57f51ded6b311356d19bf23496910fcbbdfa38c90ed3b7b38992bf098d"


class StageHold(Exception):
    def __init__(self,stage):
        super().__init__(stage if stage in STAGES else "INPUT")
        self.stage=str(self.args[0])

    @property
    def receipt(self):
        return "DF176_HOST_ASSET_"+self.stage+"_HOLD"


def require(ok):
    if not ok:
        raise ValueError("ASSET_ADMISSION")


@contextmanager
def gate(stage):
    try:
        yield
    except StageHold:
        raise
    except (Exception, KeyboardInterrupt) as exc:
        raise StageHold(stage) from exc


def pinned_blob(repo,commit,leaf,*,sha256,stage,expected_object=None,limit=65536):
    """Read the immutable Git blob, never a working-copy file."""
    with gate(stage):
        require(HEX40.fullmatch(commit) and HEX64.fullmatch(sha256) and LEAF.fullmatch(leaf))
        require(expected_object is None or HEX40.fullmatch(expected_object))
        ref=commit+":tools/"+leaf
        def git(*argv):
            return subprocess.check_output(["git",*argv],cwd=repo,stdin=subprocess.DEVNULL,
                                           stderr=subprocess.DEVNULL,timeout=25)
        oid=git("rev-parse","--verify",ref).decode("ascii").strip()
        require(HEX40.fullmatch(oid) and (expected_object is None or oid==expected_object))
        size=int(git("cat-file","-s",oid))
        require(0<size<=limit)
        raw=git("cat-file","blob",oid)
        require(len(raw)==size and hashlib.sha256(raw).hexdigest()==sha256)
        return raw


def sdk_lock(repo,commit,*,sha256=LOCK_SHA,expected_object=LOCK_OBJECT):
    return pinned_blob(repo,commit,Path(LOCK_PATH).name,sha256=sha256,expected_object=expected_object,
                       stage="SDK_LOCK_BLOB")


def admit_archive_object(path, size):
    with gate("ARCHIVE_OBJECT"):
        info=Path(path).lstat()
        require(stat.S_ISREG(info.st_mode) and info.st_nlink==1 and info.st_size==size and
                not getattr(info,"st_file_attributes",0)&0x400)
        return info


def verify_archive_bytes(stream,expected_info,sha256):
    with gate("ARCHIVE_SHA"):
        require(HEX64.fullmatch(sha256) and os.path.samestat(os.fstat(stream.fileno()),expected_info)
                and hashlib.file_digest(stream,"sha256").hexdigest()==sha256)
        after=os.fstat(stream.fileno())
        require(os.path.samestat(after,expected_info) and after.st_size==expected_info.st_size and
                after.st_mtime_ns==expected_info.st_mtime_ns and after.st_ctime_ns==expected_info.st_ctime_ns)
        stream.seek(0)


def admit_editor_members(z):
    with gate("ARCHIVE_LAYOUT"):
        members=z.infolist()
        names=[x.filename for x in members]
        require(len(members)<=16000 and len(set(n.casefold() for n in names))==len(names) and
                sum(item.file_size for item in members)<=1_200_000_000 and "Code.exe" in names)
        for item in members:
            parts=item.filename.rstrip("/").split("/")
            require(bool(parts) and all(x and x not in (".","..") and not x.endswith((" ",".")) and
                     not Path(x).is_reserved() and not any(c in x for c in ('\\',':','<','>','|','?','*','"'))
                     for x in parts)
                     and stat.S_IFMT(item.external_attr>>16) in (0,stat.S_IFREG,stat.S_IFDIR))
        return members


def verify_editor_exe(z,sha256_pin):
    with gate("HOST_EXE_SHA"):
        require(HEX64.fullmatch(sha256_pin))
        with z.open("Code.exe","r") as native:
            require(hashlib.file_digest(native,"sha256").hexdigest()==sha256_pin)


def verify_staged_exe(path,sha256_pin):
    with gate("HOST_EXE_SHA"):
        info=path.lstat()
        require(HEX64.fullmatch(sha256_pin) and stat.S_ISREG(info.st_mode) and info.st_nlink==1
                and 0<info.st_size<=300_000_000 and not getattr(info,"st_file_attributes",0)&0x400)
        with path.open("rb") as f:
            require(os.path.samestat(info,os.fstat(f.fileno()))
                    and hashlib.file_digest(f,"sha256").hexdigest()==sha256_pin)
            after=os.fstat(f.fileno())
        end=path.lstat()
        require(os.path.samestat(info,after) and os.path.samestat(info,end) and
                after.st_size==end.st_size==info.st_size and after.st_mtime_ns==end.st_mtime_ns==info.st_mtime_ns)
