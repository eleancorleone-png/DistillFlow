"""DistillFlow Personal R30. Local Windows file custody only. See PERSONAL_R30.md."""
import argparse
from contextlib import contextmanager
import ctypes as c
from ctypes import wintypes as w
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import stat
import sys


VERSION = "DistillFlow.Personal/30.1"
APP_ID = 0x50333031
LIMIT = 16 * 1024 * 1024
HEX = r"[0-9a-f]{64}"


class Refusal(Exception):
    def __init__(self, reason, status="HOLD"):
        self.reason, self.status = reason, status
        super().__init__(reason)


def require(condition, reason="INTEGRITY"):
    if not condition:
        raise Refusal(reason)


def valid_id(value):
    return isinstance(value, str) and re.fullmatch(
        r"p30:[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}", value)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"))


def result(status, **fields):
    return dict(version=VERSION, status=status, measurement_qualified=False,
                coverage="UNKNOWN", LogBuffersLost=None, **fields)


# Windows handles remain open across all reads or the entire SQLite connection.
class FileInfo(c.Structure):
    _fields_ = [("attrs", w.DWORD), ("created", w.FILETIME), ("accessed", w.FILETIME),
                ("written", w.FILETIME), ("volume", w.DWORD), ("size_hi", w.DWORD),
                ("size_lo", w.DWORD), ("links", w.DWORD), ("index_hi", w.DWORD),
                ("index_lo", w.DWORD)]


class BasicInfo(c.Structure):
    _fields_ = [("created", c.c_int64), ("accessed", c.c_int64),
                ("written", c.c_int64), ("changed", c.c_int64), ("attrs", w.DWORD)]


kernel = c.WinDLL("kernel32", use_last_error=True)


def native(name, returns, *args):
    function = getattr(kernel, name)
    function.restype, function.argtypes = returns, args
    return function


create_file = native("CreateFileW", w.HANDLE, w.LPCWSTR, w.DWORD, w.DWORD, w.LPVOID,
                     w.DWORD, w.DWORD, w.HANDLE)
close_file = native("CloseHandle", w.BOOL, w.HANDLE)
file_type = native("GetFileType", w.DWORD, w.HANDLE)
get_info = native("GetFileInformationByHandle", w.BOOL, w.HANDLE, c.POINTER(FileInfo))
get_basic = native("GetFileInformationByHandleEx", w.BOOL, w.HANDLE, c.c_int,
                   c.POINTER(BasicInfo), w.DWORD)
read_file = native("ReadFile", w.BOOL, w.HANDLE, w.LPVOID, w.DWORD,
                   c.POINTER(w.DWORD), w.LPVOID)
drive_type = native("GetDriveTypeW", w.UINT, w.LPCWSTR)
long_name = native("GetLongPathNameW", w.DWORD, w.LPCWSTR, w.LPWSTR, w.DWORD)


def local_path(name):
    # Reject network, device, stream and ambiguous Win32 spellings before I/O.
    raw = os.fspath(name).replace("/", "\\")
    drive, rest = os.path.splitdrive(raw)
    require(not drive or (re.fullmatch("[a-zA-Z]:", drive) and rest.startswith("\\")),
            "LOCAL_PATH")
    require(rest and not rest.endswith("\\") and not re.search(r'[<>:"|?*\x00-\x1f]', rest),
            "LOCAL_PATH")
    for part in rest.split("\\"):
        if part not in ("", "."):
            require(not part.endswith((" ", ".")) and not Path(part).is_reserved(), "LOCAL_PATH")
    path = Path(os.path.abspath(raw))
    require(re.fullmatch("[a-zA-Z]:", path.drive) and drive_type(path.anchor) == 3, "LOCAL_DISK")
    for parent in reversed(path.parents):
        info = parent.lstat()
        require(stat.S_ISDIR(info.st_mode) and not info.st_file_attributes & 0x400, "PARENT_LINK")
    return path


def check_regular(path):
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1
            and not info.st_file_attributes & 0x400, "FILE_LINK_OR_TYPE")
    return info


def snapshot(handle):
    info, basic = FileInfo(), BasicInfo()
    require(file_type(handle) == 1 and get_info(handle, c.byref(info))
            and get_basic(handle, 0, c.byref(basic), c.sizeof(basic)), "FILE_INFO")
    require(info.links == 1 and not info.attrs & (0x400 | 0x10 | 0x40), "FILE_LINK_OR_TYPE")
    index = (info.index_hi << 32) | info.index_lo
    require(index and basic.created > 0, "FILE_ID")
    identity = f"{info.volume:08x}{index:016x}{basic.created:016x}"
    return identity, (info.size_hi << 32) | info.size_lo, basic.written, basic.changed, info.attrs


