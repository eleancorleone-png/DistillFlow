"""Exercise actual 058/057 to 056 handoff without logging either input."""
import base64
import contextlib
import io
import json
import os
from pathlib import Path
import runpy
import sys

H = runpy.run_path(str(Path(__file__).with_name("check_personal_cloud_task_intent_review_057.py")))
invoke, digest, FLAGS = (H[k] for k in ("invoke", "digest", "FLAGS"))
BASE = "e4d3af2e660ccaba3607fa3446b8417edb7927aa"
PIN = "ef1a705da44e446baf1e6397ac82484d78e92ca059448d93866ea1834fa3a182"
PASS = "INSTALLED_USE_REVIEWED_DRAFT_PASS_063"
HOLD = dict(FLAGS, status="HOLD", reason="TASK_INTENT_REVIEW_UNAVAILABLE")


def need(ok, reason):
    if not ok:
        raise RuntimeError("REVIEWED_063_" + reason)


def line(run, code, tag):
    need(run.returncode == code and not run.stderr and len(run.stdout.splitlines()) == 1, tag)
    return json.loads(run.stdout)


def body(raw):
    if raw.endswith(b"\r\n"):
        return raw[:-2]
    need(raw.endswith(b"\n"), "NO_TERMINAL_NEWLINE")
    return raw[:-1]


