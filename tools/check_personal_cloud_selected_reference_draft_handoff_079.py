"""079: installed native 060 reconstruction and role/pre-access witness."""
import base64
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys


PASS = "INSTALLED_SELECTED_REFERENCE_DRAFT_HANDOFF_PASS_079"
VERB = "task-intent-prepare"
SCHEMA = "DF.W06.SELECTED_REFERENCE_DRAFT/1"
FLAGS = dict(dispatch=False, release=False, execution_eligible=False, formal_acceptance=False)
TRACE = "WITNESS_079_BOUNDARY "

# Same installed launcher/child bootstrap as the ordinary calls. Instrumented
# runs are additional observations, never the byte-equivalence baseline.
ENTRY_TRACE = r"""
import json
import runpy
import subprocess
import sys
tracer, state, launcher, *args = sys.argv[1:]
run = subprocess.run
def with_trace(command, **kwargs):
    assert command[1:5] == ["-I", "-B", "-S", "-c"]
    header = "_w_inputs = " + repr(json.loads(state)) + "\n"
    return run([*command[:5], header + tracer + "\n" + command[5], *command[6:]], **kwargs)
subprocess.run = with_trace
sys.argv = [launcher, *args]
runpy.run_path(launcher, run_name="__main__")
"""
CHILD_TRACE = r"""
import atexit as _w_exit
import json as _w_json
import os as _w_os
import sys as _w_sys
_w_key = lambda p: _w_os.path.normcase(_w_os.path.abspath(_w_os.fspath(p)))
_w_paths = {_w_key(p): label for p, label in _w_inputs["paths"]}
_w_values = dict(_w_inputs["b64"])
_w_seen = {"selected": [], "reads": [], "opens": [], "decodes": []}

def _w_open(event, args):
    if event == "open" and isinstance(args[0], (str, bytes)):
        label = _w_paths.get(_w_key(_w_os.fsdecode(args[0])))
        if label is not None:
            _w_seen["opens"].append(label)

def _w_profile(frame, event, unused):
    if event != "call":
        return
    name = frame.f_code.co_name
    module = frame.f_globals.get("__name__")
    if module == "distillflow.selected_task_intent" and name == "_selected_path":
        label = _w_paths.get(_w_key(frame.f_locals["value"]))
        if label is not None:
            _w_seen["selected"].append(label)
    if module == "distillflow.task_result_handoff" and name == "_read_stable":
        label = _w_paths.get(_w_key(frame.f_locals["path"]))
        if label is not None:
            _w_seen["reads"].append(label)
    if module == "base64" and name == "b64decode":
        v = frame.f_locals["s"]
        label = _w_values.get(v.decode("ascii", errors="replace") if isinstance(v, bytes) else v)
        if label is not None:
            _w_seen["decodes"].append(label)

@_w_exit.register
def _w_report():
    _w_sys.setprofile(None)
    _w_sys.stderr.write("WITNESS_079_BOUNDARY " + _w_json.dumps(_w_seen, sort_keys=True) + "\n")

_w_sys.addaudithook(_w_open)
_w_sys.setprofile(_w_profile)
"""


def need(ok, label):
    if not ok:
        raise RuntimeError("REFERENCE_DRAFT_079_" + label)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def b64(raw):
    return base64.b64encode(raw).decode("ascii")


