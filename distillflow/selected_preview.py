"""One explicit selection, one local snapshot, one pinned offline preview.

Trusted ordinary Windows operator and private parent; local stdout is private
(includes the actual request), NOT telemetry. The challenge is confirmation,
not identity, data classification or a grant. No provider or retry path.
"""
import argparse
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import dataclass
from hmac import compare_digest
from io import StringIO
import json
import math
import os
from pathlib import Path
import sys

from . import edit_cli as edit
from . import handoff_review_cli as ui
from . import personal_prepare_cli as prepare
from . import workspace_preview as pane
from ._ollama import digest, require, wire
from .code_edit import _edit_task
from .edit_intent_preflight import ClarificationRequired, check_task, edit_intent_sha256


@dataclass(frozen=True)
class _Choice:
    source: str
    sha256: str
    length: str
    project: str
    symbol: str
    task: str
    work: str

    @property
    def target(self):
        return prepare._label(Path(self.source))

    @property
    def spec(self):
        return Path(self.work) / "snapshot" / "edit-spec.json"

    @property
    def out(self):
        return Path(self.work) / "preview.json"


def _parse(argv):
    names = {"--source", "--sha256", "--length", "--project", "--symbol", "--task", "--work"}
    require(len(argv) == 14 and set(argv[::2]) == names
            and all(type(x) is str and x and not x.startswith("-") and "\0" not in x
                    for x in argv[1::2]), "OPTIONS")
    picked = _Choice(**{key[2:]: val for key, val in zip(argv[::2], argv[1::2])})
    check_task(picked.task)
    source, work, _ = prepare._checked_scope(picked)
    # Retain R31's exact native spelling throughout validation and dispatch.
    return _Choice(**dict(vars(picked), source=str(source), work=str(work)))


def _metadata(choice, root, *, new=True):
    engine = prepare._engine()
    source, work = engine.local_path(choice.source), engine.local_path(choice.work)
    require(str(source) == choice.source and str(work) == choice.work
            and not source.is_relative_to(root) and not work.is_relative_to(root)
            and not root.is_relative_to(work), "SCOPE")
    engine.require_long_path(source)
    engine.require_long_path(work.parent if new else work)
    if new:
        edit._require_new_intent_output(work)
    info = engine.check_regular(source)
    require(info.st_size == int(choice.length) and info.st_ino, "VERSION")
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns


def _emit(record):
    if not sys.stdout.isatty():
        ui._emit(record)
        return
    # Keep Chinese readable at the console. Escape controls (including bidi
    # formatting), not the original text inside the intent or request.
    line = json.dumps(record, allow_nan=False, ensure_ascii=False)
    safe = "".join(c if c.isprintable() else json.dumps(c)[1:-1] for c in line)
    print(safe, flush=True)


def _confirm(choice, identity):
    start = ui._now()
    last = start

    def current():
        nonlocal last
        now = ui._now()
        require(math.isfinite(now) and start <= last <= now < start + 60, "EXPIRED")
        last = now
        return start + 60 - now

    display = dict(vars(choice), length=int(choice.length), target=choice.target,
                   spec=str(choice.spec), out=str(choice.out), status="CONFIRM",
                   timeout_seconds=60, authorized_dispatch=False,
                   action="LOCAL_SNAPSHOT_AND_PREVIEW_ONLY",
                   notice="只限已获许可的非敏感普通文件。仅本地快照及预览，写私有目录，不送不执行不应用。"
                          "确认请在 60 秒内输入本次 challenge 值。")
    nonce = ui._fresh_challenge()
    require(pane._pin(nonce), "CHALLENGE")
    token = digest(wire(["DF.SelectedPreview/1", display, identity, start, nonce]))
    challenge = "CONFIRM LOCAL " + token
    _emit(dict(display, challenge=challenge))
    given = ui._read_line(current())
    require(type(given) is bytes and compare_digest(given, challenge.encode("ascii")), "CONSENT")
    current()
    return current


class _Bounded(StringIO):
    def write(self, data):
        require(self.tell() + len(data) <= 16384, "LIMIT")
        return super().write(data)


