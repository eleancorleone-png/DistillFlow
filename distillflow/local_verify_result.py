"""Explicitly keep and reopen one real 110 locally bound verdict."""

from base64 import b64decode
from hmac import compare_digest
import json
import os
from pathlib import Path
import re
from secrets import token_hex
import sys
from time import monotonic
from unicodedata import category

from .current_offline_draft_verify import (
    _MAX_RESULT, _RESULT, _SAFETY, _VERIFY, _arguments as _verify_arguments, _binding_sha256,
    _current_snapshot, _evaluate,
    _read_current, _RETAINED_ORIGINAL_LEAF, _REVISED_RESULT_LEAF,
)
from .handoff_review_cli import _read_line
from .one_local_reviewed_revision import (
    _BASE, _EXTENDED, _REVISION, _LIMIT as _REVISION_LIMIT, operate as _revision_operate,
    _emit_exact as _emit_exact_revision_receipt, _identity as _revision_input_identity,
)
from .personal_draft_workspace import (
    _DRAFT, _MAX_PROJECT, _PROJECT, _PROJECT_SCHEMA, _SCOPE, _WriteUnknown, _document,
    _need, _project_id, _publish, _read_file,
)
from .pure_integer_data import _MAX_VALUE
from .selected_integer_review import _MAX_CASES, _PROPOSAL_ROLES
from .selected_task_intent import _HEX, _MAX_PACKET
from .state import canonical, digest

_LEAF = _RETAINED_ORIGINAL_LEAF
_ENVELOPE = "DF-LOCAL-OFFLINE-VERIFY-KEEP/1"
_HOLD = "LOCAL_VERIFY_RESULT_HOLD"
_UNKNOWN = "LOCAL_VERIFY_RESULT_WRITE_UNKNOWN"
_LIMIT = _MAX_RESULT + 4096
_REVISED_ENVELOPE = "DF-LOCAL-REVIEWED-REVISION-VERIFY-KEEP/1"
_REVISED_RESULT_LIMIT = _LIMIT + 1024
_SELECTION = "selection.json"
_SELECTION_SCHEMA = "DF-LOCAL-PREVIEW-SELECTION/1"
_SELECTION_LAUNCH_PIN = "6f5ef8fd094e1eacefee3c577bc127bee7644f7444dd16d8ff85024039f9123e"
_SELECTION_LIMIT = 16384
_SELECTION_LABEL = "distillflow-personal-cloud@0.92.0"


def _line(wire):
    _need(sys.stdout.buffer.write(wire) == len(wire))
    sys.stdout.buffer.flush()


def _emit(record):
    _line(canonical(record) + b"\n")


def _validate_result(row, snapshot, roles):
    current = snapshot["current"]
    const = dict(_SAFETY, schema=_RESULT, scope=_SCOPE, origin="UNVERIFIED", current=current,
                 project_id=snapshot["project"]["project_id"],
                 binding_sha256=_binding_sha256(snapshot, roles))
    _need(type(row) is dict and row.keys() == const.keys() | {"status", "comparison"}
          and all(type(row[key]) is type(value) and row[key] == value
                  for key, value in const.items()))
    comparison = row["comparison"]
    _need(type(comparison) is dict and set(comparison) == {"cases", "baseline_totals", "candidate_totals"})
    cases = comparison["cases"]
    _need(type(cases) is list and 1 <= len(cases) <= _MAX_CASES)
    totals = {role: {"matched": 0, "mismatch": 0} for role in ("baseline", "candidate")}

    def bounded(number):
        return type(number) is int and abs(number) <= _MAX_VALUE

    for number, case in enumerate(cases, 1):
        _need(type(case) is dict and set(case) == {"number", "expected", "baseline", "candidate"}
              and type(case["number"]) is int and case["number"] == number and bounded(case["expected"]))
        for role, tally in totals.items():
            observed = case[role]
            _need(type(observed) is dict and set(observed) == {"actual", "status"}
                  and bounded(observed["actual"]))
            status = "matched" if observed["actual"] == case["expected"] else "mismatch"
            _need(observed["status"] == status)
            tally[status] += 1
    for role, tally in totals.items():
        actual = comparison[role + "_totals"]
        _need(type(actual) is dict and actual == tally and all(type(x) is int for x in actual.values()))
    _need(row["status"] == ("LOCAL_CANDIDATE_MISMATCH" if totals["candidate"]["mismatch"]
                            else "LOCAL_CANDIDATE_MATCHED"))


def _open_record(root, snapshot):
    return _validated_record(_document(root / _LEAF, _LIMIT), snapshot)


def _validated_record(saved, snapshot):
    _need(saved.keys() == {"schema", "workspace", "roles", "result", "result_sha256"}
          and saved["schema"] == _ENVELOPE and saved["workspace"] == snapshot)
    roles = saved["roles"]
    _need(type(roles) is list and len(roles) == len(_PROPOSAL_ROLES)
          and all(type(pair) is list and len(pair) == 2 and pair[0] == role
                  and type(pair[1]) is str and _HEX.fullmatch(pair[1])
                  for pair, role in zip(roles, _PROPOSAL_ROLES)))
    result = saved["result"]
    wire = canonical(result) + b"\n"
    _need(len(wire) <= _MAX_RESULT and digest(wire) == saved["result_sha256"])
    _validate_result(result, snapshot, roles)
    return saved


