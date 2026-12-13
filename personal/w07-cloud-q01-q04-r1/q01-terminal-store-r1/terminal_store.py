"""Q01 Linux offline terminal fixture. No dispatch, real authority or resealing."""
from hashlib import sha256
from typing import NamedTuple
from struct import Struct
from contextlib import contextmanager
import os
import fcntl
import stat
import terminal_intake as intake


class Binding(NamedTuple):
    attempt: bytes
    generation: int
    keyset_id: bytes
    expected: intake.Expected


class ObjectPin(NamedTuple):
    root_device: int
    root_inode: int
    device: int
    inode: int
    digest: bytes


class Hold(Exception):
    pass


RECORD = Struct(">8s16sQ32sQQQQI")
MAGIC = b"DFQ1TST1"
LIMIT = RECORD.size + intake.SIZE + 65536


def require(ok, why):
    if not ok:
        raise Hold(why)


def names(b):
    require(type(b) is Binding and type(b.attempt) is bytes and len(b.attempt)==16
            and any(b.attempt) and type(b.generation) is int and 0<b.generation<2**64
            and type(b.keyset_id) is bytes and len(b.keyset_id)==32 and any(b.keyset_id)
            and type(b.expected) is intake.Expected, "binding")
    # One attempt, one slot: changing generation/keyset cannot create another.
    return b.attempt.hex()+".anchor", b.attempt.hex()+".published"


def checked(b, raw, ack):
    verdict = intake.inspect(raw, ack, b.expected)
    require(verdict["reason"]=="caller_pins_match_only_not_provenance"
            and verdict["status"]=="HOLD_NO_LINK" and verdict["authority"] is False,
            verdict["reason"])


@contextmanager
def directory(root, exclusive):
    fd=os.open(root,os.O_DIRECTORY|os.O_RDONLY|os.O_NOFOLLOW)
    try:
        st=os.fstat(fd)
        require(st.st_uid==os.geteuid() and stat.S_IMODE(st.st_mode)==0o700, "private_root")
        fcntl.flock(fd,(fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH)|fcntl.LOCK_NB)
        yield fd,(st.st_dev,st.st_ino)
    finally:
        os.close(fd)


def pack(b,root_id,identity,raw,ack):
    return RECORD.pack(MAGIC,b.attempt,b.generation,b.keyset_id,
                       *root_id,*identity,len(ack))+raw+ack


def publish(root,b,raw,ack):
    """Single-shot; any exception (including OSError) = HOLD. Never retry an unknown call."""
    anchor, target=names(b)
    checked(b,raw,ack)
    with directory(root,True) as (d,rid):
        try:
            os.stat(target,dir_fd=d,follow_symlinks=False)
        except FileNotFoundError:
            pass
        else:
            raise Hold("occupied")
        fd=os.open(anchor,os.O_CREAT|os.O_EXCL|os.O_RDWR|os.O_NOFOLLOW,0o600,dir_fd=d)
        try:
            os.fsync(d)  # Reserve even across a partial write. No recovery by resubmission.
            st=os.fstat(fd)
            identity=st.st_dev,st.st_ino
            require(st.st_nlink==1 and stat.S_ISREG(st.st_mode), "initial_object")
            data=pack(b,rid,identity,raw,ack)
            require(os.write(fd,data)==len(data), "short_write")
            os.fchmod(fd,0o400)
            os.fsync(fd)
            require(os.pread(fd,LIMIT+1,0)==data, "initial_readback")
            os.link(anchor,target,src_dir_fd=d,dst_dir_fd=d,follow_symlinks=False)
            os.fsync(d)
            pin=ObjectPin(*rid,*identity,sha256(data).digest())
        finally:
            os.close(fd)
        return _verify(d,rid,b,pin)


def readback(root,b,pin=None):
    """Read-only. Absent returned pin means reconciliation only, not an acknowledged commit."""
    names(b)
    with directory(root,False) as (d,rid):
        return _verify(d,rid,b,pin)


def _verify(d,rid,b,pin):
    paths=names(b)
    fds=[]
    try:
        for name in paths:
            fds.append(os.open(name,os.O_NOFOLLOW|os.O_RDONLY|os.O_NONBLOCK,dir_fd=d))
        def metadata(st):
            require(stat.S_ISREG(st.st_mode) and st.st_uid==os.geteuid()
                    and stat.S_IMODE(st.st_mode)==0o400 and st.st_nlink==2
                    and RECORD.size+intake.SIZE < st.st_size <= LIMIT, "lease")
            return st.st_dev,st.st_ino,st.st_size,st.st_ctime_ns,st.st_mtime_ns

        start=metadata(os.fstat(fds[0]))
        require(metadata(os.fstat(fds[1]))==start, "object_split")
        data=os.pread(fds[0],LIMIT+1,0)
        require(len(data)==start[2] and os.pread(fds[1],LIMIT+1,0)==data, "two_reads")
        raw=data[RECORD.size:RECORD.size+intake.SIZE]
        ack=data[RECORD.size+intake.SIZE:]
        checked(b,raw,ack)
        require(pack(b,rid,start[:2],raw,ack)==data, "header_or_identity")
        observed=ObjectPin(*rid,*start[:2],sha256(data).digest())
        if pin is not None:
            require(type(pin) is ObjectPin and all(type(x) is int for x in pin[:4])
                    and type(pin.digest) is bytes and pin==observed, "prior_pin")
        for name,fd in zip(paths,fds):
            require(metadata(os.fstat(fd))==start and
                    metadata(os.stat(name,dir_fd=d,follow_symlinks=False))==start, "drift")
        return observed
    finally:
        for fd in fds:
            os.close(fd)

