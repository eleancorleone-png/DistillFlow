"""Linux selected synthetic receipt boundary (internal; no CLI or real grants)."""
from dataclasses import dataclass
import hashlib
import json
import os
import re
import stat
import sys
from v15_installed_preview_context import normalize, unique_rows, reject_constant

LEAF = "v15-synthetic-receipt.json"
SCHEMA = "DF-V15-LINUX-SYNTHETIC-RECEIPT/1"
MAX = 12288

class Hold(ValueError):
    pass

def require(ok):
    if not ok:
        raise Hold("HOLD_LINUX_SELECTED_RECEIPT")

@dataclass(frozen=True)
class Selection:
    project: str
    revision: str
    receipt_sha256: str
    project_object: tuple
    receipt_signature: tuple
    generation: int

def object_id(info):
    return info.st_dev, info.st_ino

def signature(info):
    return (*object_id(info), info.st_uid, info.st_gid, info.st_mode, info.st_nlink,
            info.st_size, info.st_mtime_ns, info.st_ctime_ns)

def private(info, directory):
    return (info.st_ino != 0 and info.st_uid == os.geteuid()
            and stat.S_IMODE(info.st_mode) == (0o700 if directory else 0o600)
            and (stat.S_ISDIR(info.st_mode) if directory else
                 stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and 0 < info.st_size <= MAX))

def canonical(row):
    return json.dumps(row, sort_keys=True, ensure_ascii=False, allow_nan=False,
                      separators=(",", ":")).encode("utf-8") + b"\n"

def decode_receipt(raw, selection):
    require(type(raw) is bytes and 0 < len(raw) <= MAX
            and hashlib.sha256(raw).hexdigest() == selection.receipt_sha256)
    row = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_rows,
                     parse_constant=reject_constant)
    require(type(row) is dict and set(row) == {"schema", "project", "revision", "preview"}
            and row["schema"] == SCHEMA and row["project"] == selection.project
            and row["revision"] == selection.revision and canonical(row) == raw)
    return normalize(canonical(row["preview"]))

def read_selected(project_fd, selection, *, still_selected):
    """Trusted launcher supplies held FD/independent pins and monotone selection.
    Final check governs admission to the local caller, not later transport."""
    try:
        require(sys.platform.startswith("linux") and os.geteuid() == os.getuid() != 0
                and os.open in os.supports_dir_fd and os.stat in os.supports_follow_symlinks
                and os.stat in os.supports_dir_fd and type(selection) is Selection
                and type(project_fd) is int and project_fd >= 0
                and type(selection.generation) is int and selection.generation > 0
                and all(type(x) is str and re.fullmatch(r"[0-9a-f]{64}", x) for x in
                        (selection.project, selection.revision, selection.receipt_sha256))
                and still_selected(selection) is True)
        parent = os.dup(project_fd)
        try:
            root = os.fstat(parent)
            require(private(root, True) and object_id(root) == selection.project_object)
            before = os.stat(LEAF, dir_fd=parent, follow_symlinks=False)
            require(private(before, False) and before.st_dev == root.st_dev
                    and signature(before) == selection.receipt_signature)
            fd = os.open(LEAF, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK,
                         dir_fd=parent)
            try:
                opened = os.fstat(fd)
                require(private(opened, False) and signature(opened) == signature(before)
                        and still_selected(selection) is True)
                chunks = bytearray()
                while len(chunks) <= opened.st_size:
                    block = os.read(fd, opened.st_size + 1 - len(chunks))
                    if not block:
                        break
                    chunks.extend(block)
                last = os.stat(LEAF, dir_fd=parent, follow_symlinks=False)
                require(len(chunks) == opened.st_size and private(last, False)
                        and signature(os.fstat(fd)) == signature(last) == signature(opened)
                        and signature(os.fstat(parent)) == signature(root))
            finally:
                os.close(fd)
            preview = decode_receipt(bytes(chunks), selection)
        finally:
            os.close(parent)
        require(still_selected(selection) is True)
        return preview
    except (OSError, ValueError, TypeError, KeyError, OverflowError, RecursionError):
        raise Hold("HOLD_LINUX_SELECTED_RECEIPT") from None