def _bound_retained_original(root, seal, project_id, binding):
    # Exact original lineage, never relabel the old retained result as current
    # even if this read occurs after an accepted later revision.
    snapshot, _, active = _read_current(root, seal, project_id, _BASE)
    _need(snapshot["current"] == "ORIGINAL" and active["status"] == "UNSENT")
    raw, facts = _read_file(root / _LEAF, _LIMIT)
    saved = json.loads(raw.decode("ascii"))
    _need(type(saved) is dict and canonical(saved) == raw)
    _need(compare_digest(_validated_record(saved, snapshot)["result"]["binding_sha256"], binding))
    return raw, (facts.st_dev, facts.st_ino, facts.st_size, facts.st_mtime_ns, facts.st_ctime_ns)


def _after_original_result(action, argv, installed_root, guard):
    _need(len(argv) >= 6 and argv[:6:2] ==
          ["--directory", "--project-id", "--expected-original-binding-sha256"])
    raw, project_id, binding = argv[1:6:2]
    project_id = _project_id(project_id)
    _need(_HEX.fullmatch(binding))
    directory = Path(raw)
    if action == "open-revised-after-retained":
        _need(len(argv) == 6)
        layout = _EXTENDED | {_LEAF}
        with guard(raw, installed_root, expected_entries=layout, personal_draft=True) as seal:
            kept = _bound_retained_original(directory, seal, project_id, binding)
            snapshot, _, active = _read_current(directory, seal, project_id, _EXTENDED)
            _need(snapshot["current"] == "REVISION" and active["status"] == "UNSENT")
            with guard(raw, installed_root, expected_entries=layout, personal_draft=True) as observed:
                _need(observed == seal and _current_snapshot(directory, seal, project_id, _EXTENDED) == snapshot
                      and _bound_retained_original(directory, seal, project_id, binding) == kept)
        _emit(dict(schema="DF-LOCAL-REVISED-AFTER-RETAINED-ORIGINAL/1",
                   status="LOCAL_REVISED_DRAFT_STATUS_ONLY", current="REVISION", draft_status="UNSENT",
                   retained_result_scope="ORIGINAL", revision_result_status="NOT_RETAINED",
                   task_completion="UNKNOWN"))
        return 0

    operation = "retain" if action == "revise-retained-original" else action
    result = _revision_operate([operation, *argv[:4], *argv[6:]], installed_root, guard=guard,
                               retained_original=(_LEAF, binding, _bound_retained_original))
    if action in ("revise-retained-original", "review-and-revise-retained-original"):
        result = dict(result, retained_original_preserved=True)
        try:
            if action == "review-and-revise-retained-original":
                _emit_exact_revision_receipt(canonical(result) + b"\n")
            else:
                _emit(result)
        except (Exception, KeyboardInterrupt) as error:
            raise _WriteUnknown from error
    else:
        _emit(result)
    return 0


def _confirmed_intent(active):
    # The guarded _read_current already bound this canonical W06 frame to the
    # saved source and active lineage. This is a projection, not a new parser
    # for user text, a path detector, or permission to transfer it.
    frame = json.loads(b64decode(active["instruction_request"]["original_b64"], validate=True))
    _need(type(frame) is dict
          and frame.keys() == {"schema_version", "task_id", "source_sha256", "records",
                               "protected_spans", "ambiguities"}
          and frame["schema_version"] == "1" and frame["ambiguities"] == []
          and type(frame["records"]) is list and type(frame["protected_spans"]) is list)
    paths = []
    for span in frame["protected_spans"]:
        _need(type(span) is dict and span.keys() == {"kind", "start", "end", "sha256", "bytes_b64"})
        if span["kind"] == "path":
            paths.append((span["start"], span["end"]))
    selected, seen, total = [], set(), 0
    for row in frame["records"]:
        _need(type(row) is dict and row.keys() == {"role", "text", "ranges"})
        role, value, ranges = row["role"], row["text"], row["ranges"]
        if role in ("inferred", "suggested"):
            continue
        _need(role == ("goal" if not selected else "confirmed")
              and type(value) is str and value.strip() and value not in seen
              and type(ranges) is list and len(ranges) == 1
              and type(ranges[0]) is list and len(ranges[0]) == 2)
        start, end = ranges[0]
        size = len(value.encode("utf-8"))
        _need(type(start) is int and type(end) is int and 0 <= start < end
              and size == end - start and 0 < size <= 1024
              and len(selected) < 8 and total + size <= 4096
              and not any(category(ch) in ("Cc", "Cf", "Zl", "Zp") for ch in value)
              and not any(lo < end and start < hi for lo, hi in paths))
        selected.append(dict(role=role, text=value))
        seen.add(value)
        total += size
    _need(len(selected) >= 2)
    return selected