def verify(installed, scratch, archive, installer):
    area = scratch / "reviewed-063"
    cwd, inputs, old_home = (area / name for name in ("caller", "inputs", "old"))
    area.mkdir(mode=0o700)
    for path in (cwd, inputs, old_home):
        path.mkdir(mode=0o700)
    need(digest(archive.read_bytes()) == PIN, "OLD_PIN")
    need(line(invoke(installer, cwd, "init-workspace", old_home, installer_profile=True),
              0, "OLD_INIT") == {"status": "WORKSPACE_READY"}, "OLD_INIT_STATUS")
    receipt = line(invoke(installer, cwd, "install", archive, "--sha256", PIN, "--workspace",
                          old_home, installer_profile=True), 0, "OLD_INSTALL")
    label = "distillflow-personal-cloud@0.54.0"
    need(receipt["status"] == "FILES_INSTALLED_NOT_EXECUTED"
         and receipt["workspace_relative_path"] == label and receipt["sha256"] == PIN, "OLD_RECEIPT")
    root = old_home / label
    need(json.loads((root / "SOURCE-PROVENANCE.json").read_bytes())["candidate_commit"] == BASE,
         "OLD_PROVENANCE")
    old = root / "preview" / "launch.py"
    new = installed / "preview" / "launch.py"
    for launcher in (old, new):
        need(line(invoke(launcher, cwd, "doctor"), 0, "DOCTOR") ==
             {"status": "INSTALLED_SOURCE_CONSISTENT", "scope": "INSTALLED_SOURCE_RECORD_ONLY"},
             "DOCTOR_STATUS")
    unchanged = {}

    def save(name, data):
        path = inputs / (name + ".txt")
        path.write_bytes(data)
        unchanged[path] = data
        return path

    def prep(launcher, path, raw, *options):
        return invoke(launcher, cwd, "task-intent-prepare", "--file", path,
                      "--sha256", digest(raw), *options)

    def args(capsule, capsule_bytes, revision, revision_bytes):
        return ("--draft-capsule", capsule, "--draft-capsule-sha256", digest(capsule_bytes),
                "--revised-source", revision, "--revised-source-sha256", digest(revision_bytes))

    def call(launcher, *options):
        return invoke(launcher, cwd, "task-intent-review", *options)

    def rejected(options, tag, expected=HOLD):
        need(line(call(new, *options), 2, tag) == expected, tag + "_NO_PACKET")

    fingerprints, probes = [], []
    for n, (goal, before_req, after_req, literal) in enumerate((
            ("核对库存灯", "Retain 31 ms", "Retain 48 ms", "/demo/stock"),
            ("Inspect outdoor tags", "Keep every tag", "Keep only 2 tags", "/demo/labels"))):
        baseline = ("Goal: " + goal + "\r\nRequirement: " + before_req
                    + "\r\nInference: Note " + literal + "\r\n").encode()
        revised = ("Goal: " + goal + "\nRequirement: " + after_req
                   + "\nSuggestion: Note " + literal + "\n").encode()
        base_path = save("original-" + str(n), baseline)
        revised_path = save("revised-" + str(n), revised)
        capsule_run = prep(new, base_path, baseline, "--retain-draft")
        capsule = line(capsule_run, 0, "ACTUAL_PRODUCER")
        need(capsule["schema"] == "DF-LOCAL-DRAFT/1"
             and base64.b64decode(capsule["source_b64"], validate=True) == baseline, "ACTUAL_CAPSULE")
        capsule_path = save("capsule-" + str(n), capsule_run.stdout)
        parked = area / ("parked-" + str(n))
        base_path.rename(parked)
        del unchanged[base_path]
        unchanged[parked] = baseline
        need(not base_path.exists(), "OLD_PATH_RETIRED")

        selected = args(capsule_path, capsule_run.stdout, revised_path, revised)
        old_review, new_review = (call(launcher, *selected) for launcher in (old, new))
        checked = line(new_review, 0, "NATIVE_REVIEW")
        need(line(old_review, 0, "OLD_REVIEW") == checked and old_review.stdout == new_review.stdout
             and checked["status"] == "INTENT_CHANGE_REVIEW"
             and new_review.stdout.endswith(b"\n") and not new_review.stdout.endswith(b"\r\n"),
             "EXACT_OLD_REVIEW_LF")
        reqs = {r["change"]: r["text"] for r in checked["requirements"]}
        need(reqs == {"added": after_req, "removed": before_req}, "REVIEW_REQUIREMENTS")
        selected_pin = digest(new_review.stdout)
        use = ("--use-reviewed-sha256", selected_pin)
        need(line(call(old, *selected, *use), 2, "OLD_HANDOFF_ABSENT") == HOLD, "OLD_HANDOFF_REFUSED")
        result = call(new, *use, *selected) if n else call(new, *selected, *use)
        packet = line(result, 0, "ACTUAL_HANDOFF")
        native = prep(new, revised_path, revised)
        previous_native = prep(old, revised_path, revised)
        need(line(native, 0, "NATIVE_PREP") == packet
             and line(previous_native, 0, "OLD_NATIVE_PREP") == packet
             and body(result.stdout) == body(native.stdout) == body(previous_native.stdout),
             "EXACT_NATIVE_W06_PAYLOAD")
        content = base64.b64decode(packet["instruction_request"]["original_b64"], validate=True)
        lowered = json.loads(content)
        anchor = revised.index(after_req.encode())
        need(packet["status"] == "UNSENT" and all(packet[key] is False for key in FLAGS)
             and lowered["source_sha256"] == packet["instruction_request"]["source_sha256"] == digest(revised)
             and packet["instruction_request"]["sha256"] == digest(content)
             and {"role": "confirmed", "text": after_req, "ranges": [[anchor, anchor + len(after_req.encode())]]}
             in lowered["records"], "W06_INDEPENDENT_RANGE")
        fingerprints.append(digest(body(result.stdout)))

        # The review's requirement/literal projection ignores a same-width goal
        # text change, but full source pin and full native review must still bind.
        swapped = revised
        loc = len(b"Goal: ")
        end = swapped.index(b"\n")
        swapped = swapped[:loc] + b"X" * (end - loc) + swapped[end:]
        swapped_path = save("swapped-" + str(n), swapped)
        alternate_selection = args(capsule_path, capsule_run.stdout, swapped_path, swapped)
        alt = line(call(new, *alternate_selection), 0, "SWAPPED_NATIVE_REVIEW")
        need(alt["requirements"] == checked["requirements"]
             and alt["literals"] == checked["literals"]
             and alt["inputs"]["revised_source_sha256"] != checked["inputs"]["revised_source_sha256"],
             "OUTSIDE_PROJECTION_WITNESS")
        need(line(prep(new, swapped_path, swapped), 0, "SWAPPED_ORDINARY")["status"] == "UNSENT",
             "SWAPPED_ORDINARY_PREPARES")
        rejected((*alternate_selection, *use), "OLD_PIN_NEW_GOAL")
        probes.append((selected, use, capsule_path, revised_path, baseline, revised))

    orig, use, capsule_path, revision, _, revised = probes[0]
    reviewed = call(new, *orig).stdout
    rejected((*orig, "--use-reviewed-sha256", digest(body(reviewed))), "NO_LF")
    rejected((*orig, "--use-reviewed-sha256", digest(body(reviewed) + b"\r\n")), "WRONG_CRLF")
    rejected((*orig, "--use-reviewed-sha256", "0" * 64), "WRONG_REVIEW_PIN")
    rejected((*orig, "--use-reviewed-sha256", digest(revised)), "PIN_ROLE_SWAP")
    rejected((*orig, "--use-reviewed-sha256", "bad"), "PIN_SYNTAX")
    rejected((*orig, *use, *use), "DUPLICATE_USE")
    rejected((*orig, "--use-reviewed-sha256"), "MISSING_VALUE")
    rejected((*orig, *use, "--baseline-source", revision), "MIXED_MODES")
    other = probes[1][2]
    rejected((*args(other, unchanged[other], revision, revised), *use), "OTHER_CAPSULE_REPIN")
    torn = save("torn", unchanged[capsule_path][:-3])
    rejected((*args(torn, unchanged[torn], revision, revised), *use), "TORN_CAPSULE")
    large = save("too-large", b"X" * 8193)
    rejected((*args(capsule_path, unchanged[capsule_path], large, unchanged[large]), *use), "OVERSIZE")
    plain = save("verbatim", b"Write a short introduction.\n")
    rejected((*args(capsule_path, unchanged[capsule_path], plain, unchanged[plain]), *use), "OPAQUE")
    managed = inputs / "controlled-managed"
    managed.mkdir()
    (managed / ".handoff").mkdir()
    managed_file = managed / "revision.txt"
    managed_file.write_bytes(revised)
    unchanged[managed_file] = revised
    rejected((*args(capsule_path, unchanged[capsule_path], managed_file, revised), *use), "MANAGED")
    conflict_text = b"Goal: Compare totals\nConflict: Unknown count\n"
    conflict = save("conflicting", conflict_text)
    selection = args(capsule_path, unchanged[capsule_path], conflict, conflict_text)
    start = conflict_text.index(b"Unknown count")
    safe_clarify = dict(FLAGS, status="CLARIFY", reason="CONFLICTING_OR_UNSPECIFIED_INTENT",
                        clarification_ranges=[[start, start + len(b"Unknown count")]])
    need(line(call(new, *selection), 2, "OLD_CLARIFY") == safe_clarify, "OLD_CLARIFY_WIRE")
    rejected((*selection, *use), "CLARIFY", safe_clarify)

    alias = inputs / "linked.txt"
    os.link(revision, alias)
    try:
        rejected((*args(capsule_path, unchanged[capsule_path], alias, revised), *use), "HARDLINK")
    finally:
        alias.unlink()

    # Separate actual installed Python boundary probe; no substitute for the
    # fresh native entry points exercised above. Capture all stdout locally.
    sys.path.insert(0, str(installed))
    from distillflow import task_intent_review as module
    need(Path(module.__file__).resolve() == installed / "distillflow" / "task_intent_review.py",
         "PROBE_INSTALLED_MODULE")
    real_read, real_compile, limit = module._read_pinned, module._prepare_raw, module._MAX_PACKET
    reads, compiled = [], []

    def read(path, *tail):
        reads.append(Path(path))
        return real_read(path, *tail)

    def compile_once(raw, pin):
        compiled.append(digest(raw))
        return real_compile(raw, pin)

    def observe(options, cap=None):
        reads.clear()
        compiled.clear()
        module._read_pinned, module._prepare_raw = read, compile_once
        if cap is not None:
            module._MAX_PACKET = cap
        buffer = io.BytesIO()
        with io.TextIOWrapper(buffer, encoding="utf-8", newline="\n") as stdout:
            try:
                with contextlib.redirect_stdout(stdout):
                    rc = module.main(list(map(str, options)), installed_root=installed)
                    stdout.flush()
                result = json.loads(buffer.getvalue())
            finally:
                module._read_pinned, module._prepare_raw, module._MAX_PACKET = real_read, real_compile, limit
        return rc, result

    rc, packet = observe((*orig, *use))
    need(rc == 0 and packet["status"] == "UNSENT"
         and reads == [capsule_path, revision] and compiled == [digest(revised)], "PROBE_EXACT_POSITIVE")
    rc, packet = observe((*orig, "--use-reviewed-sha256", "0" * 64))
    need(rc == 2 and packet == HOLD and reads == [capsule_path, revision]
         and compiled == [digest(revised)], "PROBE_BAD_PIN_NO_REPLAY")
    rc, packet = observe((*orig, "--use-reviewed-sha256", "bad"))
    need(rc == 2 and packet == HOLD and reads == [] and compiled == [], "PROBE_SYNTAX_BEFORE_READ")
    rc, packet = observe((*orig, *use), cap=1)
    need(rc == 2 and packet == HOLD, "PROBE_CAP_NO_PACKET")

    need(not list(cwd.iterdir()) and all(p.read_bytes() == data for p, data in unchanged.items())
         and all(not (inputs / ("original-" + str(i) + ".txt")).exists() for i in range(2)),
         "OBSERVED_SCOPE_UNCHANGED")
    print(json.dumps(dict(FLAGS, status=PASS, baseline=BASE, old_mode_absent=True,
                          exact_native_unsent=True, real_handoffs=2, revised_output_sha256=fingerprints,
                          authored_goal_swap_rejected=True, lf_bound=True, native_refusal_controls=17,
                          observed_each_selected_read_once=True, observed_revision_prepared_once=True,
                          observed_inputs_and_caller_unchanged=True, os_wide_telemetry=False),
                     sort_keys=True))


if __name__ == "__main__":
    verify(*map(lambda arg: Path(arg).resolve(), sys.argv[1:]))