def match_path(path, identity):
    info = check_regular(path)
    require(info.st_ino == int(identity[8:24], 16) and info.st_dev == int(identity[:8], 16),
            "FILE_CHANGED")


@contextmanager
def held(path, *, database=False, fresh=False):
    if not fresh:
        check_regular(path)
    # OPEN_REPARSE_POINT. No delete sharing. Source also denies write sharing.
    handle = create_file(str(path), 0xc0000000 if fresh else 0x80000000,
                         3 if database else 1, None, 1 if fresh else 3, 0x00200000, None)
    if handle == w.HANDLE(-1).value:
        raise Refusal("CREATE_FAILED" if fresh else "OPEN_FAILED")
    try:
        before = snapshot(handle)
        match_path(path, before[0])
        yield handle, before
        match_path(path, before[0])
        after = snapshot(handle)
        require(after[0] == before[0] and (database or after == before), "FILE_CHANGED")
    finally:
        require(close_file(handle), "CLOSE_FAILED")


def read_source(name, expected, size):
    path = local_path(name)
    with held(path) as (handle, before):
        require(before[1] <= LIMIT, "TOO_LARGE")
        data = bytearray()
        buf, count = c.create_string_buffer(65536), w.DWORD()
        while True:
            require(read_file(handle, buf, min(len(buf), LIMIT + 1 - len(data)),
                              c.byref(count), None), "READ_FAILED")
            if count.value == 0:
                break
            data.extend(buf.raw[:count.value])
            require(len(data) <= LIMIT, "TOO_LARGE")
        require(len(data) == before[1] == size, "LENGTH_MISMATCH")
        require(digest(data) == expected, "HASH_MISMATCH")
        return bytes(data)


TABLES = {
    "identity": "singleton INTEGER PRIMARY KEY CHECK(singleton=1), version TEXT NOT NULL, "
                "project TEXT NOT NULL, store TEXT NOT NULL, manifest TEXT NOT NULL",
    "requests": f"task TEXT PRIMARY KEY, sha TEXT NOT NULL, size INTEGER NOT NULL CHECK(size BETWEEN 0 AND {LIMIT})",
    "reservations": "task TEXT PRIMARY KEY REFERENCES requests(task), nonce TEXT NOT NULL UNIQUE",
    "payloads": f"task TEXT PRIMARY KEY REFERENCES reservations(task), data BLOB NOT NULL CHECK(length(data)<={LIMIT})",
    "receipts": "task TEXT PRIMARY KEY REFERENCES payloads(task), body TEXT NOT NULL, checksum TEXT NOT NULL",
}
SCHEMA = {name: f"CREATE TABLE {name} ({columns}) STRICT" for name, columns in TABLES.items()}
for table in ("requests", "reservations", "payloads", "receipts"):
    for operation in ("UPDATE", "DELETE"):
        trigger = f"deny_{operation.lower()}_{table}"
        SCHEMA[trigger] = (f"CREATE TRIGGER {trigger} BEFORE {operation} ON {table} "
                           "BEGIN SELECT RAISE(ABORT,'immutable'); END")


def check_sidecars(path, fresh):
    for suffix in ("-journal", "-wal", "-shm"):
        try:
            check_regular(Path(str(path) + suffix))
        except FileNotFoundError:
            continue
        require(not fresh and suffix == "-journal", "UNEXPECTED_SIDECAR")


def require_long_path(path):
    buf = c.create_unicode_buffer(32768)
    require(0 < long_name(str(path), buf, len(buf)) < len(buf)
            and Path(buf.value) == path, "DB_ALIAS")


@contextmanager
def database(name, project, store=None, *, write=False, fresh=False):
    path = local_path(name)
    require(path.suffix.lower() == ".p30db", "DB_SUFFIX")
    if fresh:
        # The leaf does not exist yet. Reject an aliased existing parent before
        # CREATE_NEW, which would otherwise leave a zero-byte database on refusal.
        require_long_path(path.parent)
    check_sidecars(path, fresh)
    with held(path, database=True, fresh=fresh) as (handle, info):
        require_long_path(path)
        # Pin the directory spelling and physical object as well as a random store id.
        physical = digest(canonical([str(path).casefold(), info[0]]).encode())
        if fresh:
            store = f"p30s:{secrets.token_hex(32)}:{physical}"
        require(store.split(":")[-1] == physical, "STORE_FILE")
        if not fresh:
            require(info[1] >= 512, "EMPTY_STORE")
        uri = path.as_uri() + ("?mode=rw" if write else "?mode=ro")
        db = sqlite3.connect(uri, uri=True, timeout=0, isolation_level=None)
        try:
            db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, LIMIT + 65536)
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("PRAGMA temp_store=MEMORY")
            if not write:
                db.execute("PRAGMA query_only=ON")
            db.execute("PRAGMA synchronous=FULL")
            mode = db.execute("PRAGMA journal_mode" + ("=DELETE" if fresh else "")).fetchone()
            require(mode == ("delete",) and db.execute("PRAGMA synchronous").fetchone() == (2,),
                    "DB_MODE")
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            if fresh:
                db.execute(f"PRAGMA application_id={APP_ID}")
                db.execute("PRAGMA user_version=301")
                for sql in SCHEMA.values():
                    db.execute(sql)
                db.execute("INSERT INTO identity VALUES(1,?,?,?,?)", (VERSION, project, store, ""))
            yield db, store
            match_path(path, info[0])
            require(snapshot(handle)[0] == info[0], "STORE_FILE")
            db.commit()
        finally:
            try:
                if db.in_transaction:
                    db.rollback()
            finally:
                db.close()