def _open(argv, installed_root, guard, *, selection_nonce=None, from_folder=False, private_sink=None):
    _need(private_sink is None or (from_folder and callable(private_sink)))
    if from_folder:
        _need(selection_nonce is not None and len(argv) == 2 and argv[0] == "--directory")
        directory, project_id, tail = argv[1], None, []
    else:
        _need(argv[:4:2] == ["--directory", "--project-id"] and len(argv) >= 4)
        directory, project_id, tail = argv[1], _project_id(argv[3]), argv[4:]
    preview = (len(tail) in (3, 4)
               and tail[:2] == ["--continuation-preview", "--expected-binding-sha256"]
               and tail[3:] in ([], ["--include-confirmed-intent"]))
    resume_status = (len(tail) == 3
                     and tail[:2] == ["--resume-status", "--expected-binding-sha256"])
    _need(tail in ([], ["--original"]) or ((preview or resume_status) and _HEX.fullmatch(tail[2])))
    _need(selection_nonce is None or (not tail and re.fullmatch(r"[0-9a-f]{32}", selection_nonce)))
    root = Path(directory)
    with guard(directory, installed_root, personal_draft=True,
               expected_entry_sets=(_BASE | {_LEAF}, _EXTENDED | {_LEAF})) as (seal, entries):
        lineage = entries - {_LEAF}
        if from_folder:
            # Derive the identity only from the named control file AFTER the
            # exact private root and all its permitted leaves are held.
            project = _document(root / _PROJECT, _MAX_PROJECT)
            project_id = _project_id(project.get("project_id"))
            _need(project == dict(schema=_PROJECT_SCHEMA, project_id=project_id, root_binding=seal))
        snapshot, original, active = _read_current(root, seal, project_id, lineage)
        record = _open_record(root, snapshot)
        current = snapshot["current"]
        if selection_nonce is not None:
            # Private controller readback returns only identity and binding;
            # draft, project path and result body never leave the product here.
            binding = record["result"]["binding_sha256"]
            _need(active["status"] == "UNSENT" and _HEX.fullmatch(binding))
            response = dict(status="LOCAL_FOLDER_SELECTION_V1" if from_folder else "LOCAL_SELECTION_V1",
                            nonce=selection_nonce,
                            project_id=project_id, current=current, binding_sha256=binding)
        elif resume_status:
            _need(active["status"] == "UNSENT"
                  and compare_digest(tail[2], record["result"]["binding_sha256"]))
            response = dict(schema="DF-LOCAL-RESUME-STATUS/1", status="LOCAL_RESUME_STATUS_ONLY",
                            retained_result_binding="MATCH", draft_status="UNSENT",
                            task_completion="UNKNOWN")
        elif preview:
            verdict = record["result"]
            _need(active["status"] == "UNSENT" and compare_digest(tail[2], verdict["binding_sha256"]))
            response = dict(schema="DF-LOCAL-CONTINUATION-PREVIEW/1",
                            status="LOCAL_PREVIEW_ONLY", current=current,
                            binding_sha256=verdict["binding_sha256"], draft_status="UNSENT",
                            local_verdict=verdict["status"], origin="UNVERIFIED",
                            verification_scope="BOUNDED_LOCAL_INTEGER_CASES",
                            task_completion="UNKNOWN")
            if len(tail) == 4:
                response["schema"] = "DF-LOCAL-CONTINUATION-INTENT-PREVIEW/1"
                response["intent"] = _confirmed_intent(active)
        else:
            selected = "ORIGINAL" if tail else current
            response = dict(status="LOCAL_VERIFY_RESULT_OPENED", project_id=project_id, current=current,
                            selected=selected, draft=original if selected == "ORIGINAL" else active,
                            result=record["result"])
        wire = canonical(response) + b"\n"
        _need(len(wire) <= _MAX_PACKET + _MAX_RESULT + 512)
        with guard(directory, installed_root, personal_draft=True, expected_entries=entries) as observed:
            _need(observed == seal and _current_snapshot(root, seal, project_id, lineage) == snapshot
                  and _open_record(root, snapshot) == record)
        if not resume_status:
            if private_sink is None:
                _line(wire)
            else:
                private_sink(response)
    if resume_status:
        # Emit only after both guards and their closing checks succeeded.
        _line(wire)
    return 0


def _isolated_windows_entry():
    return os.name == "nt" and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode


def verify_private_custody_on_reopen(directory, *, installed_root, guard, pin, reserve,
                                     get_exact_version):
    """Private controller hook only; not a CLI, MCP method, or source of grants."""
    if not _isolated_windows_entry():
        return "UNKNOWN"
    from .local_custody_reopen import verify_reopened_evidence

    def open_current():
        selection = []
        _open(["--directory", directory], installed_root, guard, from_folder=True,
              selection_nonce=token_hex(16), private_sink=selection.append)
        _need(len(selection) == 1)
        return selection[0]

    return verify_reopened_evidence(pin=pin, reserve=reserve, open_current=open_current,
                                    get_exact_version=get_exact_version)


