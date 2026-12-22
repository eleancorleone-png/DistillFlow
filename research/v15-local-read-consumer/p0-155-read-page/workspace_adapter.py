"""Flat, lane-private synthetic workspace. No model code executes here.

Trusted host constructs manifest, opens private lane directory, and serializes
all access. No other process may write the lane; this is not an OS sandbox.
Runner, when installed, must be independently policy-verified and accept only
immutable snapshot bytes plus a fixed suite enum. Fail closed without runner.
"""
import ast
import hashlib
import json
import os
import re
import stat
import threading
from types import MappingProxyType

FILE_CAP = 64*1024
OUTPUT_CAP = 128*1024
TOTAL_CAP = 512*1024
CALL_CAP = 8
SUITES = ("unit", "integration")
OPS = {
    "list": {"op"}, "hash": {"op", "name"}, "read": {"op", "name"},
    "lines": {"op", "name", "start", "end"},
    "read_page": {"op", "name", "start", "limit"},
    "search": {"op", "name", "literal"},
    "ast": {"op", "name"}, "replace": {"op", "name", "old_sha256", "text"},
    "replace_lines": {"op", "name", "old_sha256", "start", "end", "text"},
    "run_tests": {"op", "suite"},
}
class Hold(ValueError): pass

def need(check):
    if not check: raise Hold("HOLD_ADAPTER")

def sha(data): return hashlib.sha256(data).hexdigest()

def encode(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")

def parse(raw):
    need(type(raw) is bytes and len(raw) <= 2*FILE_CAP+4096)
    def unique(pairs):
        result = dict(pairs)
        need(len(result) == len(pairs))
        return result
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=unique,
                          parse_constant=lambda _: (_ for _ in ()).throw(Hold("HOLD_JSON")))
    except (UnicodeError, ValueError, RecursionError, TypeError):
        raise Hold("HOLD_JSON") from None

def data(text):
    need(type(text) is str)
    try: b = text.encode("utf-8", "strict")
    except UnicodeError: raise Hold("HOLD_UTF8") from None
    need(len(b) <= FILE_CAP and b"\x00" not in b)
    return b

def valid_name(name):
    return type(name) is str and re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,63}", name) is not None and (name.endswith(".py") or name == "notes.md")

def line_chunks(b):
    """LF-delimited physical lines, preserving all bytes and final terminator."""
    parts = b.split(b"\n")
    return [part+b"\n" for part in parts[:-1]] + ([parts[-1]] if parts[-1] else [])

def splice(old, call):
    """Inclusive range, or start=end=line_count+1 for explicit append.
    Existing file must use consistent LF or CRLF (or no existing newline).
    Replacement bytes must use the same newline style. Any suffix remains a
    separate physical line. Append requires existing final terminator or empty.
    """
    need(b"\r" not in old.replace(b"\r\n",b""))
    sep=b"\r\n" if b"\r\n" in old else b"\n"
    if sep==b"\r\n": need(b"\n" not in old.replace(sep,b""))
    b=data(call["text"])
    if sep==b"\n": need(b"\r" not in b)
    else: need(b"\r" not in b.replace(sep,b"") and b"\n" not in b.replace(sep,b""))
    lines=line_chunks(old); a,z=call["start"],call["end"]; count=len(lines)
    need(type(a) is int and type(z) is int and 1<=a<=z<=count+1)
    if a==z==count+1:
        need(not old or old.endswith(sep))
        result=old+b
    else:
        need(z<=count)
        suffix=b"".join(lines[z:])
        need(not suffix or not b or b.endswith(sep))
        result=b"".join(lines[:a-1])+b+suffix
    need(len(result)<=FILE_CAP)
    return result

def visible_lines(b):
    return [line.removesuffix(b"\n").removesuffix(b"\r").decode() if line.endswith(b"\n") else line.decode()
            for line in line_chunks(b)]

