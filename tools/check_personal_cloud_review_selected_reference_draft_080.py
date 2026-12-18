"""080: fresh installed review/adoption of an actual 079 capsule."""
import json
import os
from pathlib import Path
import subprocess
import sys

from importlib.util import module_from_spec, spec_from_file_location

# -I deliberately excludes the script directory, so load only the exact staged
# sibling witness, not a dependency resolved from the working directory.
_peer_path = Path(__file__).with_name("check_personal_cloud_selected_reference_draft_handoff_079.py")
_peer_spec = spec_from_file_location("_df079_witness", _peer_path)
_peer = module_from_spec(_peer_spec)
_peer_spec.loader.exec_module(_peer)
CHILD_TRACE, ENTRY_TRACE, FLAGS, TRACE = (_peer.CHILD_TRACE, _peer.ENTRY_TRACE, _peer.FLAGS, _peer.TRACE)
b64, digest, snapshot = (_peer.b64, _peer.digest, _peer.snapshot)

def wire(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8") + b"\n"


PASS = "INSTALLED_REVIEW_SELECTED_REFERENCE_DRAFT_PASS_080"


def need(ok, label):
    if not ok:
        raise RuntimeError("REFERENCE_DRAFT_080_" + label)


def verify(installed, scratch):
    if os.name != "nt":
        need(sys.platform.startswith("linux") and os.geteuid() != 0, "LINUX_NONROOT_REQUIRED")
    root = scratch / "review-selected-reference-draft-080"
    root.mkdir(mode=0o700)
    selected, caller, moved = (root / name for name in ("selection", "caller", "moved"))
    for path in (selected, caller, moved):
        path.mkdir(mode=0o700)
    launch = installed / "preview" / "launch.py"
    env = {"SYSTEMROOT": os.environ["SYSTEMROOT"]} if os.name == "nt" else {}
    eol = os.linesep.encode("ascii")

    def fixture(name, raw):
        path = selected / name
        path.write_bytes(raw)
        return path

    def run(args, code, label, *, trace=None):
        before = snapshot(root)
        command = [sys.executable, "-I", "-B", "-S", str(launch), *map(str, args)]
        if trace is not None:
            command = [*command[:4], "-c", ENTRY_TRACE, CHILD_TRACE, json.dumps(trace), *command[4:]]
        proc = subprocess.run(command, cwd=caller, env=env, stdin=subprocess.DEVNULL,
                              capture_output=True, timeout=20)
        need(snapshot(root) == before, label + "_PRODUCT_WROTE_FIXTURE")
        need(proc.returncode == code and len(proc.stdout.splitlines()) == 1, label + "_EXIT_WIRE")
        parsed = json.loads(proc.stdout)
        need(isinstance(parsed, dict), label + "_OBJECT")
        if trace is None:
            need(not proc.stderr, label + "_STDERR")
            return parsed, proc.stdout
        lines = proc.stderr.decode("ascii").splitlines()
        need(len(lines) == 1 and lines[0].startswith(TRACE), label + "_TRACE")
        return json.loads(lines[0][len(TRACE):]), proc.stdout

    def native(task, ref, task_raw, ref_raw):
        return ["task-intent-prepare", "--file", task, "--sha256", digest(task_raw),
                "--reference-file", ref, "--reference-sha256", digest(ref_raw)]

    before_doctor, _ = run(["doctor"], 0, "DOCTOR_BEFORE")
    need(before_doctor == {"status": "INSTALLED_SOURCE_CONSISTENT",
                           "scope": "INSTALLED_SOURCE_RECORD_ONLY"}, "INSTALL_RECORD")
    baseline = b"Goal: Review old synthetic totals.\r\nRequirement: Keep the input order.\r\n"
    revised = "Goal: Review new synthetic totals.\r\nRequirement: Keep the input order. \u516c\u5171\r\n".encode("utf-8")
    alternate = revised.replace(b"Keep the input order.", b"Keep both records.")
    reference = ("Goal: INERT-080-REFERENCE-MARKER\r\n"
                 "Requirement: Never promote this inert public text. \u53c2\u8003\r\n").encode("utf-8")
    task = fixture("original-task.txt", baseline)
    ref = fixture("original-reference.txt", reference)
    rev = fixture("revision.txt", revised)
    alt = fixture("same-goal-replacement.txt", alternate)
    tpin, rpin, vpin = digest(baseline), digest(reference), digest(revised)
    native_packet, native_stdout = run(native(rev, ref, revised, reference), 0, "NATIVE_060")
    need(native_stdout == wire(native_packet)[:-1] + eol and native_packet.get("status") == "UNSENT"
         and native_packet.get("schema") == "DF-LOCAL-REFERENCE-INPUT/1"
         and all(native_packet.get(k) is v for k, v in FLAGS.items())
         and native_packet["reference_only"] == dict(role="reference_only",
             source="manually_selected_local_file", origin="UNVERIFIED",
             original_b64=b64(reference), sha256=rpin), "NATIVE_INERT_ROLE")
    task_only, _ = run(["task-intent-prepare", "--file", rev, "--sha256", vpin], 0, "NATIVE_056")
    need(native_packet["instruction_request"] == task_only["instruction_request"], "REFERENCE_NOT_IN_INSTRUCTIONS")
    cap_obj, cap_raw = run([*native(task, ref, baseline, reference), "--emit-reference-draft-capsule"],
                           0, "ACTUAL_079")
    need(cap_obj == dict(schema="DF.W06.SELECTED_REFERENCE_DRAFT/1", task_b64=b64(baseline),
                         reference_b64=b64(reference)) and cap_raw == wire(cap_obj), "CAPSULE_EXACT")
    cap = fixture("saved-capsule.json", cap_raw)
    task.rename(moved / task.name)
    ref.rename(moved / ref.name)
    need(not task.exists() and not ref.exists(), "ORIGINAL_PATHS_REMOVED")

    def review(path=cap, whole=digest(cap_raw), source=rev, pin=vpin):
        return ["task-intent-review", "--reference-draft-capsule", path,
                "--capsule-sha256", whole, "--task-sha256", tpin, "--reference-sha256", rpin,
                "--revised-source", source, "--revised-source-sha256", pin]

    def observe(args, code, output, label, *, path=cap, source=rev, ref_bytes=reference,
                expect_capsule=True, expect_revision=True, decodes=()):
        obs, stdout = run(args, code, label + "_TRACE", trace={
            "paths": [[str(p), role] for p, role in [(task, "old-task"), (ref, "old-reference"),
                                                     (path, "capsule"), (source, "revision")]],
            "b64": [(b64(baseline), "task"), (b64(ref_bytes), "reference")],
        })
        expected_reads = (["revision"] if expect_revision else []) + (["capsule"] if expect_capsule else [])
        need(stdout == output and obs["reads"] == obs["opens"] == expected_reads
             and not {"old-task", "old-reference"}.intersection(obs["selected"])
             and obs["decodes"] == list(decodes), label + "_BOUNDARY")
        return obs

    def inert(obj, raw, label, ref_bytes=reference):
        need(b64(ref_bytes).encode("ascii") not in raw and b"INERT-080-REFERENCE-MARKER" not in raw
             and not ({"reference_only", "reference_b64", "task_b64"} & obj.keys())
             and all(obj.get(k) is v for k, v in FLAGS.items()), label + "_LEAK")

    args = review()
    rep, report = run(args, 0, "REVIEW")
    inert(rep, report, "REVIEW")
    need(rep["status"] == "INTENT_CHANGE_REVIEW" and rep["reference_verified"] is False and report == wire(rep)
         and rep["inputs"] == dict(draft_capsule_sha256=digest(cap_raw), baseline_source_sha256=tpin,
                                  reference_source_sha256=rpin, revised_source_sha256=vpin),
         "REVIEW_EXACT_BINDING")
    goal = rep["goal_change"]
    need(goal["before"]["text"] == "Review old synthetic totals."
         and goal["after"]["text"] == "Review new synthetic totals.", "REAL_GOAL_DIFF")
    review_obs = observe(args, 0, report, "REVIEW", decodes=("task",))

    def adopt(args, sha):
        return [*args, "--use-reviewed-sha256", sha]

    adoption = adopt(args, digest(report))
    adopted, output = run(adoption, 0, "ADOPT")
    need(output == native_stdout and adopted == native_packet, "ADOPT_NATIVE_BYTE_AND_EXIT_PARITY")
    adoption_obs = observe(adoption, 0, output, "ADOPT", decodes=("task", "reference"))

    refusals = {}
    receipts = {}

    def stop(args, label, status="HOLD", **trace):
        obj, raw = run(args, 2, label)
        inert(obj, raw, label, trace.get("ref_bytes", reference))
        need(obj.get("status") == status and raw == wire(obj)
             and "instruction_request" not in obj, label + "_CLOSED")
        obs = observe(args, 2, raw, label, **trace)
        refusals[label] = obs["decodes"].count("reference")
        receipts[label] = digest(raw)

    stop(adopt(args, ""), "EMPTY_REVIEW_PIN", expect_capsule=False, expect_revision=False)
    stop(adopt(args, "0" * 64), "WRONG_REVIEW_PIN", decodes=("task",))
    _, old = run(review(source=alt, pin=digest(alternate)), 0, "OTHER_REVIEW")
    need(old != report, "SAME_GOAL_REPORT_DISTINCT")
    stop(adopt(args, digest(old)), "OLD_REVIEW_PIN", decodes=("task",))
    stop(adopt(review(source=alt, pin=digest(alternate)), digest(report)), "SAME_GOAL_REPLACEMENT",
         source=alt, decodes=("task",))

    replacement = b"Goal: Altered inert reference under the original role pin.\n"
    changed_wire = wire(dict(cap_obj, reference_b64=b64(replacement)))
    changed = fixture("repinned-capsule.json", changed_wire)
    changed_args = review(changed, digest(changed_wire))
    changed_obj, changed_report = run(changed_args, 0, "REPINNED_REVIEW")
    need(changed_obj["inputs"]["reference_source_sha256"] == rpin
         and changed_obj["inputs"]["draft_capsule_sha256"] == digest(changed_wire), "CHANGED_WIRE_BUT_OLD_ROLE_PIN")
    inert(changed_obj, changed_report, "REPINNED_REVIEW", replacement)
    observe(changed_args, 0, changed_report, "REPINNED_REVIEW", path=changed,
            ref_bytes=replacement, decodes=("task",))
    stop(adopt(changed_args, digest(changed_report)), "REFERENCE_ROLE_MISMATCH",
         path=changed, ref_bytes=replacement, decodes=("task", "reference"))

    invalid = fixture("invalid.txt", b"\xff")
    stop(adopt(review(source=invalid, pin=digest(b"\xff")), digest(report)), "INVALID_REVISION",
         source=invalid, expect_capsule=False)
    clarify_raw = b"Goal: Review totals.\r\nAmbiguity: Which totals?\r\n"
    clarify = fixture("clarify.txt", clarify_raw)
    clarify_args = review(source=clarify, pin=digest(clarify_raw))
    stop(adopt(clarify_args, digest(report)), "CLARIFY_REVISION", status="CLARIFY",
         source=clarify, expect_capsule=False)
    plain_raw = b"Unstructured synthetic revision.\n"
    plain = fixture("plain.txt", plain_raw)
    preview_plain = review(source=plain, pin=digest(plain_raw))
    plain_obj, plain_report = run(preview_plain, 2, "UNSTRUCTURED_PREVIEW")
    inert(plain_obj, plain_report, "UNSTRUCTURED_PREVIEW")
    need(plain_obj.get("status") == "UNSUPPORTED_COMPARISON", "UNSTRUCTURED_PREVIEW_STATUS")
    observe(preview_plain, 2, plain_report, "UNSTRUCTURED_PREVIEW", source=plain, expect_capsule=False)
    stop(adopt(preview_plain, digest(report)), "UNSTRUCTURED_REVISION",
         source=plain, expect_capsule=False)

    after_doctor, _ = run(["doctor"], 0, "DOCTOR_AFTER")
    need(after_doctor == before_doctor, "INSTALL_RECORD_AFTER")
    print(json.dumps(dict(status=PASS, originals_removed=True, native_byte_and_exit_parity=True,
                          native_stdout_eol=eol.hex(), report_sha256=digest(report),
                          native_stdout_sha256=digest(native_stdout),
                          review_stdout_b64=b64(report), adopted_stdout_b64=b64(output),
                          native_stdout_b64=b64(native_stdout),
                          review_reference_decodes=review_obs["decodes"].count("reference"),
                          adoption_reference_decodes=adoption_obs["decodes"].count("reference"),
                          refusal_reference_decode_counts=refusals, refusal_stdout_sha256=receipts,
                          oracle="ADDITIONAL_INSTRUMENTED_INSTALLED_CHILD_STDOUT_MATCHED_UNINSTRUMENTED",
                          caller_fixture_unchanged=True, install_record_unchanged=True), sort_keys=True))


if __name__ == "__main__":
    need(len(sys.argv) == 3, "USAGE")
    verify(*(Path(value).resolve() for value in sys.argv[1:]))
