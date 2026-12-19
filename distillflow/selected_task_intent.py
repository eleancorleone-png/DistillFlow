"""Prepare an offline W06 input from explicit local task and optional reference text."""
import base64
import codecs
import hmac
import json
import os
import re
import sys
from pathlib import Path

from .intent import Source, render_intent
from .state import canonical, digest
from .task_result_handoff import _read_stable, _stage


_MAX_INPUT = 8192
_MAX_RENDER = 65536
_MAX_PACKET = 96 * 1024
_MAX_DRAFT = 12 * 1024
_MAX_REFERENCE = 4096
_REFERENCE_SCHEMA = "DF-LOCAL-REFERENCE-INPUT/1"
_DRAFT_SCHEMA = "DF-LOCAL-DRAFT/1"
_REFERENCE_DRAFT_SCHEMA = "DF.W06.SELECTED_REFERENCE_DRAFT/1"
_REFERENCE_DRAFT_OPTIONS = ("--reference-draft-capsule", "--capsule-sha256",
                            "--task-sha256", "--reference-sha256")


def _b64_limit(raw_limit):
    return 4 * ((raw_limit + 2) // 3)


# Compact canonical ASCII JSON plus its one binary LF. This carries both
# maximum-size original members without imposing a smaller 060 input bound.
_MAX_REFERENCE_DRAFT = (len(canonical(dict(schema=_REFERENCE_DRAFT_SCHEMA,
                                          task_b64="", reference_b64=""))) + 1
                        + _b64_limit(_MAX_INPUT) + _b64_limit(_MAX_REFERENCE))
_HEX = re.compile(r"[0-9a-f]{64}")
_PROTECTED_MARKERS = (".git", ".distillflow", ".handoff")
_MANAGED_PARTS = {*_PROTECTED_MARKERS, "restaged-task"}
_MANAGED_FILES = {
    "approved.json", "receiver.json", "capture.json", "request.raw.json",
    "provider.raw.json", "result.json", "task-result.json", "state.json",
    "integration-receipt.json",
}
_STATE_SUFFIXES = (".sqlite", ".sqlite-wal", ".sqlite-shm", ".sqlite3", ".db")
_SAFETY = dict(dispatch=False, release=False, execution_eligible=False,
               formal_acceptance=False)
_HOLD = dict(_SAFETY, status="HOLD", reason="TASK_INTENT_UNAVAILABLE")


def _selected_path(value, installed_root):
    path = _stage(value, Path(installed_root))
    # Known management locations only; filenames cannot classify private data.
    if (str(path) != value or any(part.casefold() in _MANAGED_PARTS for part in path.parts)
            or path.name.casefold() in _MANAGED_FILES
            or path.name.casefold().endswith(_STATE_SUFFIXES)
            or any(os.path.lexists(parent / marker) for parent in path.parents
                   for marker in _PROTECTED_MARKERS)):
        raise ValueError("select ordinary text outside managed roots")
    return path


def _text(raw):
    if type(raw) is not bytes or not 0 < len(raw) <= _MAX_INPUT or raw.startswith(codecs.BOM_UTF8):
        raise ValueError("bounded UTF-8 without BOM required")
    text = raw.decode("utf-8", errors="strict")
    if not text.strip() or any(
            (ord(ch) < 32 and ch not in "\t\r\n") or 127 <= ord(ch) <= 159 for ch in text):
        raise ValueError("nonblank text without control characters required")
    return text


def _read_pinned(value, expected, installed_root, limit):
    if type(expected) is not str or not _HEX.fullmatch(expected):
        raise ValueError("explicit SHA-256 required")
    path = _selected_path(value, installed_root)
    raw = _read_stable(path, limit)
    if not hmac.compare_digest(digest(raw), expected):
        raise ValueError("selected bytes did not match")
    return raw


def _prepare_raw(raw, expected):
    text = _text(raw)
    source = Source.capture("selected-local-task", raw)
    rendered = render_intent(source, representation="json", limit=_MAX_RENDER,
                             allow_raw_fallback=False)
    if rendered.mode == "clarify":
        return dict(_SAFETY, status="CLARIFY", reason="CONFLICTING_OR_UNSPECIFIED_INTENT",
                    clarification_ranges=rendered.clarification_ranges)
    if rendered.mode != "json" or rendered.source_sha256 != expected:
        raise ValueError("request unavailable")
    fields = json.loads(rendered.payload)["records"]
    is_verbatim = len(fields) == 1 and fields[0]["role"] == "verbatim"
    if is_verbatim and any(
            (line.startswith("Ambiguity: ") and line[len("Ambiguity: "):].strip())
            or (line.startswith("Conflict: ") and line[len("Conflict: "):].strip())
            for line in re.split(r"[\r\n]", text)):
        # W06 treats mixed syntax as opaque; don't mint a packet carrying a
        # recognized explicit hold marker in otherwise unstructured text.
        raise ValueError("mixed explicit clarification marker")
    return dict(
        _SAFETY, status="UNSENT", origin="UNVERIFIED", selected_sha256=expected,
        representation="verbatim" if is_verbatim else "structured",
        instruction_request=dict(original_b64=base64.b64encode(rendered.payload).decode("ascii"),
                                 sha256=digest(rendered.payload), source_sha256=expected),
    )


def _pipe_fd():
    import stat

    fd = sys.stdin.fileno()
    if os.name == "nt":
        import ctypes
        import msvcrt
        from ctypes import wintypes

        handle = msvcrt.get_osfhandle(fd)
        if handle in (-1, -2, 0):
            raise ValueError("stdin has no native pipe handle")
        api = ctypes.WinDLL("kernel32", use_last_error=True)
        file_type = api.GetFileType
        file_type.argtypes = (wintypes.HANDLE,)
        file_type.restype = wintypes.DWORD
        pipe_info = api.GetNamedPipeInfo
        pipe_info.argtypes = (wintypes.HANDLE,) + (ctypes.POINTER(wintypes.DWORD),) * 4
        pipe_info.restype = wintypes.BOOL
        flags = wintypes.DWORD()
        if file_type(handle) != 3 or not pipe_info(handle, ctypes.byref(flags), None, None, None):
            raise ValueError("stdin is not an identified Windows pipe")
        msvcrt.setmode(fd, os.O_BINARY)
    elif not sys.platform.startswith("linux") or not stat.S_ISFIFO(os.fstat(fd).st_mode):
        raise ValueError("stdin is not an identified Linux pipe")
    return fd


def _pipe_projection(raw):
    """Return the native comparison packet and its exact 084 PIPE/1 wire bytes."""
    observed = digest(raw)
    packet = _prepare_raw(raw, observed)
    envelope = dict(packet)
    envelope.pop("selected_sha256", None)
    envelope.update(schema="DF.W06.TASK.INTENT.PIPE/1",
                    source_kind="EXPLICIT_STDIN_PIPE", observed_sha256=observed,
                    independent_pin="NOT_PROVIDED")
    wire = canonical(envelope) + b"\n"
    if len(wire) > _MAX_PACKET:
        raise ValueError("pipe response exceeds bound")
    return packet, wire


def pipe_main():
    """Private worker entry. The installed launcher verifies sources first."""
    try:
        fd = _pipe_fd()
        raw = bytearray()
        while len(raw) <= _MAX_INPUT:
            chunk = os.read(fd, _MAX_INPUT + 1 - len(raw))
            if not chunk:
                break
            raw.extend(chunk)
        raw = bytes(raw)
        packet, wire = _pipe_projection(raw)
    except (OSError, ValueError, TypeError, AttributeError, RecursionError):
        return 2
    sys.stdout.buffer.write(wire)
    return 0 if packet["status"] == "UNSENT" else 2


def prepare(value, expected, installed_root):
    return _prepare_raw(_read_pinned(value, expected, installed_root, _MAX_INPUT), expected)


def _prepare_reference_task(raw, expected):
    if not hmac.compare_digest(digest(raw), expected):
        raise ValueError("selected task bytes did not match")
    packet = _prepare_raw(raw, expected)
    if len(canonical(packet)) + len(os.linesep) > _MAX_PACKET:
        raise ValueError("task packet limit")
    return packet


def _assemble_reference(packet, original, reference_expected):
    if len(original) > _MAX_REFERENCE or not hmac.compare_digest(digest(original), reference_expected):
        raise ValueError("selected reference bytes did not match")
    _text(original)  # Validate ordinary UTF-8 text, never interpret its roles.
    result = dict(packet, schema=_REFERENCE_SCHEMA, reference_only=dict(
        role="reference_only", source="manually_selected_local_file",
        origin="UNVERIFIED", original_b64=base64.b64encode(original).decode("ascii"),
        sha256=reference_expected))
    if len(canonical(result)) + len(os.linesep) > _MAX_PACKET:
        raise ValueError("machine packet limit")
    return result


def _selected_reference_task(value, expected, installed_root):
    task = _selected_path(value, installed_root)
    task_stat = task.lstat()
    raw = _read_stable(task, _MAX_INPUT, before=task_stat)
    return task, task_stat, raw, _prepare_reference_task(raw, expected)


def _read_distinct_reference(task, task_stat, reference_value, installed_root):
    reference = _selected_path(reference_value, installed_root)
    reference_stat = reference.lstat()
    # Path handles Windows case-folding; identity also covers aliases whose
    # spellings differ but are backed by the same selected file.
    if task == reference or os.path.samestat(task_stat, reference_stat):
        raise ValueError("task and reference must be different files")
    return _read_stable(reference, _MAX_REFERENCE, before=reference_stat)


def _prepare_with_reference(value, expected, reference_value, reference_expected, installed_root,
                            *, emit_capsule=False):
    """Build the same bounded 060 packet for the CLI, preview or explicit handoff."""
    if not all(type(pin) is str and _HEX.fullmatch(pin) for pin in (expected, reference_expected)):
        raise ValueError("independent SHA-256 values required")
    # Do not examine the reference path until W06 yields a complete request.
    task, task_stat, raw, packet = _selected_reference_task(value, expected, installed_root)
    if packet["status"] != "UNSENT":
        return packet

    original = _read_distinct_reference(task, task_stat, reference_value, installed_root)
    result = _assemble_reference(packet, original, reference_expected)
    if emit_capsule:
        return dict(schema=_REFERENCE_DRAFT_SCHEMA,
                    task_b64=base64.b64encode(raw).decode("ascii"),
                    reference_b64=result["reference_only"]["original_b64"])
    return result


def _prepare_with_mismatch_verdict(value, expected, verdict_value, verdict_expected, installed_root):
    """Carry only an explicit mismatch bound to the freshly prepared W06 request."""
    if not all(type(pin) is str and _HEX.fullmatch(pin) for pin in (expected, verdict_expected)):
        raise ValueError("independent SHA-256 values required")
    task, task_stat, _, packet = _selected_reference_task(value, expected, installed_root)
    if packet["status"] != "UNSENT":
        return packet

    original = _read_distinct_reference(task, task_stat, verdict_value, installed_root)
    if not hmac.compare_digest(digest(original), verdict_expected):
        raise ValueError("selected verdict bytes did not match")
    # The shared 082 parser only validates bytes. It does not reopen role files
    # or reevaluate the proposal; the local import avoids a module import cycle.
    from .selected_integer_review import _validate_bound_verdict_bytes
    record, status = _validate_bound_verdict_bytes(original)
    binding = record["binding"]
    if (status != "CANDIDATE_MISMATCH"
            or binding["task_source_sha256"] != packet["selected_sha256"]
            or binding["task_request_sha256"] != packet["instruction_request"]["sha256"]):
        raise ValueError("mismatch verdict is not bound to the selected task")
    return _assemble_reference(packet, original, verdict_expected)


def _unique_draft_object(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate capsule key")
    return obj


def _decode_draft_member(encoded, limit):
    raw = base64.b64decode(encoded, validate=True)
    if not 0 < len(raw) <= limit or base64.b64encode(raw).decode("ascii") != encoded:
        raise ValueError("draft member bound or encoding")
    return raw


def _read_reference_draft(value, wire_expected, task_expected, reference_expected, installed_root):
    if not all(type(pin) is str and _HEX.fullmatch(pin)
               for pin in (wire_expected, task_expected, reference_expected)):
        raise ValueError("three independent SHA-256 values required")
    wire = _read_pinned(value, wire_expected, installed_root, _MAX_REFERENCE_DRAFT)
    body = wire[:-1]
    parsed = json.loads(body.decode("ascii"), object_pairs_hook=_unique_draft_object)
    if (not wire.endswith(b"\n") or type(parsed) is not dict
            or set(parsed) != {"schema", "task_b64", "reference_b64"}
            or any(type(member) is not str for member in parsed.values())
            or parsed["schema"] != _REFERENCE_DRAFT_SCHEMA
            or not 0 < len(parsed["task_b64"]) <= _b64_limit(_MAX_INPUT)
            or not 0 < len(parsed["reference_b64"]) <= _b64_limit(_MAX_REFERENCE)
            or body != canonical(parsed)):
        raise ValueError("selected reference draft capsule shape")
    return parsed


def _prepare_reference_draft_baseline(parsed, task_expected):
    raw = _decode_draft_member(parsed["task_b64"], _MAX_INPUT)
    return raw, _prepare_reference_task(raw, task_expected)


def _assemble_reference_draft(packet, parsed, reference_expected):
    original = _decode_draft_member(parsed["reference_b64"], _MAX_REFERENCE)
    return _assemble_reference(packet, original, reference_expected)


def _receive_reference_draft(value, wire_expected, task_expected, reference_expected, installed_root):
    parsed = _read_reference_draft(value, wire_expected, task_expected, reference_expected,
                                   installed_root)
    # The reference remains encoded until the baseline task yields native UNSENT.
    _, packet = _prepare_reference_draft_baseline(parsed, task_expected)
    if packet["status"] != "UNSENT":
        return packet
    return _assemble_reference_draft(packet, parsed, reference_expected)


def _draft_capsule(raw, expected, packet):
    if (packet["status"] != "UNSENT" or packet["representation"] != "structured"
            or len(canonical(packet)) + 1 > _MAX_PACKET):
        raise ValueError("structured prepared draft required")
    return dict(schema=_DRAFT_SCHEMA, source_b64=base64.b64encode(raw).decode("ascii"),
                source_sha256=expected, prepared_sha256=digest(canonical(packet)))


def _load_draft(wire):
    if not 0 < len(wire) <= _MAX_DRAFT:
        raise ValueError("draft capsule limit")
    body = wire[:-2] if wire.endswith(b"\r\n") else wire[:-1] if wire.endswith(b"\n") else wire
    if b"\n" in body or b"\r" in body:
        raise ValueError("single draft capsule required")
    parsed = json.loads(body.decode("ascii"))
    if (type(parsed) is not dict
            or set(parsed) != {"schema", "source_b64", "source_sha256", "prepared_sha256"}
            or any(type(value) is not str for value in parsed.values())
            or parsed["schema"] != _DRAFT_SCHEMA
            or not _HEX.fullmatch(parsed["source_sha256"])
            or not _HEX.fullmatch(parsed["prepared_sha256"])
            or len(parsed["source_b64"]) > 4 * ((_MAX_INPUT + 2) // 3)
            or body != canonical(parsed)):
        raise ValueError("draft capsule shape")
    raw = base64.b64decode(parsed["source_b64"], validate=True)
    pin = parsed["source_sha256"]
    if not hmac.compare_digest(digest(raw), pin):
        raise ValueError("draft source digest")
    prepared = _prepare_raw(raw, pin)
    rebuilt = _draft_capsule(raw, pin, prepared)
    if not hmac.compare_digest(canonical(rebuilt), body):
        raise ValueError("draft prepared binding")
    return raw, pin, prepared


def _read_draft(value, expected, installed_root):
    return _load_draft(_read_pinned(value, expected, installed_root, _MAX_DRAFT))


def main(argv, *, installed_root):
    capsule = False
    reference_capsule = False
    try:
        retain = len(argv) == 5 and argv[-1] == "--retain-draft"
        emit_reference = len(argv) == 9 and argv[-1] == "--emit-reference-draft-capsule"
        reference = (len(argv) == 8 or emit_reference) and argv[4:8:2] == [
            "--reference-file", "--reference-sha256"]
        receive_reference = len(argv) == 8 and tuple(argv[::2]) == _REFERENCE_DRAFT_OPTIONS
        receive_draft = len(argv) == 4 and argv[::2] == [
            "--draft-capsule", "--draft-capsule-sha256"]
        mismatch_verdict = len(argv) == 8 and argv[::2] == [
            "--file", "--sha256", "--mismatch-verdict", "--mismatch-verdict-sha256"]
        args = argv[:4] if retain or reference else argv
        if mismatch_verdict:
            result = _prepare_with_mismatch_verdict(*argv[1::2], installed_root)
        elif receive_reference:
            result = _receive_reference_draft(*argv[1::2], installed_root)
        elif receive_draft:
            _, _, result = _read_draft(argv[1], argv[3], installed_root)
        else:
            if len(args) != 4 or args[::2] != ["--file", "--sha256"]:
                raise ValueError("select exactly one text file and digest")
            if reference:
                result = _prepare_with_reference(args[1], args[3], argv[5], argv[7], installed_root,
                                                 emit_capsule=emit_reference)
                reference_capsule = result.get("schema") == _REFERENCE_DRAFT_SCHEMA
            elif retain:
                raw = _read_pinned(args[1], args[3], installed_root, _MAX_INPUT)
                result = _prepare_raw(raw, args[3])
                if result["status"] != "CLARIFY":
                    result = _draft_capsule(raw, args[3], result)
                    capsule = True
            else:
                result = prepare(args[1], args[3], installed_root)
        wire = canonical(result)
        if reference_capsule:
            limit, ending = _MAX_REFERENCE_DRAFT, 1
        elif capsule:
            limit, ending = _MAX_DRAFT, 2
        else:
            limit = _MAX_PACKET
            ending = len(os.linesep) if reference or receive_reference or mismatch_verdict else 1
        if len(wire) + ending > limit:
            raise ValueError("machine packet limit")
    except (OSError, ValueError, TypeError, RecursionError, KeyboardInterrupt):
        capsule = reference_capsule = False
        result = _HOLD
        wire = canonical(result)
    try:
        if reference_capsule:
            # Make the exact wire stable on both operating systems. Keep native
            # 058/060 output and 060 receiver output on their existing pathways.
            sys.stdout.buffer.write(wire + b"\n")
            sys.stdout.buffer.flush()
        else:
            print(wire.decode("ascii"), flush=True)
    except (OSError, ValueError):
        return 2
    return 0 if capsule or reference_capsule or result["status"] == "UNSENT" else 2