def receipt(project, store, task, sha, size, nonce, data):
    body = canonical(dict(version=VERSION, project=project, store=store, task=task,
                          reservation=nonce, expected_sha256=sha, expected_bytes=size,
                          actual_sha256=digest(data), actual_bytes=len(data), state="DELIVERED"))
    return body, digest(body.encode())


def audit(db, project, store, target=None, *, seal=False, retrieve=False):
    """Validate a single snapshot, including missing rows and partial effects."""
    require(db.execute("PRAGMA application_id").fetchone() == (APP_ID,)
            and db.execute("PRAGMA user_version").fetchone() == (301,), "FORMAT")
    schema = dict(db.execute("SELECT name,sql FROM sqlite_schema WHERE sql IS NOT NULL"))
    require(schema == SCHEMA, "SCHEMA")
    require(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
            and db.execute("PRAGMA foreign_key_check").fetchone() is None, "CORRUPT")
    meta = db.execute("SELECT * FROM identity").fetchall()
    require(len(meta) == 1 and meta[0][:4] == (1, VERSION, project, store), "STORE_IDENTITY")
    chain = hashlib.sha256(canonical([VERSION, project, store]).encode())
    found, content = result("UNKNOWN", task=target), None
    rows = db.execute("""SELECT q.task,q.sha,q.size,r.nonce,length(p.data),c.body,c.checksum
                         FROM requests q LEFT JOIN reservations r USING(task)
                         LEFT JOIN payloads p USING(task) LEFT JOIN receipts c USING(task)
                         ORDER BY q.task""")
    for task, sha, size, nonce, length, body, checksum in rows:
        require(valid_id(task) and task != project and re.fullmatch(HEX, sha) and 0 <= size <= LIMIT)
        require(nonce is None or re.fullmatch(HEX, nonce))
        require((length is None) == (body is None) == (checksum is None))
        state = "RESERVED" if nonce else "NEW"
        if body is not None:
            require(nonce and size == length)
            data = db.execute("SELECT data FROM payloads WHERE task=?", (task,)).fetchone()[0]
            require(len(data) == size and digest(data) == sha, "CONTENT")
            require((body, checksum) == receipt(project, store, task, sha, size, nonce, data), "RECEIPT")
            state = "DELIVERED"
            if task == target and retrieve:
                content = data
        chain.update(canonical([task, sha, size, nonce, checksum]).encode())
        if task == target:
            found = result("HOLD" if state == "RESERVED" else state, state=state, task=task,
                           project=project, store=store, expected_sha256=sha, expected_bytes=size)
            if body is not None:
                found.update(receipt=json.loads(body), receipt_sha256=checksum)
    if seal:
        db.execute("UPDATE identity SET manifest=? WHERE singleton=1", (chain.hexdigest(),))
    else:
        require(meta[0][4] == chain.hexdigest(), "MANIFEST")
    return found, content


def inspect_task(args, *, retrieve=False):
    with database(args.db, args.project, args.store) as (db, store):
        return audit(db, args.project, store, args.task, retrieve=retrieve)


def validate(args):
    if not valid_id(args.project):
        raise Refusal("PROJECT_ID", "REJECTED")
    if args.command == "init":
        return
    if not valid_id(args.task) or args.task == args.project:
        raise Refusal("TASK_ID", "REJECTED")
    if not re.fullmatch(f"p30s:{HEX}:{HEX}", args.store):
        raise Refusal("STORE_PIN", "REJECTED")
    if args.command in ("deliver", "admit"):
        if not (re.fullmatch(HEX, args.sha) and re.fullmatch(r"0|[1-9][0-9]{0,7}", args.size)
                and int(args.size) <= LIMIT):
            raise Refusal("EXPECTED_BINDING", "REJECTED")