def read_page(raw, start, limit):
    """Explicit bounded read-only page. Stops at EOF; never rewrites legacy ranges.
    No partial physical line. Metadata alone for impossible oversized line or start.
    """
    need(type(raw) is bytes and len(raw)<=FILE_CAP and type(start) is int and type(limit) is int and start>=1 and 1<=limit<=200)
    lines=visible_lines(raw);count=len(lines)
    meta=dict(sha256=sha(raw),line_count=count,requested_start=start,requested_limit=limit)
    if start>count+1:
        return dict(status="READ_PAGE_OUT_OF_RANGE",**meta,actual_start=None,actual_end=None,next_start=None,eof=True,lines=[])
    if start==count+1:
        return dict(status="READ_PAGE",**meta,actual_start=None,actual_end=None,next_start=None,eof=True,lines=[])
    selected=[]
    for i in range(start,min(count+1,start+limit)):
        candidate=selected+[[i,lines[i-1]]]
        status=dict(status="READ_PAGE",**meta,actual_start=start,actual_end=i,next_start=(i+1 if i<count else None),eof=i==count,lines=candidate)
        if len(encode(status))>64*1024:
            if not selected:
                return dict(status="READ_PAGE_LINE_TOO_LARGE",**meta,actual_start=None,actual_end=None,next_start=None,eof=False,lines=[])
            break
        selected=candidate
    end=selected[-1][0]
    return dict(status="READ_PAGE",**meta,actual_start=start,actual_end=end,next_start=(end+1 if end<count else None),eof=end==count,lines=selected)