def _receipt(call, args):
    # Both functions are synchronous in this verified one-action interpreter.
    # Don't reinterpret an exception, diagnostic or truncated line as success.
    output, errors = _Bounded(), _Bounded()
    with redirect_stdout(output), redirect_stderr(errors):
        code = call(args)
    raw = output.getvalue().encode("ascii")
    require(not errors.getvalue() and raw.endswith(b"\n") and raw.count(b"\n") == 1
            and b"\r" not in raw and type(code) is int, "RECEIPT")
    result = pane._decode(raw)
    if (call is prepare._prepare and code == 2
            and set(result) == {"status", "reason", "authorized_dispatch"}
            and result["status"] == "REJECTED" and result["authorized_dispatch"] is False
            and result["reason"] in ("HASH_MISMATCH", "LENGTH_MISMATCH", "EDIT_SCOPE")):
        raise prepare._Stop(result["reason"])
    require(code == 0, "UNCERTAIN")
    return result


def _prepare(choice):
    options = argparse.Namespace(**dict(vars(choice), work=str(choice.spec.parent)),
                                 approve_local_snapshot=True, retain_edit_intent_pin=True,
                                 dependency=None, dependency_length=None, dependency_sha256=None,
                                 approve_local_dependency=False)
    row = _receipt(prepare._prepare, options)
    require(set(row) == {"status", "spec", "authorized_dispatch", "manifest_sha256",
                         "edit_intent_sha256"} and row["status"] == "PREPARED"
            and row["authorized_dispatch"] is False and row["spec"] == str(choice.spec)
            and pane._pin(row["manifest_sha256"]) and pane._pin(row["edit_intent_sha256"]),
            "PREPARATION")
    manifest = row["manifest_sha256"]
    intent = edit_intent_sha256(dict(task=choice.task, target=choice.target, symbol=choice.symbol,
                                     required=[]), manifest)
    require(compare_digest(intent, row["edit_intent_sha256"]), "INTENT")
    return manifest, intent


def _request(doc, choice, manifest, row):
    require(set(doc) == {"manifest_sha256", "target", "symbol", "source_sha256", "context",
                         "selection", "reason", "request_sha256", "settings_sha256",
                         "status", "request_utf8"}
            and doc["status"] == "PREVIEW" and doc["manifest_sha256"] == manifest
            and doc["target"] == choice.target and doc["symbol"] == choice.symbol
            and doc["source_sha256"] == choice.sha256 and doc["context"] == "advised"
            and doc["selection"] == [[choice.target, 0, int(choice.length)]]
            and all(type(n) is int for n in doc["selection"][0][1:])
            and doc["request_sha256"] == row["request_sha256"], "ARTIFACT")
    request = doc["request_utf8"].encode("utf-8")
    require(digest(request) == row["request_sha256"], "REQUEST")
    body = pane._decode(request)
    messages = body.pop("messages")
    require(digest(wire(body)) == doc["settings_sha256"]
            and type(messages) is list and len(messages) == 1
            and set(messages[0]) == {"role", "content"} and messages[0]["role"] == "user",
            "MESSAGE")
    # Split by byte count, never by a sentinel which source or task can contain.
    prompt = messages[0]["content"].encode("utf-8")
    header = f"--- {choice.target} (current, byte 0) ---\n".encode()
    end = len(header) + int(choice.length)
    compiled = _edit_task(choice.task, choice.symbol, choice.target)
    require(prompt[:len(header)] == header and digest(prompt[len(header):end]) == choice.sha256
            and prompt[end:] == b"\n--- Task ---\n" + compiled.encode(), "BINDING")
    return doc["request_utf8"]