def _registration_bytes(launcher, root, project, binding, candidate):
    return json.dumps(dict(schema=_SELECTION_SCHEMA, product_commit=candidate,
                           launcher=str(launcher), workspace=str(root), project=project,
                           selector=token_hex(16), binding=binding),
                      sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")


def _registration_build(installed_root):
    # The immutable installed bootstrap has already verified provenance and
    # the complete package. Bind this later read to the exact object and bytes,
    # and never place a legacy build ID in a new installed descriptor.
    provenance, info = _read_file(installed_root / "SOURCE-PROVENANCE.json", 262144)
    record = json.loads(provenance)
    candidate = record["candidate_commit"]
    _need(type(candidate) is str and re.fullmatch(r"[0-9a-f]{40}", candidate) and
          record["schema"] == "DF-PERSONAL-CLOUD-SOURCE/2")
    return provenance, info, candidate


def _decode_private(raw, role):
    sizes = {"register-v1": 6, "register-v2": 7, "open-v1": 5, "select-v1": 4, "select-folder-v1": 3}
    _need(role in sizes and 0 < len(raw) <= 2048)
    row = json.loads(raw.decode("ascii"))
    _need(type(row) is list and len(row) == sizes[role]
          and all(type(x) is str and x and "\x00" not in x for x in row)
          and row[0] == role and re.fullmatch("[0-9a-f]{32}", row[1])
          and raw == json.dumps(row, separators=(",", ":")).encode("ascii"))
    if role == "register-v2":
        _need(re.fullmatch(r"[0-9a-f]{64}", row[-1]))
    return row[1], row[2:]


# One installed launcher process consumes exactly one request. Never cache
# a challenge across processes. A fresh registration still needs live consent.
from threading import Lock as _RequestLock
_request_once = _RequestLock()


def _private_request(argv):
    _need(_request_once.acquire(blocking=False))
    import msvcrt
    from threading import Timer
    _need(len(argv) == 2 and re.fullmatch("[1-9][0-9]{0,19}", argv[1]))
    import stat
    _need(stat.S_ISFIFO(os.fstat(sys.stdout.fileno()).st_mode))
    handle = int(argv[1])
    os.set_handle_inheritable(handle, False)
    timer = Timer(5, os._exit, args=(2,))
    timer.daemon = True
    timer.start()
    try:
        with os.fdopen(msvcrt.open_osfhandle(handle, os.O_BINARY | os.O_RDONLY), "rb") as stream:
            _need(stat.S_ISFIFO(os.fstat(stream.fileno()).st_mode))
            return _decode_private(stream.read(2049), argv[0])
    finally:
        timer.cancel()


def _register(argv, installed_root, guard, *, nonce=None, expected_binding=None):
    _need(len(argv) == 8 and argv[::2] == [
        "--directory", "--project-id", "--registration-directory", "--current"])
    directory, project_id, destination, selected = argv[1::2]
    project_id = _project_id(project_id)
    root, stage = Path(directory), Path(destination)
    launcher = installed_root / "preview" / "launch.py"
    _need(selected in ("ORIGINAL", "REVISION") and installed_root.name == _SELECTION_LABEL
          and stage.is_absolute() and root.is_absolute() and root.parent.parent == stage.parent
          and root.parent != stage and not stage.is_relative_to(root)
          and not root.is_relative_to(stage))
    # On the installed launcher path the existing bootstrap validates the
    # complete source tree; also enforce the unchanged reader pin used by 129.
    launch_bytes, launch_info = _read_file(launcher, 262144)
    _need(digest(launch_bytes) == _SELECTION_LAUNCH_PIN)
    build_bytes, build_info, candidate = _registration_build(installed_root)
    with guard(directory, installed_root, personal_draft=True,
               expected_entry_sets=(_BASE | {_LEAF}, _EXTENDED | {_LEAF})) as (seal, entries):
        lineage = entries - {_LEAF}
        snapshot, _, active = _read_current(root, seal, project_id, lineage)
        record = _open_record(root, snapshot)
        _need(snapshot["current"] == selected and active["status"] == "UNSENT")
        # Exercise the same projector before any registration can be offered:
        # an ambiguous or path-bearing intent must not become registerable.
        _confirmed_intent(active)
        bound = record["result"]["binding_sha256"]
        # Desktop selection must name an exact retained result, not just its
        # ORIGINAL/REVISION category. Do not accept a digest from the editor
        # or model as permission: the local operator must still confirm.
        if expected_binding is not None:
            _need(nonce is not None and type(expected_binding) is str
                  and re.fullmatch(r"[0-9a-f]{64}", expected_binding)
                  and compare_digest(bound, expected_binding))
        descriptor = _registration_bytes(launcher, root, project_id, bound, candidate)
        _need(len(descriptor) <= _SELECTION_LIMIT)
        # Keep the no-delete directory handle and its ancestor handles alive
        # across the interactive decision and every path-based publish step.
        with guard(destination, installed_root, personal_draft=True) as dest_seal:
            confirmation_id = token_hex(16)
            stop = monotonic() + 60
            prompt = dict(status="CONFIRM_LOCAL_RESULT_REGISTRATION", current=selected,
                          confirmation_id=confirmation_id)
            # This field is visible on the inherited private-child stream only.
            if expected_binding is not None:
                prompt["binding_sha256"] = bound
            _emit(prompt)
            response = _read_line(stop - monotonic())
            _need(type(response) is bytes and compare_digest(
                response, f"CONFIRM REGISTER {confirmation_id}".encode("ascii")) and monotonic() < stop)

            def check(layout):
                _need(monotonic() < stop)
                live_bytes, live_info = _read_file(launcher, 262144)
                now_build, now_info, now_candidate = _registration_build(installed_root)
                _need(os.path.samestat(launch_info, live_info) and live_bytes == launch_bytes
                      and os.path.samestat(build_info, now_info) and now_build == build_bytes
                      and now_candidate == candidate)
                with guard(directory, installed_root, personal_draft=True,
                           expected_entry_sets=(_BASE | {_LEAF}, _EXTENDED | {_LEAF})) as live_project:
                    observed_seal, observed_entries = live_project
                    _need(observed_seal == seal and observed_entries == entries)
                    observed_lineage = observed_entries - {_LEAF}
                    _need(_current_snapshot(root, observed_seal, project_id, observed_lineage) == snapshot
                          and _open_record(root, snapshot) == record)
                with guard(destination, installed_root, personal_draft=True,
                           expected_entries=layout) as observed:
                    _need(observed == dest_seal)
                    # Obtain the object identity while its private leaf ACL
                    # guard holds it. Do not keep a leaf lock across the rename.
                    if len(layout) == 1 and _SELECTION not in layout:
                        return (stage / next(iter(layout))).lstat()
                return None

            _publish(stage, _SELECTION, descriptor, _SELECTION_LIMIT, set(), check,
                     bind_staged_object=True)
    try:
        receipt = dict(status="LOCAL_RESULT_REGISTERED", current=selected)
        if nonce is not None:
            # Private child stdout only. Never expose this on the legacy command.
            receipt.update(status="REGISTERED_V1", nonce=nonce,
                           descriptor_sha256=digest(descriptor))
        _emit(receipt)
    except (Exception, KeyboardInterrupt):
        print("LOCAL_RESULT_REGISTRATION_RECEIPT_UNKNOWN", file=sys.stderr)
        return 2
    return 0


def _keep(root, snapshot, entries, roles, wire, code, recheck_inputs, installed_root, guard):
    project = snapshot["project"]
    project_id, seal = project["project_id"], project["root_binding"]
    row = json.loads(wire)
    _validate_result(row, snapshot, roles)
    pin = digest(wire)
    envelope = canonical(dict(schema=_ENVELOPE, workspace=snapshot, roles=roles,
                              result=row, result_sha256=pin))
    _need(len(envelope) <= _LIMIT)
    _line(wire)
    # A fresh action-specific token is minted only after the full verdict flush.
    challenge = digest(canonical([_ENVELOPE, snapshot, roles, pin, token_hex(32)]))
    stop = monotonic() + 60
    _emit(dict(status="CONFIRM_KEEP_LOCAL_VERIFY_RESULT", project_id=project_id, challenge=challenge))
    response = _read_line(stop - monotonic())
    _need(type(response) is bytes and compare_digest(response, f"CONFIRM KEEP {challenge}".encode("ascii"))
          and monotonic() < stop)

    def check(layout):
        with guard(str(root), installed_root, personal_draft=True, expected_entries=layout) as current:
            _need(seal == current and _current_snapshot(root, seal, project_id, entries) == snapshot)
            recheck_inputs()
            _need(monotonic() < stop)

    _publish(root, _LEAF, envelope, _LIMIT, entries, check)
    try:
        _emit(dict(status="LOCAL_VERIFY_RESULT_KEPT", project_id=project_id))
    except (Exception, KeyboardInterrupt):
        print("LOCAL_VERIFY_RESULT_RECEIPT_UNKNOWN", file=sys.stderr)
        return 2
    return code


def _review_sha_for_snapshot(root, snapshot):
    _need(snapshot["current"] == "REVISION")
    revision = _document(root / _REVISION, _REVISION_LIMIT)
    pin = revision.get("review_sha256")
    _need(type(pin) is str and _HEX.fullmatch(pin)
          and digest(canonical(revision)) == snapshot["revision_envelope_sha256"])
    return pin


def _record_object(info):
    # Used only within one guarded operation, never serialized as authority.
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def _read_revised_record(root, snapshot, original_binding, original_raw, review_pin, revised_binding):
    raw, info = _read_file(root / _REVISED_RESULT_LEAF, _REVISED_RESULT_LIMIT)
    record = json.loads(raw.decode("ascii"))
    base_keys = {"schema", "workspace", "roles", "result", "result_sha256"}
    _need(type(record) is dict and canonical(record) == raw and record.keys() == base_keys |
          {"review_sha256", "original_binding_sha256", "original_record_sha256"}
          and record["schema"] == _REVISED_ENVELOPE
          and record["review_sha256"] == review_pin == _review_sha_for_snapshot(root, snapshot)
          and compare_digest(record["original_binding_sha256"], original_binding)
          and compare_digest(record["original_record_sha256"], digest(original_raw)))
    # Reuse the legacy result schema/binding validator; the revised envelope
    # above remains a distinct selected record and never mutates the original.
    shared = {k: record[k] for k in base_keys}
    shared["schema"] = _ENVELOPE
    validated = _validated_record(shared, snapshot)
    _need(compare_digest(validated["result"]["binding_sha256"], revised_binding))
    return raw, _record_object(info)


def _keep_reviewed_revision(root, snapshot, entries, roles, wire, code, recheck_inputs, original,
                            installed_root, guard, original_binding, review_pin, observe, *, defer_receipt=None):
    project = snapshot["project"]
    project_id, seal = project["project_id"], project["root_binding"]
    row = json.loads(wire)
    _validate_result(row, snapshot, roles)
    result_pin = digest(wire)
    original_pin = digest(original[0])
    envelope = canonical(dict(schema=_REVISED_ENVELOPE, workspace=snapshot, roles=roles, result=row,
                              result_sha256=result_pin, original_binding_sha256=original_binding,
                              original_record_sha256=original_pin, review_sha256=review_pin))
    _need(len(envelope) <= _REVISED_RESULT_LIMIT)
    _line(wire)
    challenge = digest(canonical([_REVISED_ENVELOPE, original_binding, original_pin, review_pin,
                                  snapshot, roles, result_pin, token_hex(32)]))
    stop = monotonic() + 60
    _emit(dict(status="CONFIRM_KEEP_LOCAL_REVIEWED_REVISION_RESULT", project_id=project_id,
               challenge=challenge))
    response = _read_line(stop - monotonic())
    _need(type(response) is bytes and compare_digest(response, f"CONFIRM KEEP {challenge}".encode("ascii"))
          and monotonic() < stop)

    def still_live():
        _need(monotonic() < stop)

    def check(layout):
        with guard(str(root), installed_root, personal_draft=True, expected_entries=layout) as current:
            still_live()
            _need(current == seal and _current_snapshot(root, seal, project_id, _EXTENDED) == snapshot
                  and observe(root, seal, project_id, snapshot) == original)
            recheck_inputs()
            still_live()
        still_live()

    effect_attempted = False

    def before_effect():
        nonlocal effect_attempted
        still_live()
        effect_attempted = True

    try:
        _publish(root, _REVISED_RESULT_LEAF, envelope, _REVISED_RESULT_LIMIT, entries, check,
                 before_effect=before_effect)
        if defer_receipt is not None:
            defer_receipt(row["binding_sha256"])
            return code
    except _WriteUnknown:
        raise
    except (Exception, KeyboardInterrupt) as error:
        if effect_attempted:
            raise _WriteUnknown from error
        raise
    try:
        _emit(dict(status="LOCAL_REVIEWED_REVISION_RESULT_KEPT", project_id=project_id))
    except (Exception, KeyboardInterrupt) as error:
        raise _WriteUnknown from error
    return code


def _retain_reviewed_revision(argv, installed_root, guard, *, commit_proof=None, defer_receipt=None):
    _need(len(argv) >= 8 and argv[:8:2] ==
          ["--directory", "--project-id", "--expected-original-binding-sha256", "--expected-review-sha256"])
    original_binding, review_pin = argv[5], argv[7]
    _need(_HEX.fullmatch(original_binding) and _HEX.fullmatch(review_pin))

    def observe(root, seal, project_id, snapshot):
        _need(compare_digest(_review_sha_for_snapshot(root, snapshot), review_pin))
        old = _bound_retained_original(root, seal, project_id, original_binding)
        if commit_proof is not None:
            raw, info = _read_file(root / _REVISION, _REVISION_LIMIT)
            envelope_pin = digest(raw)
            _need(envelope_pin == snapshot["revision_envelope_sha256"]
                  and (project_id, seal, envelope_pin, _record_object(info), review_pin,
                       digest(old[0]), old[1],
                       tuple(_revision_input_identity(root / leaf) for leaf in (_PROJECT, _DRAFT)))
                      == commit_proof)
        return old

    return _evaluate([_VERIFY, *argv[:4], *argv[8:]], installed_root, guard,
                     keep=lambda *data: _keep_reviewed_revision(
                         *data, installed_root, guard, original_binding, review_pin, observe,
                         defer_receipt=defer_receipt),
                     keep_reserved=_REVISED_RESULT_LEAF, bind_current_for_keep=True,
                     observe_reviewed_original=observe)


def _review_revise_keep(argv, installed_root, guard):
    prefix = ["--directory", "--project-id", "--expected-original-binding-sha256",
              "--revised-source", "--revised-source-sha256"]
    include_bindings = len(argv) == 23 and argv[-1] == "--include-reopen-bindings"
    args = argv[:-1] if include_bindings else argv
    _need(len(args) == 22 and args[:10:2] == prefix)
    verification = args[10:]
    _, material_args = _verify_arguments([_VERIFY, *args[:4], *verification],
                                         bind_current_for_keep=True)
    _need(all(_HEX.fullmatch(material_args["--" + role + "-sha256"]) for role in _PROPOSAL_ROLES))
    binding = args[5]
    _need(_HEX.fullmatch(binding))
    action = "review-and-revise-retained-original"
    revision_argv = [action, *args[:4], *args[6:10]]
    receipt, proof = _revision_operate(revision_argv, installed_root, guard=guard,
                                       retained_original=(_LEAF, binding, _bound_retained_original),
                                       capture_commit=True)
    try:
        _emit_exact_revision_receipt(canonical(dict(receipt, retained_original_preserved=True))+b"\n")
    except (Exception, KeyboardInterrupt) as error:
        raise _WriteUnknown from error
    published_binding = None

    def effect_seen(revised_binding):
        nonlocal published_binding
        published_binding = revised_binding

    try:
        result_code = _retain_reviewed_revision(
            [*args[:6], "--expected-review-sha256", receipt["review_sha256"], *verification],
            installed_root, guard, commit_proof=proof, defer_receipt=effect_seen)
        _need(published_binding is not None)
        kept = dict(status="LOCAL_REVIEWED_REVISION_RESULT_KEPT", project_id=receipt["project_id"])
        if include_bindings:
            kept["reopen_bindings"] = dict(original_binding_sha256=binding,
                                           review_sha256=receipt["review_sha256"],
                                           revised_binding_sha256=published_binding)
        _emit(kept)
        return result_code
    except _WriteUnknown:
        print("LOCAL_REVISION_KEPT_RESULT_WRITE_UNKNOWN", file=sys.stderr)
    except (Exception, KeyboardInterrupt):
        print("LOCAL_REVISION_KEPT_RESULT_WRITE_UNKNOWN" if published_binding is not None else
              "LOCAL_REVISION_KEPT_RESULT_NOT_RETAINED", file=sys.stderr)
    return 2


def _observe_retained_dual(directory, installed_root, guard, project_id,
                           original_binding, review_pin, revised_binding, *, projection):
    """Read one exact dual state. Return only after both native guards close."""
    project_id = _project_id(project_id)
    _need(all(_HEX.fullmatch(pin) for pin in (original_binding, review_pin, revised_binding)))
    root = Path(directory)
    layout = _EXTENDED | {_LEAF, _REVISED_RESULT_LEAF}
    with guard(directory, installed_root, personal_draft=True, expected_entries=layout) as seal:
        controls = tuple(root / leaf for leaf in (_PROJECT, _DRAFT, _REVISION))
        objects = tuple(_revision_input_identity(path) for path in controls) if projection else None
        original = _bound_retained_original(root, seal, project_id, original_binding)
        snapshot, _, active = _read_current(root, seal, project_id, _EXTENDED)
        _need(snapshot["current"] == "REVISION" and active["status"] == "UNSENT")
        revised = _read_revised_record(root, snapshot, original_binding, original[0], review_pin, revised_binding)
        if projection:
            body = dict(status="LOCAL_PREVIEW_ONLY", current="REVISION", draft_status="UNSENT",
                        intent=_confirmed_intent(active))
            local_verdict = json.loads(revised[0])["result"]["status"]
            facts = (seal, canonical(snapshot), (digest(original[0]), original[1]),
                     (digest(revised[0]), revised[1]), objects)
        with guard(directory, installed_root, personal_draft=True, expected_entries=layout) as observed:
            _need(observed == seal and _current_snapshot(root, seal, project_id, _EXTENDED) == snapshot
                  and _bound_retained_original(root, seal, project_id, original_binding) == original
                  and _read_revised_record(root, snapshot, original_binding, original[0], review_pin, revised_binding) == revised)
            if projection:
                _need(tuple(_revision_input_identity(path) for path in controls) == objects)
    return (body, local_verdict, facts) if projection else None


def verify_private_dual_custody_on_reopen(directory, *, installed_root, guard, project_id,
                                          original_binding, review_sha256, revised_binding,
                                          pin, reserve, get_exact_version):
    """Private W11 check; a pair of local observations, not attestation or a grant."""
    if not _isolated_windows_entry():
        return "UNKNOWN"
    from .local_custody_reopen import (
        _CAUGHT, _DUAL_UNSENT_PROFILE, _encode, _retained_version, _validated_pins, _wire_profile,
    )
    try:
        pin, reserve = _validated_pins(pin, reserve)
        _need(_wire_profile(reserve) == _DUAL_UNSENT_PROFILE
              and _project_id(project_id) == pin["project_id"]
              and type(revised_binding) is str and revised_binding == pin["binding"])

        def observe():
            body, _, facts = _observe_retained_dual(directory, installed_root, guard, project_id,
                                                    original_binding, review_sha256, revised_binding,
                                                    projection=True)
            body_pin = digest(_encode(body))
            _need(body_pin == reserve["expected_body_sha256"])
            return facts, body_pin

        before = observe()
        # No open guard is held across the one read of the supplied opaque version.
        item = get_exact_version(pin["key"], pin["version"])
        _need(type(item) is tuple and len(item) == 2)
        _retained_version(pin, reserve, *item)
        _need(observe() == before)
    except _CAUGHT + (RuntimeError, KeyboardInterrupt):
        return "UNKNOWN"
    return "LOCAL_EXACT_VERSION_MATCH"


def _open_retained_revision_status(argv, installed_root, guard):
    preview = len(argv) == 11 and argv[-1] == "--continuation-intent-preview"
    pins = argv[:-1] if preview else argv
    _need(len(pins) == 10 and pins[::2] ==
          ["--directory", "--project-id", "--expected-original-binding-sha256",
           "--expected-review-sha256", "--expected-revised-binding-sha256"])
    directory, project_id, original_binding, review_pin, revised_binding = pins[1::2]
    observation = _observe_retained_dual(directory, installed_root, guard, project_id,
                                         original_binding, review_pin, revised_binding, projection=preview)
    if preview:
        # CLI-local projection, not registration, an MCP grant, or any transport.
        body, local_verdict, _ = observation
        response = dict(schema="DF-LOCAL-CONTINUATION-INTENT-PREVIEW/1",
                        binding_sha256=revised_binding, local_verdict=local_verdict, origin="UNVERIFIED",
                        verification_scope="BOUNDED_LOCAL_INTEGER_CASES", task_completion="UNKNOWN", **body)
        wire = canonical(response) + b"\n"
        _need(len(wire) <= 16_384)
        _line(wire)
    else:
        _emit(dict(schema="DF-LOCAL-RETAINED-REVISION-STATUS/1", status="LOCAL_RETAINED_REVISION_STATUS_ONLY",
                   current="REVISION", draft_status="UNSENT", original_result_scope="ORIGINAL",
                   revised_result_binding="MATCH", task_completion="UNKNOWN"))
    return 0


def main(argv, *, installed_root, guard):
    try:
        _need(_isolated_windows_entry())
        if argv and argv[0] in ("register-v1", "register-v2"):
            nonce, fields = _private_request(argv)
            directory, project, destination, version = fields[:4]
            return _register(["--directory", directory, "--project-id", project,
                              "--registration-directory", destination, "--current", version],
                             installed_root, guard, nonce=nonce,
                             expected_binding=fields[4] if argv[0] == "register-v2" else None)
        if argv[:1] == ["select-v1"]:
            nonce, (directory, project) = _private_request(argv)
            return _open(["--directory", directory, "--project-id", project],
                         installed_root, guard, selection_nonce=nonce)
        if argv[:1] == ["select-folder-v1"]:
            nonce, (directory,) = _private_request(argv)
            return _open(["--directory", directory], installed_root, guard,
                         selection_nonce=nonce, from_folder=True)
        if argv[:1] == ["open-v1"]:
            _, (directory, project, binding) = _private_request(argv)
            return _open(["--directory", directory, "--project-id", project,
                          "--continuation-preview", "--expected-binding-sha256", binding,
                          "--include-confirmed-intent"], installed_root, guard)
        if argv[:1] == ["review-revise-and-keep-result"]:
            return _review_revise_keep(argv[1:], installed_root, guard)
        if argv[:1] == ["retain-reviewed-revision"]:
            return _retain_reviewed_revision(argv[1:], installed_root, guard)
        if argv[:1] == ["open-reviewed-revision-result"]:
            return _open_retained_revision_status(argv[1:], installed_root, guard)
        if argv[:1] in (["review-retained-original"], ["revise-retained-original"],
                        ["review-and-revise-retained-original"], ["open-revised-after-retained"]):
            return _after_original_result(argv[0], argv[1:], installed_root, guard)
        if argv[:1] == ["open"]:
            return _open(argv[1:], installed_root, guard)
        if argv[:1] == ["register"]:
            return _register(argv[1:], installed_root, guard)
        _need(argv[:1] in (["retain"], ["retain-current"]))
        return _evaluate([_VERIFY] + argv[1:], installed_root, guard,
                         keep=lambda *data: _keep(*data, installed_root, guard),
                         keep_reserved=_LEAF, bind_current_for_keep=argv[0] == "retain-current")
    except _WriteUnknown:
        print("LOCAL_RESULT_REGISTRATION_WRITE_UNKNOWN" if argv[:1] in (["register"], ["register-v1"], ["register-v2"]) else _UNKNOWN,
              file=sys.stderr)
        return 2
    except (Exception, KeyboardInterrupt):
        print("LOCAL_RESULT_REGISTRATION_HOLD" if argv[:1] in (["register"], ["register-v1"], ["register-v2"]) else _HOLD,
              file=sys.stderr)
        return 2
