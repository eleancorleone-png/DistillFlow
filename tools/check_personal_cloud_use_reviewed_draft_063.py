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
GOAL_BASE = "4ac27ec1d20d74328f4318bd87223c6cf5a6c0bf"
GOAL_PIN = "bda2ce50f09a38a94b2068920a20ad902b7d10199f110ad6f9acfd363aaaeddd"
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


def verify(installed, scratch, archive, installer, goal_archive=None):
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

        # A same-width goal edit must not change requirement/literal rows;
        # full source pin and the complete review still bind the selection.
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

    extra = {}
    if goal_archive is not None:
        goal_home = area / "old-069"
        goal_home.mkdir(mode=0o700)
        need(digest(goal_archive.read_bytes()) == GOAL_PIN, "GOAL_070_OLD_BUNDLE_PIN")
        need(line(invoke(installer, cwd, "init-workspace", goal_home, installer_profile=True),
                  0, "GOAL_070_OLD_INIT") == {"status": "WORKSPACE_READY"}, "GOAL_070_OLD_INIT_STATUS")
        got = line(invoke(installer, cwd, "install", goal_archive, "--sha256", GOAL_PIN,
                          "--workspace", goal_home, installer_profile=True), 0, "GOAL_070_OLD_INSTALL")
        goal_label = "distillflow-personal-cloud@0.61.0"
        goal_root = goal_home / goal_label
        need(got["status"] == "FILES_INSTALLED_NOT_EXECUTED"
             and got["workspace_relative_path"] == goal_label and got["sha256"] == GOAL_PIN
             and json.loads((goal_root / "SOURCE-PROVENANCE.json").read_bytes())["candidate_commit"] == GOAL_BASE,
             "GOAL_070_OLD_INSTALL_PROVENANCE")
        prior = goal_root / "preview" / "launch.py"
        need(line(invoke(prior, cwd, "doctor"), 0, "GOAL_070_OLD_DOCTOR") ==
             {"status": "INSTALLED_SOURCE_CONSISTENT", "scope": "INSTALLED_SOURCE_RECORD_ONLY"},
             "GOAL_070_OLD_DOCTOR_STATUS")

        before_goal, after_goal = "核对库存灯", "检查库存灯"
        start = len(b"Goal: ")
        before_bytes, after_bytes = before_goal.encode(), after_goal.encode()
        end = start + len(before_bytes)
        suffix = b"\r\nRequirement: Keep the tags\r\nInference: Check /demo/stock\r\n"
        source = b"Goal: " + before_bytes + suffix
        other = b"Goal: " + after_bytes + suffix
        need(len(before_bytes) == len(after_bytes) and source[:start] == other[:start]
             and source[end:] == other[end:] and source[start:end] != other[start:end],
             "GOAL_070_EXACT_ONLY_GOAL_CHANGED")
        original = save("goal-070-original", source)
        changed = save("goal-070-revision", other)
        producer = prep(prior, original, source, "--retain-draft")
        producer_new = prep(new, original, source, "--retain-draft")
        doc = line(producer, 0, "GOAL_070_RETAIN_OLD")
        need(line(producer_new, 0, "GOAL_070_RETAIN_NEW") == doc and producer_new.stdout == producer.stdout
             and base64.b64decode(doc["source_b64"], validate=True) == source,
             "GOAL_070_SAME_CAPSULE")
        selected_capsule = save("goal-070-capsule", producer.stdout)
        selected = args(selected_capsule, producer.stdout, changed, other)
        old_report, new_report = (call(launcher, *selected) for launcher in (prior, new))
        old_doc = line(old_report, 0, "GOAL_070_ACTUAL_OLD_REVIEW")
        new_doc = line(new_report, 0, "GOAL_070_ACTUAL_NEW_REVIEW")
        expected_pins = dict(draft_capsule_sha256=digest(producer.stdout), baseline_source_sha256=digest(source),
                             revised_source_sha256=digest(other))
        expected_goal = dict(before=dict(text=before_goal, range=[start, end]),
                             after=dict(text=after_goal, range=[start, end]))
        def review_wire(doc):
            return json.dumps(doc, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                              allow_nan=False).encode("utf-8") + b"\n"

        need(old_report.stdout == review_wire(old_doc) and new_report.stdout == review_wire(new_doc)
             and old_doc["inputs"] == new_doc["inputs"] == expected_pins
             and old_doc["status"] == new_doc["status"] == "INTENT_CHANGE_REVIEW"
             and old_doc["source_bytes_changed"] is True and old_doc["projected_content_changed"] is False
             and "goal_change" not in old_doc
             and new_doc == dict(old_doc, projected_content_changed=True, goal_change=expected_goal)
             and all(new_doc[key] is False for key in FLAGS)
             and all(row["change"] == "retained" for row in new_doc["requirements"] + new_doc["literals"]),
             "GOAL_070_EXACT_REVIEW_DELTA")
        same = args(selected_capsule, producer.stdout, original, source)
        same_old, same_new = (call(launcher, *same) for launcher in (prior, new))
        stable = line(same_old, 0, "GOAL_070_UNCHANGED_OLD")
        need(line(same_new, 0, "GOAL_070_UNCHANGED_NEW") == stable and same_old.stdout == same_new.stdout
             and "goal_change" not in stable and stable["projected_content_changed"] is False,
             "GOAL_070_UNCHANGED_LF_AND_PIN")
        old_pin, new_pin = digest(old_report.stdout), digest(new_report.stdout)
        rejected((*selected, "--use-reviewed-sha256", old_pin), "GOAL_070_OLD_REVIEW_PIN")
        with_old = call(prior, *selected, "--use-reviewed-sha256", old_pin)
        with_new = call(new, *selected, "--use-reviewed-sha256", new_pin)
        old_native, new_native = (prep(launcher, changed, other) for launcher in (prior, new))
        packet = line(with_new, 0, "GOAL_070_NEW_PIN_NATIVE")
        for run in (with_old, old_native, new_native):
            need(line(run, 0, "GOAL_070_ORDINARY_NATIVE") == packet and run.stdout == with_new.stdout,
                 "GOAL_070_EXACT_NATIVE_BYTES")
        need(old_pin != new_pin and packet["status"] == "UNSENT" and all(packet[key] is False for key in FLAGS),
             "GOAL_070_UNSENT_ONLY")
        extra["goal_change_070"] = dict(baseline=GOAL_BASE, baseline_bundle_sha256=GOAL_PIN,
                                      old_review_sha256=old_pin, new_review_sha256=new_pin,
                                      former_projection_changed=False, current_projection_changed=True,
                                      goal_ranges=[expected_goal[r]["range"] for r in ("before", "after")],
                                      same_capsule_and_revision=True, unchanged_review_exact_lf=True,
                                      stale_pin_refused=True, native_unsent_bytes_equal=True)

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
                          observed_inputs_and_caller_unchanged=True, os_wide_telemetry=False, **extra),
                     sort_keys=True))


if __name__ == "__main__":
    verify(*map(lambda arg: Path(arg).resolve(), sys.argv[1:]))