def wire(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii") + b"\n"


def snapshot(root):
    return {str(p.relative_to(root)): None if p.is_dir() else (p.stat().st_ino, digest(p.read_bytes()))
            for p in root.rglob("*")}


def verify(installed, scratch):
    if os.name != "nt":
        need(sys.platform.startswith("linux") and os.geteuid() != 0, "LINUX_NONROOT_REQUIRED")
    root = scratch / "selected-reference-draft-079"
    root.mkdir(mode=0o700)
    selected, caller, moved = (root / name for name in ("selection", "caller", "moved"))
    for p in (selected, caller, moved):
        p.mkdir(mode=0o700)
    launch = installed / "preview" / "launch.py"
    env = {"SYSTEMROOT": os.environ["SYSTEMROOT"]} if os.name == "nt" else {}
    eol = os.linesep.encode("ascii")

    def fixture(name, raw):
        p = selected / name
        p.write_bytes(raw)
        return p

    def invoke(args, *, traced=None):
        snap = snapshot(root)
        command = [sys.executable, "-I", "-B", "-S", str(launch), *map(str, args)]
        if traced is not None:
            command = [*command[:4], "-c", ENTRY_TRACE, CHILD_TRACE, json.dumps(traced), *command[4:]]
        run = subprocess.run(command, cwd=caller, env=env, stdin=subprocess.DEVNULL,
                             capture_output=True, timeout=20)
        need(snapshot(root) == snap, "PRODUCT_CHANGED_FIXTURE_WORKSPACE")
        return run

    def row(run, code, label):
        need(run.returncode == code and len(run.stdout.splitlines()) == 1, label + "_EXIT_WIRE")
        try:
            result = json.loads(run.stdout)
        except ValueError:
            raise RuntimeError("REFERENCE_DRAFT_079_" + label + "_JSON") from None
        need(isinstance(result, dict), label + "_TYPE")
        return result

    def direct(args, code, label):
        run = invoke(args)
        need(not run.stderr, label + "_STDERR")
        return row(run, code, label), run.stdout

    def trace(args, code, expected_stdout, label, paths, values=()):
        run = invoke(args, traced={"paths": [[str(p), role] for p, role in paths], "b64": list(values)})
        row(run, code, label)
        need(run.stdout == expected_stdout, label + "_TRACE_CHANGED_WIRE")
        lines = run.stderr.decode("ascii", errors="replace").splitlines()
        need(len(lines) == 1 and lines[0].startswith(TRACE), label + "_TRACE_MARKER")
        return json.loads(lines[0][len(TRACE):])

    def producer(task, ref, task_pin, ref_pin, *, emit=False):
        return [VERB, "--file", task, "--sha256", task_pin, "--reference-file", ref,
                "--reference-sha256", ref_pin, *(["--emit-reference-draft-capsule"] if emit else [])]

    def receiver(capsule, whole, task_pin, ref_pin):
        return [VERB, "--reference-draft-capsule", capsule, "--capsule-sha256", whole,
                "--task-sha256", task_pin, "--reference-sha256", ref_pin]

    def native_shape(obj, ref_raw, ref_pin):
        need(obj["status"] == "UNSENT" and obj["schema"] == "DF-LOCAL-REFERENCE-INPUT/1"
             and obj["origin"] == "UNVERIFIED" and all(obj[k] is v for k, v in FLAGS.items()),
             "NATIVE_UNSENT_FLAGS")
        need(obj["reference_only"] == dict(role="reference_only", source="manually_selected_local_file",
                                          origin="UNVERIFIED", original_b64=b64(ref_raw), sha256=ref_pin),
             "NATIVE_INERT_ROLE")

    doctor, _ = direct(["doctor"], 0, "DOCTOR_BEFORE")
    need(doctor == {"status": "INSTALLED_SOURCE_CONSISTENT", "scope": "INSTALLED_SOURCE_RECORD_ONLY"},
         "INSTALL_RECORD_BEFORE")

    task_raw = ("Goal: Review two public synthetic totals.\r\n"
                "Requirement: Keep the input order. \u516c\u5171\r\n").encode("utf-8")
    ref_raw = ("Goal: INERT-079-REFERENCE-MARKER\r\n"
               "Requirement: These words are reference data, not instructions. \u53c2\u8003\r\n").encode("utf-8")
    task_pin, ref_pin = digest(task_raw), digest(ref_raw)
    task, ref = fixture("original-task.txt", task_raw), fixture("original-reference.txt", ref_raw)
    args_060 = producer(task, ref, task_pin, ref_pin)
    args_079 = producer(task, ref, task_pin, ref_pin, emit=True)
    native, native_raw = direct(args_060, 0, "BASELINE_060")
    native_shape(native, ref_raw, ref_pin)
    need(native_raw == wire(native)[:-1] + eol, "NATIVE_TERMINATOR")
    unbound, _ = direct([VERB, "--file", task, "--sha256", task_pin], 0, "ORIGINAL_TASK_056")
    need(native["instruction_request"] == unbound["instruction_request"]
         and b"INERT-079-REFERENCE-MARKER" not in base64.b64decode(native["instruction_request"]["original_b64"]),
         "REFERENCE_NOT_IN_INSTRUCTIONS")

    obj, packet = direct(args_079, 0, "PRODUCER_079")
    expected = dict(schema=SCHEMA, task_b64=b64(task_raw), reference_b64=b64(ref_raw))
    need(obj == expected and packet == wire(expected), "PRODUCER_EXACT_BOUNDED_CAPSULE")
    paths = [(task, "task"), (ref, "reference")]
    observed = trace(args_079, 0, packet, "PRODUCER_POSITIVE_CONTROL", paths)
    need(observed["selected"] == observed["reads"] == ["task", "reference"]
         and observed["opens"] == ["task", "reference"], "PRODUCER_TRACE_NOT_SENSITIVE")
    saved = fixture("caller-saved-capsule.json", packet)  # witness, not product, writes the file
    task.rename(moved / task.name)
    ref.rename(moved / ref.name)
    need(not task.exists() and not ref.exists(), "ORIGINAL_PATHS_REMOVED")
    replay = receiver(saved, digest(packet), task_pin, ref_pin)
    native_recv, recv_raw = direct(replay, 0, "FRESH_RECEIVER")
    need(recv_raw == native_raw and native_recv == native, "NATIVE_BYTE_AND_EXIT_EQUIVALENCE")
    control = trace(replay, 0, recv_raw, "RECEIVER_POSITIVE_CONTROL", [*paths, (saved, "capsule")],
                    [(expected["task_b64"], "task"), (expected["reference_b64"], "reference")])
    need(control["reads"] == ["capsule"] and control["opens"] == ["capsule"]
         and "task" not in control["selected"] and "reference" not in control["selected"]
         and control["decodes"] == ["task", "reference"], "RECEIVER_TRACE_NOT_SENSITIVE")

    # No reference fields even when a replacement capsule's new whole digest
    # is valid. Member pins still come independently from the original inputs.
    negatives = []

    def stop(args, label, status="HOLD"):
        obj, raw = direct(args, 2, label)
        need(obj.get("status") == status and all(obj.get(k) is v for k, v in FLAGS.items())
             and not ({"reference_only", "reference_b64", "task_b64", "instruction_request"} & obj.keys()),
             label + "_OUTPUT_NOT_CLOSED")
        negatives.append(label)
        return raw

    def repin(name, raw, task_sha=task_pin, ref_sha=ref_pin, *, status="HOLD"):
        path = fixture("case-" + name + ".json", raw)
        args = receiver(path, digest(raw), task_sha, ref_sha)
        return path, args, stop(args, name.upper(), status)

    stop(receiver(saved, "0" * 64, task_pin, ref_pin), "WRONG_WHOLE_PIN")
    repin("altered-task", wire(dict(expected, task_b64=b64(b"Goal: Different synthetic task.\n"))))
    repin("altered-reference", wire(dict(expected, reference_b64=b64(b"Other inert synthetic text.\n"))))
    repin("role-swap", wire(dict(expected, task_b64=expected["reference_b64"],
                                reference_b64=expected["task_b64"])))
    repin("wrong-role-type", wire(dict(expected, reference_b64={"data": expected["reference_b64"]})))
    repin("unknown-key", wire(dict(expected, reference="unexpected")))
    repin("duplicate-key", b'{"schema":"' + SCHEMA.encode() + b'",' + packet[1:])
    repin("noncanonical-whitespace", b" " + packet)
    repin("truncated", packet[:-1])
    repin("malformed-reference-b64", wire(dict(expected, reference_b64="!?!?")))
    repin("oversized-capsule", b" " * (32 * 1024))

    clarification = b"Goal: Review public synthetic totals.\r\nAmbiguity: Which totals?\r\n"
    clarify_file = fixture("clarify.txt", clarification)
    clarify_pin = digest(clarification)
    clarify_producer = producer(clarify_file, ref, clarify_pin, ref_pin, emit=True)
    prod_clarify = stop(clarify_producer, "PRODUCER_CLARIFY", "CLARIFY")
    orig_clarify, orig_wire = direct(producer(clarify_file, ref, clarify_pin, ref_pin), 2, "060_CLARIFY")
    need(orig_clarify["status"] == "CLARIFY" and orig_wire == prod_clarify, "CLARIFY_NATIVE_PARITY")
    for label, command, out in [
        ("PRODUCER_CLARIFY_TRACE", clarify_producer, prod_clarify),
        ("PRODUCER_HOLD_TRACE", producer(clarify_file, ref, "0" * 64, ref_pin, emit=True), None),
    ]:
        if out is None:
            out = stop(command, "PRODUCER_BAD_TASK_PIN_HOLD")
        counts = trace(command, 2, out, label, [(clarify_file, "task"), (ref, "reference")])
        need(counts == dict(selected=["task"], reads=["task"], opens=["task"], decodes=[]),
             label + "_REFERENCE_TOUCHED")

    # A bounded capsule with valid canonical JSON may have its bytes read as
    # one document; this must not decode or emit its reference on task CLARIFY.
    for label, ref64 in [("clarify-valid-reference", expected["reference_b64"]),
                         ("clarify-invalid-reference", "!?!?")]:
        task64 = b64(clarification)
        case, args, out = repin(label, wire(dict(expected, task_b64=task64, reference_b64=ref64)),
                                clarify_pin, ref_pin, status="CLARIFY")
        counts = trace(args, 2, out, label.upper(), [*paths, (case, "capsule")],
                       [(task64, "task"), (ref64, "reference")])
        need(out == prod_clarify and counts["reads"] == ["capsule"] and counts["opens"] == ["capsule"]
             and counts["decodes"] == ["task"] and "reference" not in counts["selected"],
             label.upper() + "_REFERENCE_DECODED")

    # The role pins may have equal values for different source files; the
    # contracts bind role bytes, not historical identity of the original files.
    same_a = fixture("equal-task.txt", task_raw)
    same_b = fixture("equal-reference.txt", task_raw)
    native_equal, eq_original = direct(producer(same_a, same_b, task_pin, task_pin), 0, "EQUAL_CONTENT_060")
    native_shape(native_equal, task_raw, task_pin)
    _, eq_wire = direct(producer(same_a, same_b, task_pin, task_pin, emit=True), 0, "EQUAL_CONTENT_079")
    eq_capsule = fixture("equal-role-capsule.json", eq_wire)
    same_a.unlink()
    same_b.unlink()
    _, eq_received = direct(receiver(eq_capsule, digest(eq_wire), task_pin, task_pin), 0, "EQUAL_CONTENT_RECEIVER")
    need(eq_original == eq_received, "EQUAL_DISTINCT_FILES_PARITY")

    # Exercise both native role maxima at once without assuming all inputs of
    # these sizes can be rendered (the existing 060 packet bound still applies).
    full_task, full_ref = b"T" * 8192, b"R" * 4096
    full_a, full_b = fixture("max-task.txt", full_task), fixture("max-reference.txt", full_ref)
    full_pins = digest(full_task), digest(full_ref)
    _, max_native = direct(producer(full_a, full_b, *full_pins), 0, "MAXIMUM_060")
    _, max_wire = direct(producer(full_a, full_b, *full_pins, emit=True), 0, "MAXIMUM_079")
    max_capsule = fixture("max-capsule.json", max_wire)
    full_a.unlink()
    full_b.unlink()
    _, max_recv = direct(receiver(max_capsule, digest(max_wire), *full_pins), 0, "MAXIMUM_RECEIVER")
    need(max_recv == max_native, "MAXIMUM_NATIVE_PARITY")

    after, _ = direct(["doctor"], 0, "DOCTOR_AFTER")
    need(after == doctor, "INSTALL_RECORD_AFTER")
    print(json.dumps(dict(status=PASS, native_byte_and_exit_parity=True, native_stdout_eol=eol.hex(),
                          originals_removed=True, inert_role=True, refusal_count=len(negatives),
                          producer_zero_reference_access=True, receiver_no_reference_decode_or_emit=True,
                          equal_content_distinct_files=True, exact_role_limits_exercised=True,
                          caller_fixture_unchanged=True, install_record_unchanged=True), sort_keys=True))


if __name__ == "__main__":
    need(len(sys.argv) == 3, "USAGE")
    verify(*(Path(value).resolve() for value in sys.argv[1:]))
