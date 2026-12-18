"""078: installed task-binding, real W11 data verdicts and pre-access refusals."""
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys

H = runpy.run_path(str(Path(__file__).with_name("check_personal_cloud_integer_proposal_review_061.py")))
invoke, digest, wire, policy, snapshot = (H[key] for key in ("invoke", "digest", "wire", "policy", "snapshot"))
FLAGS = H["FLAGS"]
PASS = "INSTALLED_TASK_BOUND_INTEGER_VERDICT_PASS_078"
HOLD = dict(FLAGS, status="HOLD", reason="TASK_BOUND_INTEGER_REVIEW_UNAVAILABLE")
DOM = "DF-TASK-BOUND-INTEGER-REVIEW/1"
VERB = "integer-data-review"
ROLES = ("baseline", "proposal", "policy")
TRACE_PREFIX = "WITNESS_078_BOUNDARY "

# Runs in the same child that the installed entry launches. Only the trusted
# bootstrap is wrapped. The arithmetic fixture is never imported or executed.
TRACER = r"""
import atexit as _w_exit
import json as _w_json
import os as _w_os
import sys as _w_sys
_w_seen = {"paths": [], "reads": [], "opens": [], "evaluation": 0, "drift_injected": False}
_w_key = lambda x: _w_os.path.normcase(_w_os.path.abspath(_w_os.fspath(x)))
_w_labels = {_w_key(path): label for path, label in _w_verification_paths}

def _w_open(event, args):
    if event == "open" and isinstance(args[0], (str, bytes)):
        label = _w_labels.get(_w_key(_w_os.fsdecode(args[0])))
        if label is not None:
            _w_seen["opens"].append(label)

def _w_profile(frame, event, unused):
    if event != "call":
        return
    name = frame.f_code.co_name
    module = frame.f_globals.get("__name__", "")
    if module == "distillflow.pure_integer_data" and name == "_evaluate":
        _w_seen["evaluation"] += 1
    if module == "distillflow.selected_task_intent" and name == "_selected_path":
        label = _w_labels.get(_w_key(frame.f_locals["value"]))
        if label is not None:
            _w_seen["paths"].append(label)
    if module == "distillflow.task_result_handoff" and name == "_read_stable":
        path = frame.f_locals["path"]
        label = _w_labels.get(_w_key(path))
        if label is not None:
            _w_seen["reads"].append(label)
        if _w_drift_source is not None and label == "baseline" and not _w_seen["drift_injected"]:
            # Fixture-only deterministic interleave: selection lstat has
            # happened, but the original stable reader has not yet opened.
            assert frame.f_locals["before"] is not None
            _w_os.replace(_w_drift_source, path)
            _w_seen["drift_injected"] = True

@_w_exit.register
def _w_report():
    _w_sys.setprofile(None)
    _w_sys.stderr.write("WITNESS_078_BOUNDARY " + _w_json.dumps(_w_seen, sort_keys=True) + "\n")

_w_sys.addaudithook(_w_open)
_w_sys.setprofile(_w_profile)
"""
ENTRY_TRACE = r"""
import json
import runpy
import subprocess
import sys
tracer, paths, drift, launcher, *args = sys.argv[1:]
run = subprocess.run
def with_trace(command, **kwargs):
    assert len(command) > 8 and command[1:5] == ["-I", "-B", "-S", "-c"]
    header = "_w_verification_paths = " + repr(json.loads(paths)) + "\n"
    header += "_w_drift_source = " + repr(drift or None) + "\n"
    return run([*command[:5], header + tracer + "\n" + command[5], *command[6:]], **kwargs)
subprocess.run = with_trace
sys.argv = [launcher, *args]
runpy.run_path(launcher, run_name="__main__")
"""


def need(ok, label):
    if not ok:
        raise RuntimeError("BOUND_078_" + label)


