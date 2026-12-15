"""Optional point-in-time comparison of approved snapshot labels on Windows.

The caller explicitly authorizes a lexical label-to-file mapping under a
declared root. Neither snapshot labels alone nor a matching result grants
authority to read other files, dispatch a request, or infer future freshness.
"""
from contextlib import contextmanager, ExitStack
import os
from pathlib import PureWindowsPath

from .file_personal import FilePersonalError, _boundary
from .local_context import LocalContext, LocalContextError


def _selection(view, selection):
    if type(view) is not LocalContext or type(selection) is not tuple or len(selection) > 16:
        raise LocalContextError("CURRENT_COMPARISON_SCOPE")
    targets, historical = {}, {}
    used = 0
    for part in selection:
        if type(part) is not tuple or len(part) not in (3, 4):
            raise LocalContextError("CURRENT_COMPARISON_SLICE")
        label, start, length = part[:3]
        previous = part[3] if len(part) == 4 else False
        if (type(previous) is not bool or type(start) is not int or type(length) is not int
                or start < 0 or length <= 0):
            raise LocalContextError("CURRENT_COMPARISON_SLICE")
        used += length
        if used > 65536:
            raise LocalContextError("CURRENT_COMPARISON_LIMIT")
        # Bounded in-memory check only; no live-source access until ALL
        # requested labels, versions and ranges have passed admission.
        piece = view.read(label, offset=start, length=length, previous=previous)
        if previous:
            historical[label] = None
        else:
            targets[label] = piece["snapshot"]
    return targets, tuple(historical)


def _root_name(source_root):
    raw = os.fspath(source_root).replace("/", "\\")
    rooted = PureWindowsPath(raw)
    if (len(rooted.drive) != 2 or rooted.drive[1] != ":" or rooted.root != "\\"
            or not rooted.drive[0].isascii() or not rooted.drive[0].isalpha()
            or not raw[3:] or any(x in ("", ".", "..") for x in raw[3:].split("\\"))):
        raise FilePersonalError("EXPLICIT_SOURCE_ROOT")
    return raw


@contextmanager
def _pin_directory(engine, path):
    # Pin a named directory against rename/delete during the comparison.
    # BACKUP_SEMANTICS just permits opening folders; OPEN_REPARSE_POINT
    # inspects this directory itself. No backup privilege is requested.
    handle = engine.create_file(str(path), 0x80, 3, None, 3, 0x02200000, None)
    engine.require(handle != engine.w.HANDLE(-1).value, "DIRECTORY_UNAVAILABLE")
    try:
        attrs = engine.FileInfo()
        engine.require(engine.get_info(handle, engine.c.byref(attrs))
                       and attrs.attrs & 0x10 and not attrs.attrs & 0x400,
                       "UNSAFE_DIRECTORY")
        engine.require_long_path(path)
        yield
    finally:
        engine.require(engine.close_file(handle), "CLOSE_FAILED")


def compare_current_sources(view, *, source_root, selection):
    """Verify full-byte matches for unique current sources, read-only.

    No directory discovery, alias resolution or historical file re-open.
    HOLD is fail-closed for an unconfirmed source. The returned proof is
    limited to these comparisons; it is not an OS or provider measurement,
    a trusted revalidation of current authorization, or a future guarantee.
    """
    targets, historical = _selection(view, selection)
    result = dict(status="NO_CURRENT_INPUT", manifest_sha256=view._manifest,
                  sources=(), historical_only=tuple(x for x in historical if x not in targets),
                  physical_io="UNKNOWN", authorized_dispatch=False)
    if not targets:
        return result
    rows, pinned = [], set()
    try:
        with _boundary() as engine, ExitStack() as held:
            root = engine.local_path(_root_name(source_root))
            for label, snapshot in targets.items():
                try:
                    path = root.joinpath(*label.split("/"))
                    engine.require(path.is_relative_to(root), "OUTSIDE_SOURCE_ROOT")
                    # Check each component in order so a rejected parent
                    # never triggers metadata or content reads past it.
                    for parent in reversed(path.parents):
                        if parent != parent.parent and parent not in pinned:
                            held.enter_context(_pin_directory(engine, parent))
                            pinned.add(parent)
                    path = engine.local_path(str(path))
                    engine.require_long_path(path)
                    _, info = held.enter_context(engine.held(path))
                    engine.require(info[1] == snapshot["snapshot_bytes"], "LENGTH_MISMATCH")
                    # With the named ancestors and exact leaf held, reuse the
                    # FILE validator. It streams to EOF and compares full hash.
                    engine.read_source(str(path), snapshot["sha256"], snapshot["snapshot_bytes"])
                except engine.Refusal as e:
                    status = "CONTENT_DRIFT" if e.reason in ("LENGTH_MISMATCH", "HASH_MISMATCH") else "UNCONFIRMED"
                except OSError:
                    status = "UNCONFIRMED"
                else:
                    status = "MATCH"
                rows.append(dict(label=label, status=status))
    except (FilePersonalError, TypeError, OSError, ValueError):
        # Fail closed even when a held object's closing check detects drift.
        return dict(result, status="HOLD",
                    sources=tuple(dict(label=x, status="UNCONFIRMED") for x in targets))
    ok = all(r["status"] == "MATCH" for r in rows)
    return dict(result, status="MATCHED_CURRENT_SELECTION" if ok else "HOLD", sources=tuple(rows))
