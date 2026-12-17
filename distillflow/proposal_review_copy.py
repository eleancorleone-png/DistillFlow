"""Build one explicitly approved, isolated data-only review copy on Windows."""
import base64
from hmac import compare_digest
import json
import math
import os
from pathlib import Path
import secrets
import sys

from . import handoff_review_cli as ui
from . import patch_transaction as txn
from . import proposal_scope_review as scope
from . import workspace_preview as pane
from ._ollama import digest, is_digest, require, wire
from .task_result_handoff import _read_stable, _stage


_LEAF = "proposal-review-copy.json"
_LIMIT = 16384
_NOTICE = ("Write one private data-only copy for review; not Python execution, "
           "application, publication, or new authority.")


def _parse(argv):
    require(len(argv) == 14 and len(set(argv[::2])) == 7 and "--output" in argv[::2],
            "ARGUMENTS")
    i = argv.index("--output")
    require(i % 2 == 0 and type(argv[i + 1]) is str and argv[i + 1] and
            "\0" not in argv[i + 1], "OUTPUT")
    return scope._options(argv[:i] + argv[i + 2:]), argv[i + 1]


def _ordinary_install(root):
    require(os.name == "nt" and root is not None
            and Path(__file__).resolve().parents[1] == root
            and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,
            "WINDOWS_REQUIRED")
    import ctypes
    require(not ctypes.WinDLL("shell32", use_last_error=True).IsUserAnAdmin(), "ORDINARY_USER")


def _directory_id(path):
    require(txn._local(path, directory=True) == path, "DIRECTORY")
    info = path.lstat()
    require(info.st_ino, "DIRECTORY_ID")
    return info.st_dev, info.st_ino


def _absent(path):
    try:
        path.lstat()
    except FileNotFoundError:
        return
    require(False, "OCCUPIED")


def _output(raw, root, inputs):
    path = txn._engine().local_path(raw)
    parent = path.parent
    require(str(path) == raw and parent != parent.parent
            and not path.is_relative_to(root) and not root.is_relative_to(path)
            and all(not path.is_relative_to(x.parent) and not x.is_relative_to(path)
                    for x in inputs), "DESTINATION_SCOPE")
    for p in (parent, *parent.parents):
        _absent(p / ".git")
    anchor = _directory_id(parent)
    _absent(path)
    return path, anchor


def _record(changed, report):
    row = {key: report[key] for key in (
        "source_sha256", "proposal_sha256", "proposed_sha256", "target", "symbol", "range",
        "origin", "execution")}
    row.update(schema="DF.PROPOSAL_REVIEW_COPY/1", purpose="MANUAL_REVIEW_ONLY",
               proposed_utf8_b64=base64.b64encode(changed).decode("ascii"))
    data = wire(row)
    require(0 < len(data) <= _LIMIT, "COPY_SIZE")
    _verify(data, row, changed)
    return data


def _verify(data, expected, changed):
    require(0 < len(data) <= _LIMIT, "COPY_SIZE")
    row = pane._decode(data)
    require(row == expected and wire(row) == data, "COPY_SCHEMA")
    encoded = row["proposed_utf8_b64"]
    decoded = base64.b64decode(encoded, validate=True)
    require(base64.b64encode(decoded).decode("ascii") == encoded
            and decoded == changed and decoded.decode("utf-8").encode("utf-8") == decoded
            and digest(decoded) == row["proposed_sha256"], "COPY_CONTENT")


def _confirm(report, path, anchor, identity, inputs, paths, artifact_sha):
    start = ui._now()
    last = start

    def current():
        nonlocal last
        now = ui._now()
        require(math.isfinite(now) and start <= last <= now < start + 60, "EXPIRED")
        last = now
        return start + 60 - now

    nonce = ui._fresh_challenge()
    require(is_digest(nonce), "NONCE")
    display = dict(report, status="CONFIRM", output=str(path), timeout_seconds=60,
                   artifact_sha256=artifact_sha, notice=_NOTICE)
    challenge = "CONFIRM COPY " + digest(wire([
        "DF.PROPOSAL_REVIEW_COPY_CONSENT/1", display, anchor, identity,
        [str(p) for p in paths], [digest(b) for b in inputs], start, nonce]))
    ui._emit(dict(display, challenge=challenge))
    answer = ui._read_line(current())
    require(type(answer) is bytes and compare_digest(answer, challenge.encode("ascii")),
            "CONSENT")
    current()
    return current


def _publish(path, anchor, home_id, content, expected, changed, recheck, current):
    target = path / _LEAF
    stage = path / ("new-" + secrets.token_hex(12))
    require(_directory_id(path) == home_id and _directory_id(path.parent) == anchor,
            "DESTINATION_CHANGED")
    _absent(target)
    current()
    with stage.open("xb") as stream:
        require(stream.write(content) == len(content), "SHORT_WRITE")
        stream.flush()
        os.fsync(stream.fileno())
    identity = scope._identity(stage.lstat())
    staged_bytes = txn._read(stage, _LIMIT)
    require(staged_bytes == content, "STAGED_CHANGED")
    _verify(staged_bytes, expected, changed)

    recheck()
    require(_directory_id(path) == home_id and _directory_id(path.parent) == anchor
            and scope._identity(stage.lstat()) == identity, "DESTINATION_CHANGED")
    _absent(target)
    current()
    # Only the Windows ordinary installed path can get here. Windows rename
    # refuses a destination that already exists, even if it appeared late.
    require(os.name == "nt", "WINDOWS_REQUIRED")
    os.rename(stage, target)
    result = txn._read(target, _LIMIT)
    _verify(result, expected, changed)
    written = scope._identity(target.lstat())
    # Renaming may update ctime. Compare object, size, mtime and link count.
    require(result == content and written[:4] == identity[:4] and written[-1] == 1
            and _directory_id(path) == home_id and _directory_id(path.parent) == anchor,
            "PUBLISHED_CHANGED")
    current()
    return target, digest(result)