def row(run, code, label):
    need(run.returncode == code and len(run.stdout.splitlines()) == 1, label + "_EXIT")
    return json.loads(run.stdout)


def verify(installed, scratch):
    if os.name != "nt":
        need(sys.platform.startswith("linux") and os.geteuid() != 0, "LINUX_NONROOT_REQUIRED")
    root = scratch / "task-bound-integer-078"
    selected, cwd, neighbor = (root / name for name in ("selected", "caller", "neighbor"))
    root.mkdir(mode=0o700)
    for directory in (selected, cwd, neighbor):
        directory.mkdir(mode=0o700)
    launch = installed / "preview" / "launch.py"
    doctor = invoke(launch, cwd, "doctor")
    need(not doctor.stderr and row(doctor, 0, "DOCTOR") ==
         {"status": "INSTALLED_SOURCE_CONSISTENT", "scope": "INSTALLED_SOURCE_RECORD_ONLY"}, "DOCTOR")

    def fixture(name, raw):
        path = selected / name
        path.write_bytes(raw)
        return path

    goal = b"Goal: Compare public synthetic clearance totals.\r\n"
    task = fixture("task.txt", goal + b"Requirement: Keep the order of both sample cases.\r\n")
    changed_task = fixture("task-other.txt", goal + b"Requirement: Display the newer case first.\r\n")
    clarify_task = fixture("task-clarify.txt", goal + b"Ambiguity: Which public totals should be shown?\r\n")
    baseline = fixture("arithmetic-source.txt", b"def clearance(n):\r\n    return n + 11\r\n")
    proposal = fixture("arithmetic-change.json", wire(dict(before="n + 11", after="n - 4")))
    # The two valid policies differ only in the second expected output.
    good = fixture("match-policy.json", wire(policy("clearance", ["n"], ((5,), 1), ((-2,), -6))))
    other = fixture("mismatch-policy.json", wire(policy("clearance", ["n"], ((5,), 1), ((-2,), -7))))
    (neighbor / "untouched.txt").write_bytes(b"neighbor is not selected\n")
    before = snapshot(root)

    def pin(path):
        return digest(path.read_bytes())

    def available(policy_path):
        return dict(zip(ROLES, (baseline, proposal, policy_path)))

    def args_for(source, verifier, *, task_sha=None, verifier_pins=None):
        verifier_pins = verifier_pins or {role: pin(path) for role, path in verifier.items()}
        return ["--task-file", source, "--task-sha256", task_sha or pin(source),
                *[item for role in ROLES for item in ("--" + role + "-sha256", verifier_pins[role])]]

    def paths_for(verifier):
        return [item for role in ROLES for item in ("--" + role, verifier[role])]

    def eval_args(args, binding_sha, verifier):
        return [VERB, "--bound-evaluate", *args, "--expected-binding-sha256", binding_sha, *paths_for(verifier)]

    def direct(argv, code, label):
        run = invoke(launch, cwd, *argv)
        need(not run.stderr, label + "_STDERR")
        return row(run, code, label), run.stdout

    zero = dict(paths=[], reads=[], opens=[], evaluation=0, drift_injected=False)
    observed = []

    def trace(argv, code, label, verifier, *, uninstrumented=None, drift=None, expected=None):
        tracked = [[str(baseline), "baseline"], [str(proposal), "proposal"],
                   [str(good), "policy"], [str(other), "policy"]]
        for role, path in verifier.items():
            if str(path) not in {pair[0] for pair in tracked}:
                tracked.append([str(path), role])
        env = {"SYSTEMROOT": os.environ["SYSTEMROOT"]} if os.name == "nt" else {}
        run = subprocess.run(
            [sys.executable, "-I", "-B", "-S", "-c", ENTRY_TRACE, TRACER,
             json.dumps(tracked), str(drift or ""), str(launch), *map(str, argv)],
            cwd=cwd, env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=20)
        payload = row(run, code, label + "_TRACE")
        if uninstrumented is not None:
            need(run.stdout == uninstrumented, label + "_TRACE_OUTPUT_CHANGED")
        lines = run.stderr.decode("utf-8").splitlines()
        need(len(lines) == 1 and lines[0].startswith(TRACE_PREFIX), label + "_TRACE_MARKER")
        metrics = json.loads(lines[0][len(TRACE_PREFIX):])
        if expected is not None:
            need(metrics == expected, label + "_TRACE_COUNTS")
        if metrics == zero:
            observed.append(label)
        return payload, metrics

    # The independent W06 command verifies source pin and native request pin.
    def w06(source):
        return direct(["task-intent-prepare", "--file", source, "--sha256", pin(source)], 0,
                      "ORIGINAL_056")[0]

    w06_a, w06_b = w06(task), w06(changed_task)
    need(w06_a["status"] == w06_b["status"] == "UNSENT"
         and w06_a["instruction_request"]["sha256"] != w06_b["instruction_request"]["sha256"],
         "W06_DISTINCT_NATIVE_REQUESTS")

    def preview(source, verifier, info, label):
        argv = [VERB, "--binding-preview", *args_for(source, verifier)]
        payload, raw = direct(argv, 0, label)
        record = dict(domain=DOM, task_source_sha256=pin(source),
                      task_request_sha256=info["instruction_request"]["sha256"],
                      verification_roles=[[role, pin(verifier[role])] for role in ROLES])
        need(payload == dict(FLAGS, status="BINDING_PREVIEW", binding=record, binding_sha256=digest(wire(record))),
             label + "_BOUND_PROJECTION")
        trace(argv, 0, label, verifier, uninstrumented=raw, expected=zero)
        return payload

    a, b = available(good), available(other)
    match = preview(task, a, w06_a, "PREVIEW_ORIGINAL")
    mismatch = preview(task, b, w06_a, "PREVIEW_OTHER_POLICY")
    new_task = preview(changed_task, a, w06_b, "PREVIEW_CHANGED_CONSTRAINT")
    need(len({r["binding_sha256"] for r in (match, mismatch, new_task)}) == 3, "BINDINGS_DISTINCT")

    # Same 061 public contract but verify expected/actual independently, rather
    # than trusting a status label or the product to calculate expected values.
    read_all = dict(paths=list(ROLES), reads=list(ROLES), opens=list(ROLES),
                    evaluation=4, drift_injected=False)
    verdict_digests = []
    for material, binding, code, label, want_second in (
            (a, match, 0, "MATCH", -6), (b, mismatch, 3, "MISMATCH", -7)):
        selected_args = args_for(task, material)
        argv = eval_args(selected_args, binding["binding_sha256"], material)
        out, raw = direct(argv, code, label)
        old_opts = [arg for role in ROLES for arg in ("--" + role, material[role], "--" + role + "-sha256",
                                                      pin(material[role]))]
        old, old_raw = direct([VERB, *old_opts], code, label + "_ORIGINAL_061")
        need(old_raw == wire(old) + b"\n", label + "_ORIGINAL_061_CANONICAL")
        projection = dict(out)
        for key in ("binding", "binding_sha256"):
            need(projection.pop(key) == binding[key], label + "_RETAINED_BINDING")
        need(wire(projection) + b"\n" == old_raw, label + "_PRESERVE_061_PROJECTION")
        expected = [
            dict(number=1, expected=1, baseline=H["observation"](16, 1),
                 candidate=H["observation"](1, 1)),
            dict(number=2, expected=want_second, baseline=H["observation"](9, want_second),
                 candidate=H["observation"](-6, want_second)),
        ]
        need(out["cases"] == expected and out["status"] == (
            "CANDIDATE_MATCHED" if code == 0 else "CANDIDATE_MISMATCH") and
            all(out[key] is False for key in FLAGS), label + "_REAL_ORDERED_EVALUATION")
        trace(argv, code, label, material, uninstrumented=raw, expected=read_all)
        verdict_digests.append(digest(raw))

    old_binding = match["binding_sha256"]
    for label, argv, material, outcome in (
            ("CHANGED_CONSTRAINT_OLD_BINDING", eval_args(args_for(changed_task, a), old_binding, a), a, HOLD),
            ("REPINNED_POLICY_OLD_BINDING", eval_args(args_for(task, b), old_binding, b), b, HOLD),
            ("WRONG_TASK_PIN", eval_args(args_for(task, a, task_sha="0" * 64), old_binding, a), a, HOLD),
            ("WRONG_EXPECTED_BINDING", eval_args(args_for(task, a), "0" * 64, a), a, HOLD),
            ("AMBIGUITY", eval_args(args_for(clarify_task, a), old_binding, a), a,
             direct(["task-intent-prepare", "--file", clarify_task, "--sha256", pin(clarify_task)], 2,
                    "ORIGINAL_056_CLARIFY")[0])):
        payload, raw = direct(argv, 2, label)
        need(payload == outcome and all(payload[key] is False for key in FLAGS), label + "_REFUSAL")
        if label == "AMBIGUITY":
            need(payload["status"] == "CLARIFY" and len(payload["clarification_ranges"]) == 1,
                 "CLARIFY_PRESERVES_RANGES")
        trace(argv, 2, label, material, uninstrumented=raw, expected=zero)

    for label, argv in (
            ("PREVIEW_PATH_FORBIDDEN", [VERB, "--binding-preview", *args_for(task, a), "--baseline", baseline]),
            ("MIXED_MODES_FORBIDDEN", [VERB, "--binding-preview", "--bound-evaluate", *args_for(task, a)])):
        payload, _ = direct(argv, 2, label)
        need(payload == HOLD, label + "_REFUSAL")

    # A genuine stable selected-file read with a wrong content pin must not
    # return a verdict; a different ordinary file can still be selected.
    alternate_paths = dict(a, policy=other)
    argv = eval_args(args_for(task, a), old_binding, alternate_paths)
    denied, raw = direct(argv, 2, "WRONG_POLICY_BYTES")
    need(denied == HOLD, "WRONG_POLICY_BYTES_REFUSAL")
    trace(argv, 2, "WRONG_POLICY_BYTES", alternate_paths, uninstrumented=raw,
          expected=dict(read_all, evaluation=0))

    # Object identity drift, not byte/pin mismatch. The counterfactual passes
    # above; this run replaces the same byte sequence with a distinct file
    # exactly after selection and before the existing stable open.
    temporary = scratch / "078-same-bytes-replacement.txt"
    temporary.write_bytes(baseline.read_bytes())
    identity = baseline.stat()
    need(not os.path.samestat(identity, temporary.stat()), "DRIFT_DISTINCT_IDENTITY")
    drift, metrics = trace(eval_args(args_for(task, a), old_binding, a), 2, "IDENTITY_DRIFT", a,
                           drift=temporary, expected=dict(paths=list(ROLES), reads=["baseline"],
                                                        opens=["baseline"], evaluation=0, drift_injected=True))
    need(drift == HOLD and not temporary.exists() and not os.path.samestat(identity, baseline.stat()),
         "SAME_BYTES_OBJECT_DRIFT_REFUSAL")
    need(snapshot(root) == before, "OBSERVED_TREE_BYTES_UNCHANGED")

    print(json.dumps(dict(FLAGS, status=PASS, real_cases=2, match_exit=0, mismatch_exit=3,
                          zero_verifier_boundary=observed, verdict_sha256=verdict_digests,
                          same_byte_object_drift_held=metrics["drift_injected"],
                          retained_original_061_projection=True, observed_inputs_and_caller_unchanged=True,
                          os_wide_telemetry=False), sort_keys=True))


if __name__ == "__main__":
    verify(*map(lambda value: Path(value).resolve(), sys.argv[1:]))