def append_delivery(db, args, nonce, data):
    body, checksum = receipt(args.project, args.store, args.task, args.sha, int(args.size), nonce, data)
    db.execute("INSERT INTO payloads VALUES(?,?)", (args.task, data))
    db.execute("INSERT INTO receipts VALUES(?,?,?)", (args.task, body, checksum))


def execute(args):
    validate(args)
    project = args.project
    if args.command == "init":
        with database(args.db, project, write=True, fresh=True) as (db, store):
            audit(db, project, store, seal=True)
        with database(args.db, project, store) as (db, pin):
            audit(db, project, pin)
        return result("CREATED", project=project, store=store), None
    if args.command in ("inspect", "retrieve"):
        return inspect_task(args, retrieve=args.command == "retrieve")

    task, size = args.task, int(args.size)
    binding = (task, args.sha, size)
    with database(args.db, project, args.store, write=True) as (db, store):
        current, _ = audit(db, project, store, task)
        if current["status"] != "UNKNOWN":
            if (current["expected_sha256"], current["expected_bytes"]) != binding[1:]:
                raise Refusal("BINDING_CHANGED", "REJECTED")
        if args.command == "admit":
            if current["status"] != "UNKNOWN":
                raise Refusal("TASK_EXISTS", "REJECTED")
            db.execute("INSERT INTO requests VALUES(?,?,?)", binding)
        else:
            if current["status"] == "DELIVERED":
                raise Refusal("ALREADY_DELIVERED", "REJECTED")
            if current["status"] != "NEW":
                return current, None
            nonce = secrets.token_hex(32)
            changed = db.execute("""INSERT INTO reservations(task,nonce)
                SELECT task,? FROM requests WHERE task=? AND sha=? AND size=?
                AND NOT EXISTS(SELECT 1 FROM reservations WHERE task=?)""",
                                 (nonce, *binding, task)).rowcount
            require(changed == 1, "CAS")
        audit(db, project, store, task, seal=True)
    if args.command == "admit":
        # Another process may already have reserved the admitted task.
        return inspect_task(args)

    # Only the process which just committed the CAS can reach any source I/O.
    # No restart or public command accepts a reservation nonce.
    source = local_path(args.source)
    db_path = local_path(args.db)
    require(source != db_path and source not in
            [Path(str(db_path) + s) for s in ("-journal", "-wal", "-shm")], "STORE_AS_SOURCE")
    data = read_source(source, args.sha, size)
    with database(args.db, project, args.store, write=True) as (db, store):
        current, _ = audit(db, project, store, task)
        require(current.get("state") == "RESERVED"
                and (current["expected_sha256"], current["expected_bytes"]) == binding[1:]
                and db.execute("SELECT nonce FROM reservations WHERE task=?", (task,)).fetchone()
                == (nonce,), "RESERVATION")
        append_delivery(db, args, nonce, data)
        audit(db, project, store, task, seal=True)
    verified, _ = inspect_task(args)
    require(verified["status"] == "DELIVERED" and verified["receipt"]["reservation"] == nonce
            and (verified["expected_sha256"], verified["expected_bytes"]) == binding[1:],
            "RECONCILE")
    return verified, None


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise Refusal("ARGUMENTS", "REJECTED")


def parse(argv):
    parser = Parser(allow_abbrev=False)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("init", "admit", "deliver", "inspect", "retrieve"):
        cmd = commands.add_parser(name, allow_abbrev=False)
        cmd.add_argument("db")
        cmd.add_argument("project")
        if name != "init":
            cmd.add_argument("store")
            cmd.add_argument("task")
        if name in ("admit", "deliver"):
            cmd.add_argument("sha")
            cmd.add_argument("size")
        if name == "deliver":
            cmd.add_argument("source")
    return parser.parse_args(argv)


def main(argv):
    binary = argv[:1] == ["retrieve"]
    try:
        reply, data = execute(parse(argv))
        if binary and data is not None:
            require(sys.stdout.buffer.write(data) == len(data), "OUTPUT")
            sys.stdout.buffer.flush()
            return 0
    except Refusal as exc:
        reply = result(exc.status, reason=exc.reason)
    except sqlite3.Error as exc:
        reply = result("HOLD", reason=getattr(exc, "sqlite_errorname", "SQLITE"))
    except OSError as exc:
        reply = result("HOLD", reason="OS_ERROR", code=getattr(exc, "winerror", None))
    except Exception:
        reply = result("HOLD", reason="UNVERIFIED")
    print(canonical(reply), file=sys.stderr if binary else sys.stdout, flush=True)
    if binary:
        return 2
    return 0 if reply["status"] in ("CREATED", "NEW", "DELIVERED") else 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