def _run(argv, installed_root):
    base = dict(execution="NOT_RUN", authorized_dispatch=False, release=False)
    writing = False
    try:
        root = None if installed_root is None else Path(installed_root)
        _ordinary_install(root)
        picked, output = _parse(argv)
        paths, identities, source, proposal = scope._read_pair(picked, root)
        changed, report = scope._inspect_exact(source, proposal, picked["--target"], picked["--symbol"])
        path, anchor = _output(output, root, paths)
        content = _record(changed, report)
        expected = pane._decode(content)
        current = _confirm(report, path, anchor, identities, (source, proposal), paths,
                           digest(content))

        def recheck():
            current()
            again = scope._read_pair(picked, root)
            require(again == (paths, identities, source, proposal), "INPUT_CHANGED")
            require(scope._inspect_exact(again[2], again[3], picked["--target"], picked["--symbol"])
                    == (changed, report), "SCOPE_CHANGED")
            current()

        recheck()
        require(_output(output, root, paths) == (path, anchor), "DESTINATION_CHANGED")
        current()
        writing = True  # A failed directory creation/readback may already have written.
        require(pane._private_home(root, selected=path) == path, "DESTINATION")
        home = _directory_id(path)
        target, sha = _publish(path, anchor, home, content, expected, changed, recheck, current)
        return dict(base, status="REVIEW_COPY_SAVED", path=str(target), artifact_sha256=sha)
    except (Exception, KeyboardInterrupt):
        # No retries, cleanup, or fallback to another path once a write is possible.
        return dict(base, status="UNKNOWN" if writing else "HOLD",
                    private_writes_possible=writing)


def main(argv=None, *, installed_root=None):
    result = _run(list(sys.argv[1:] if argv is None else argv), installed_root)
    try:
        if result["status"] == "REVIEW_COPY_SAVED":
            ui._emit(result)
            return 0
        print(json.dumps(result, sort_keys=True), file=sys.stderr, flush=True)
    except (Exception, KeyboardInterrupt):
        # No more output and no retry if delivery cannot be confirmed.
        pass
    return 2


_RECEIVER_FLAGS = ("--copy", "--copy-sha256")
_RECEIVER_HOLD = '{"status":"HOLD","execution":"NOT_RUN","authorized_dispatch":false,"release":false}'


def _receiver_options(argv):
    require(len(argv) == 2 * (len(scope._FLAGS) + len(_RECEIVER_FLAGS))
            and set(argv[::2]) == scope._FLAGS.union(_RECEIVER_FLAGS)
            and all(type(v) is str and v and not v.startswith("-") and "\0" not in v
                    for v in argv[1::2]), "RECEIVER_OPTIONS")
    tokens = dict(zip(argv[::2], argv[1::2]))
    picked = scope._options([value for i in range(0, len(argv), 2)
                             if argv[i] not in _RECEIVER_FLAGS for value in argv[i:i+2]])
    require(is_digest(tokens["--copy-sha256"]), "COPY_PIN")
    return picked, tokens["--copy"], tokens["--copy-sha256"]


def _receive(argv, installed_root):
    require(installed_root is not None, "INSTALLED_ONLY")
    root = Path(installed_root)
    picked, raw_path, expected_sha = _receiver_options(argv)
    paths, identities, source, proposal = scope._read_pair(picked, root)
    artifact = _stage(raw_path, root)
    require(artifact.suffix.lower() == ".json", "COPY_TYPE")
    initial = artifact.lstat()
    identity = scope._identity(initial)
    # Pair and third input must be distinct file objects, not just spellings.
    require(initial.st_ino and identity[:2] not in tuple(i[:2] for i in identities), "COPY_IDENTITY")
    data = _read_stable(artifact, _LIMIT, before=initial)
    require(compare_digest(digest(data), expected_sha), "COPY_PIN")
    changed, report = scope._inspect_exact(source, proposal, picked["--target"], picked["--symbol"])
    require(compare_digest(data, _record(changed, report)), "COPY_CONTENT")
    # Check all three identities again after reconstructing and comparing.
    scope._check_pair_identity((*paths, artifact), (*identities, identity))
    bounds = {k: report[k] for k in ("target", "symbol", "range", "source_sha256",
                                    "proposal_sha256", "proposed_sha256")}
    return dict(bounds, status="MATCH", origin="UNVERIFIED", execution="NOT_RUN",
                authorized_dispatch=False, release=False, copy_sha256=expected_sha)


def verify_main(argv=None, *, installed_root=None):
    """Check the exact existing copy format without creating another file."""
    try:
        result = _receive(list(sys.argv[1:] if argv is None else argv), installed_root)
        print(json.dumps(result, allow_nan=False, ensure_ascii=True, sort_keys=True), flush=True)
        return 0
    except (Exception, KeyboardInterrupt):
        try:
            print(_RECEIVER_HOLD, file=sys.stderr, flush=True)
        except (OSError, ValueError, KeyboardInterrupt):
            pass
        return 2