def _preview(choice, manifest, intent, current):
    args = argparse.Namespace(action="preview", context="advised", spec=str(choice.spec),
                              manifest_sha256=manifest, expected_edit_intent_sha256=intent,
                              out=str(choice.out), ledger=None, attempt_key=None,
                              approve_public_request=None)
    # A pinned manifest alone is not sufficient for this one-selection UI.
    # Check the site and project before R32 recovery, and keep the spec held
    # through the original preview's own two checks and exclusive write.
    engine = prepare._engine()
    path = edit._path(args.spec, ".json")
    with engine.held(path):
        spec, installation, entries = edit._catalog_inputs(args)
        require(installation.principal_id == "operator" and installation.project_id == choice.project
                and installation.database == str(path.parent / "local.p30db")
                and len(entries) == 1 and entries[0].label == choice.target
                and entries[0].previous is None and spec["task"] == choice.task
                and spec["target"] == choice.target and spec["symbol"] == choice.symbol
                and spec["required"] == [], "SITE")
        proof = spec["files"][choice.target]
        require(proof["expected_sha256"] == choice.sha256
                and proof["expected_bytes"] == int(choice.length)
                and edit_intent_sha256(spec, manifest) == intent, "SCOPE")
        current()
        row = _receipt(edit._run, args)
        require(set(row) == {"status", "request_sha256", "artifact_sha256"}
                and row["status"] == "PREVIEW" and pane._pin(row["request_sha256"])
                and pane._pin(row["artifact_sha256"]), "PREVIEW")
        artifact = edit._path(args.out, ".json")
        with engine.held(artifact) as (_, info):
            require(0 < info[1] <= 262144, "SIZE")
            with artifact.open("rb") as stream:
                raw = stream.read(262145)
            require(len(raw) == info[1] and digest(raw) == row["artifact_sha256"], "READBACK")
            request = _request(pane._decode(raw), choice, manifest, row)
    return dict(row, request_utf8=request, spec=args.spec, out=args.out,
                manifest_sha256=manifest, edit_intent_sha256=intent)


def _run(argv, root):
    base = dict(prepared=False, authorized_dispatch=False, site_state="NOT_STARTED")
    try:
        require(os.name == "nt" and root is not None and Path(__file__).resolve().parents[1] == root,
                "INSTALLATION")
        import ctypes
        require(not ctypes.WinDLL("shell32", use_last_error=True).IsUserAnAdmin(), "USER")
        choice = _parse(argv)
        identity = _metadata(choice, root)
    except ClarificationRequired as exc:
        return dict(base, status="CLARIFICATION_REQUIRED", reason="TASK_CONFLICT",
                    offset_basis="UTF8_ZERO_BASED_HALF_OPEN", ranges=exc.ranges,
                    truncated=exc.truncated)
    except Exception:
        return dict(base, status="REJECTED", reason="INPUT_OR_SCOPE")
    return _execute(choice, identity, root, base)


def _execute(choice, identity, root, base):
    try:
        current = _confirm(choice, identity)
    except (Exception, KeyboardInterrupt):
        return dict(base, status="NOT_APPROVED", reason="NO_CURRENT_CONSENT")
    try:
        require(_metadata(choice, root) == identity, "SOURCE_CHANGED")
        current()
        base.update(site_state="PRIVATE_WRITES_POSSIBLE", work=choice.work,
                    guidance="READ_ONLY_INSPECTION_NO_RETRY_OR_CLEANUP")
        pane._private_home(root, selected=Path(choice.work))
        current()
        manifest, intent = _prepare(choice)
        base["prepared"] = True
        require(_metadata(choice, root, new=False) == identity, "SOURCE_CHANGED")
        current()
        result = _preview(choice, manifest, intent, current)
        require(_metadata(choice, root, new=False) == identity, "SOURCE_CHANGED")
        current()
        return dict(result, prepared=True, authorized_dispatch=False,
                    site_state="VERIFIED", work=choice.work)
    except prepare._Stop as exc:
        if not base["prepared"]:
            return dict(base, status="REJECTED", reason=exc.reason)
    except (Exception, KeyboardInterrupt):
        pass
    return dict(base, status="HOLD", reason=("PREVIEW_UNCONFIRMED" if base["prepared"]
                                             else "PREPARATION_UNCONFIRMED"))


def main(argv, *, installed_root=None):
    try:
        result = _run(argv, installed_root)
        _emit(result)
        return 0 if result["status"] == "PREVIEW" else 2
    except (Exception, KeyboardInterrupt):
        # Broken output also invalidates success. Never re-emit or repeat.
        return 2