class Adapter:
    """manifest: {fixed name: "read_only" | "replace" | "new"}.
    Existing and absent slots set at trusted construction; no model manifest.
    """
    def __init__(self, directory, manifest, run_verified=None):
        need(type(manifest) is dict and 0<len(manifest)<=16)
        need(all(valid_name(k) and v in ("read_only", "replace", "new") for k,v in manifest.items()))
        self._manifest = dict(manifest)
        self._runner = run_verified
        self._fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        self._lock = threading.Lock()
        self._remaining = TOTAL_CAP
        self._poisoned = False
        try:
            st = os.fstat(self._fd)
            need(st.st_uid == os.getuid() and stat.S_IMODE(st.st_mode) == 0o700)
            self._snapshot()
        except Exception:
            os.close(self._fd)
            raise

    def close(self):
        with self._lock:
            os.close(self._fd); self._fd = -1

    def _read(self, name):
        f = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=self._fd)
        with os.fdopen(f, "rb") as stream:
            st = os.fstat(stream.fileno())
            need(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and st.st_uid == os.getuid() and not (st.st_mode & 0o022))
            need(0 <= st.st_size <= FILE_CAP)
            b = stream.read(FILE_CAP+1)
            after = os.fstat(stream.fileno())
            need(len(b) == st.st_size and len(b)<=FILE_CAP and
                 (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns, st.st_nlink) ==
                 (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns, after.st_nlink))
            need(data(b.decode("utf-8","strict")) == b)
            return b

    def _snapshot(self):
        found = set(os.listdir(self._fd))
        expected = {n for n,v in self._manifest.items() if v != "new"}
        need(found == expected)
        out = {n:self._read(n) for n in sorted(found)}
        need(sum(map(len,out.values())) <= TOTAL_CAP)
        return out

    def _validate(self, calls, snap):
        need(type(calls) is list and 0 < len(calls) <= CALL_CAP)
        seen = set()
        for call in calls:
            need(type(call) is dict and type(call.get("op")) is str and call["op"] in OPS)
            op = call["op"]
            need(set(call) == OPS[op])
            key = json.dumps(call, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
            need(key not in seen); seen.add(key)
            if op in ("replace", "replace_lines", "run_tests"): need(len(calls)==1)
            if op == "run_tests":
                need(type(call["suite"]) is str and call["suite"] in SUITES and self._runner is not None)
                continue
            if op == "list": continue
            n=call["name"]; need(valid_name(n) and n in self._manifest)
            if op == "replace_lines":
                need(n in snap and self._manifest[n]=="replace" and type(call["old_sha256"]) is str and call["old_sha256"] == sha(snap[n]))
                b=splice(snap[n],call)
                need(sum(len(v) for k,v in snap.items() if k!=n)+len(b)<=TOTAL_CAP)
            elif op == "replace":
                b=data(call["text"])
                if n in snap:
                    need(self._manifest[n] == "replace" and type(call["old_sha256"]) is str and call["old_sha256"] == sha(snap[n]))
                else:
                    need(self._manifest[n] == "new" and call["old_sha256"] is None)
                need(sum(len(v) for k,v in snap.items() if k!=n)+len(b)<=TOTAL_CAP)
            else:
                need(n in snap)
                if op == "read_page":
                    need(type(call["start"]) is int and type(call["limit"]) is int and call["start"]>=1 and 1<=call["limit"]<=200)
                if op == "lines":
                    a,z=call["start"],call["end"]
                    need(type(a) is int and type(z) is int and 1<=a<=z<=len(line_chunks(snap[n])) and z-a<200)
                if op == "search":
                    b=data(call["literal"]); need(0<len(b)<=256 and b"\n" not in b and b"\r" not in b)
                if op == "ast": need(n.endswith(".py"))

    def _replace(self, name, old, b):
        # temp is inaccessible via adapter; no arbitrary names given by model.
        temp = ".stage-" + os.urandom(16).hex()
        f = os.open(temp, os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW, 0o600, dir_fd=self._fd)
        try:
            with os.fdopen(f,"wb") as stream:
                need(stream.write(b)==len(b)); stream.flush(); os.fsync(stream.fileno())
            if old is None:
                os.link(temp, name, src_dir_fd=self._fd, dst_dir_fd=self._fd, follow_symlinks=False)
                self._manifest[name] = "replace"
            else:
                need(self._read(name)==old)
                os.replace(temp,name,src_dir_fd=self._fd,dst_dir_fd=self._fd)
        finally:
            try: os.unlink(temp,dir_fd=self._fd)
            except FileNotFoundError: pass
        os.fsync(self._fd)
        need(self._read(name)==b)

    def _read_result(self, call, snap):
        op=call["op"]
        if op=="list":
            return {"files": [{"name":n,"present":n in snap,"editable":v!="read_only"} for n,v in sorted(self._manifest.items())]}
        n=call["name"]; b=snap[n]
        if op=="read_page": return read_page(b,call["start"],call["limit"])
        if op=="hash": return {"sha256":sha(b),"size":len(b)}
        s=b.decode()
        if op=="read": return {"text":s,"sha256":sha(b)}
        lines=visible_lines(b)
        if op=="lines": return {"lines":list(enumerate(lines[call["start"]-1:call["end"]],call["start"])),"sha256":sha(b)}
        if op=="search":
            hits=[i for i,line in enumerate(lines,1) if call["literal"] in line]
            return {"matching_lines": hits[:200], "truncated":len(hits)>200}
        if op=="ast":
            try:
                root=ast.parse(s,mode="exec")
                spans=[{"kind":type(x).__name__,"name":x.name,"start":x.lineno,"end":x.end_lineno}
                       for x in ast.walk(root) if isinstance(x,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef))]
                return {"spans":spans[:200], "truncated":len(spans)>200}
            except (SyntaxError, ValueError, RecursionError, MemoryError):
                return {"status":"AST_UNAVAILABLE"}
        raise Hold("HOLD_OP")

    def batch(self, raw):
        """Strict JSON array -> bounded JSON results. All validated before effects."""
        with self._lock:
            need(self._fd>=0 and self._remaining>0 and not self._poisoned)
            started = False
            try:
                calls=parse(raw); snap=self._snapshot(); self._validate(calls,snap)
                op=calls[0]["op"]
                if op in ("replace","replace_lines"):
                    c=calls[0]; n=c["name"]; b=splice(snap[n],c) if op=="replace_lines" else data(c["text"])
                    result=encode([{"status":"REPLACED","sha256":sha(b),"size":len(b)}])
                    need(len(result)<=self._remaining)
                    started = True
                    self._replace(n,snap.get(n),b)
                    need(self._snapshot().get(n)==b)
                elif op=="run_tests":
                    # Runner must have independent cap & isolation; no paths,
                    # commands, environment, or model-selected arguments.
                    need(self._remaining >= OUTPUT_CAP)
                    started = True
                    result=self._runner(calls[0]["suite"],MappingProxyType({n:b for n,b in snap.items() if n.endswith(".py")}))
                    need(type(result) is bytes and len(result)<=OUTPUT_CAP)
                    result=encode([parse(result)])
                else: result=encode([self._read_result(c,snap) for c in calls])
                need(len(result)<=min(OUTPUT_CAP,self._remaining))
                self._remaining -= len(result)
                return result
            except Exception:
                if started: self._poisoned = True  # outcome unknown; no replay
                raise Hold("HOLD_ADAPTER") from None
