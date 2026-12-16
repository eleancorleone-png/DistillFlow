"""Ordinary Windows installed FILE dependency smoke with bounded fault witnesses.

Only public synthetic Python buffers are used. This harness verifies approved
path/bytes/size and native task receipts, not durable cross-time file identity.
"""
from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
import io
import json
import os
import re
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

PRIMARY = b"def bump(n):\n    return n - 1\n"
DEPENDENCY = b"def neutral(n):\n    return n + 17\n"
TASK = "Increment instead of decrement in the public example."
PROJECT = "fixture-dependency-014"
RUNTIME_ENV = {"SYSTEMROOT","WINDIR","SYSTEMDRIVE","TEMP","TMP","USERPROFILE","LOCALAPPDATA"}
PRIMARY_MARKER = "intake-attempt.json"
DEPENDENCY_MARKER = "dependency-attempt.json"
SPEC = "edit-spec.json"


def need(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def pin(data):
    return sha256(data).hexdigest()


def json_file(path):
    return json.loads(path.read_bytes())


def wrong(value):
    return ("0" if value[0] != "0" else "1") + value[1:]


def snapshot(path):
    return {p.relative_to(path).as_posix(): p.read_bytes() if p.is_file() else None
            for p in path.rglob("*")}


def invoke(launcher, cwd, action, argv):
    return subprocess.run([sys.executable, "-I", "-B", "-S", str(launcher), action, *argv],
                          cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, timeout=40,
                          env={k:v for k,v in os.environ.items() if k.upper() in RUNTIME_ENV},
                          check=False)


def direct(main, argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        try:
            status = main(list(argv))
        except SystemExit as ex:
            status = ex.code
    return status, out.getvalue().encode(), err.getvalue().encode()


def primary_args(source, work):
    return ("--source", str(source), "--sha256", pin(PRIMARY), "--length", str(len(PRIMARY)),
            "--project", PROJECT, "--symbol", "bump", "--task", TASK, "--work", str(work),
            "--approve-local-snapshot")


def dependency_args(source, digest=None, length=None):
    return ("--dependency", str(source), "--dependency-sha256", digest or pin(DEPENDENCY),
            "--dependency-length", str(len(DEPENDENCY) if length is None else length),
            "--approve-local-dependency")


def decision(status, out, err, *, hold=False):
    need(status == 2 and not err and len(out.splitlines()) == 1, "MALFORMED_PREPARATION_REFUSAL")
    reply = json.loads(out)
    need(reply["status"] in (("HOLD",) if hold else ("HOLD","REJECTED"))
         and reply["authorized_dispatch"] is False and "spec" not in reply,
         "REFUSAL_REPORTED_SUCCESS_OR_USABLE_SPEC")
    return reply


def main(installed, scratch):
    need(os.name == "nt" and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,
         "NATIVE_WINDOWS_ISOLATED_REQUIRED")
    installed, scratch = installed.resolve(strict=True), scratch.resolve(strict=True)
    need(installed.is_dir() and scratch.is_dir() and installed != scratch
         and installed not in scratch.parents, "PRIVATE_FIXTURE_SCOPE")
    launcher = installed / "preview" / "launch.py"
    sys.path.insert(0, str(installed))
    try:
        from distillflow import code_edit, edit_cli, file_personal, personal_prepare_cli as prep
    finally:
        sys.path.pop(0)
    for mod in (code_edit, edit_cli, file_personal, prep):
        member = installed / "distillflow" / (mod.__name__.rsplit(".", 1)[1] + ".py")
        need(Path(mod.__file__).resolve(strict=True) == member, "FIXTURE_IMPORT_NOT_INSTALLED")
    deliveries = {}

    with TemporaryDirectory(prefix="fixture-dependent-014-", dir=scratch) as td:
        root = Path(td).resolve()
        primary = root / "main.py"
        helper = root / "helper.py"
        primary.write_bytes(PRIMARY)
        helper.write_bytes(DEPENDENCY)

        def require_audit(work, *, dependency_status):
            first = json_file(work / PRIMARY_MARKER)
            second = json_file(work / DEPENDENCY_MARKER)
            need(first["installation"] == second["installation"] and
                 first["file_task_id"] != second["file_task_id"] and
                 first["authorized_dispatch"] is second["authorized_dispatch"] is False,
                 "FILE_ATTEMPTS_NOT_DISTINCT_AND_BOUND")
            installation = file_personal.FileInstallation(**first["installation"])
            files = file_personal.FilePersonal(installation, principal_id="operator",
                project_id=PROJECT, mode=file_personal.FileMode.RECOVERY)
            one = files.reconcile(first["file_task_id"])
            two = files.reconcile(second["file_task_id"])
            need(one["status"] == "DELIVERED" and one["expected_sha256"] == pin(PRIMARY)
                 and one["expected_bytes"] == len(PRIMARY) and
                 one["receipt"]["actual_sha256"] == pin(PRIMARY), "PRIMARY_NATIVE_AUDIT_NOT_RETAINED")
            if dependency_status is not None:
                need(two["status"] == dependency_status, "UNEXPECTED_SECOND_NATIVE_STATE")
            if two["status"] == "DELIVERED":
                need(two["expected_sha256"] == pin(DEPENDENCY) and two["expected_bytes"] == len(DEPENDENCY)
                     and two["receipt"]["actual_sha256"] == pin(DEPENDENCY),
                     "SECOND_DELIVERY_CONTENT_UNBOUND")
            return one["status"], two["status"]

        # Actual prepared dependency, temporary fixture originals only.
        both = root / "accepted"
        good = invoke(launcher, root, "prepare", primary_args(primary, both) + dependency_args(helper))
        need(good.returncode == 0 and not good.stderr, "APPROVED_DEPENDENCY_PREPARE_FAILED")
        report = json.loads(good.stdout)
        spec_path = both / SPEC
        need(report["status"] == "PREPARED" and report["authorized_dispatch"] is False
             and Path(report["spec"]) == spec_path, "TWO_FILE_SPEC_NOT_PUBLISHED")
        spec = json_file(spec_path)
        need(spec["target"] == "main.py" and spec["symbol"] == "bump" and
             set(spec["files"]) == {"main.py", "helper.py"} and spec["required"] == ["helper.py"],
             "DEPENDENCY_CHANGED_EDIT_SCOPE")
        deliveries["valid_pair"] = require_audit(both, dependency_status="DELIVERED")

        before = snapshot(both)
        destination = root / "preview.json"
        argv = ("--spec", str(spec_path), "--manifest-sha256", report["manifest_sha256"], "--out", str(destination))
        outcome = invoke(launcher, root, "preview", argv)
        need(outcome.returncode == 0 and not outcome.stderr, "DEPENDENCY_PREVIEW_FAILED")
        artifact = json_file(destination)
        visible = json.loads(outcome.stdout)
        request = json.loads(artifact["request_utf8"])
        content = request["messages"][0]["content"]
        first_block = "--- main.py (current, byte 0) ---\n" + PRIMARY.decode() + "\n"
        second_block = "--- helper.py (current, byte 0) ---\n" + DEPENDENCY.decode() + "\n"
        need(visible["status"] == artifact["status"] == "PREVIEW" and
             artifact["target"] == "main.py" and artifact["symbol"] == "bump"
             and artifact["source_sha256"] == pin(PRIMARY) and
             artifact["manifest_sha256"] == report["manifest_sha256"] and
             {tuple(x) for x in artifact["selection"]} == {
                 ("main.py", 0, len(PRIMARY)), ("helper.py", 0, len(DEPENDENCY))}
             and len(artifact["selection"]) == 2 and content.count(first_block) == 1
             and content.count(second_block) == 1
             and "Edit only the body of top-level function bump in main.py." in content
             and "function neutral in helper.py" not in content and
             visible["request_sha256"] == pin(artifact["request_utf8"].encode()),
             "APPROVED_READ_ONLY_DEPENDENCY_MISSING_FROM_EXACT_PREVIEW")
        guard_out = root / "direct-no-provider.json"
        with patch.object(edit_cli, "DeepSeek", side_effect=AssertionError("FIXTURE_PROVIDER_FORBIDDEN")) as provider, \
             patch.object(code_edit.CodeEdit, "approve_new", side_effect=AssertionError("FIXTURE_APPROVAL_FORBIDDEN")) as ap, \
             patch.object(code_edit.CodeEdit, "generate", side_effect=AssertionError("FIXTURE_GENERATION_FORBIDDEN")) as gen:
            status, raw, err = direct(edit_cli.main, ("preview", *argv[:-1], str(guard_out)))
            need(status == 0 and not err and json.loads(raw)["status"] == "PREVIEW"
                 and provider.call_count == ap.call_count == gen.call_count == 0
                 and guard_out.read_bytes() == destination.read_bytes(),
                 "INSTALLED_DIRECT_PREVIEW_TOUCHED_EFFECT_OR_CHANGED_REQUEST")
        need(snapshot(both) == before, "PREVIEW_CHANGED_PREPARED_STATE")

        single = root / "legacy"
        only = invoke(launcher, root, "prepare", primary_args(primary, single))
        need(only.returncode == 0 and not only.stderr and json.loads(only.stdout)["status"] == "PREPARED",
             "LEGACY_PREPARE_REGRESSION")
        single_spec = json_file(single / SPEC)
        need(single_spec["required"] == [] and set(single_spec["files"]) == {"main.py"}
             and not (single / DEPENDENCY_MARKER).exists(), "LEGACY_SINGLE_SOURCE_SHAPE_CHANGED")

        preflight = []
        def reject_pre(label, dep_flags, *, source=primary):
            work = root / ("deny-" + label)
            rejected = invoke(launcher, root, "prepare", primary_args(source, work) + dep_flags)
            decision(rejected.returncode, rejected.stdout, rejected.stderr)
            need(not work.exists(), "PREFLIGHT_CREATED_WORKSPACE")
            preflight.append(label)

        reject_pre("missing_confirmation", dependency_args(helper)[:-1])
        reject_pre("missing_dependency_pin", ("--dependency", str(helper), "--dependency-length",
                                               str(len(DEPENDENCY)), "--approve-local-dependency"))
        reject_pre("repeated_dependency", dependency_args(helper) + ("--dependency", str(helper)))
        reject_pre("invalid_dependency_length", dependency_args(helper, length=0))
        reject_pre("wrong_dependency_length", dependency_args(helper, length=len(DEPENDENCY)+1))
        reject_pre("missing_dependency_path", dependency_args(root / "absent.py"))
        reject_pre("same_path", dependency_args(primary, digest=wrong(pin(PRIMARY)), length=len(PRIMARY)))
        reject_pre("case_alias", dependency_args(primary.with_name(primary.name.upper()),
                                                 digest=wrong(pin(PRIMARY)), length=len(PRIMARY)))
        twin = root / "samebytes.py"
        twin.write_bytes(PRIMARY)
        reject_pre("same_digest", dependency_args(twin, digest=pin(PRIMARY), length=len(PRIMARY)))
        label_folder = root / "alias-label"
        label_folder.mkdir()
        same_label = label_folder / "main.py"
        same_label.write_bytes(DEPENDENCY)
        reject_pre("same_logical_label", dependency_args(same_label))
        alias = root / "hardlink.py"
        os.link(helper, alias)
        try:
            reject_pre("hardlinked_dependency", dependency_args(alias))
        finally:
            alias.unlink()
        safe = root / "trusted-parent"
        safe.mkdir()
        (safe / "junction-source.py").write_bytes(DEPENDENCY)
        junction = root / "junction-parent"
        cmd = Path(os.environ["SystemRoot"]) / "System32" / "cmd.exe"
        made = subprocess.run([str(cmd), "/d", "/c", "mklink", "/J", "junction-parent", "trusted-parent"],
                              cwd=root, stdin=subprocess.DEVNULL, capture_output=True, timeout=20)
        need(made.returncode == 0 and junction.is_dir(), "FIXTURE_JUNCTION_NOT_CREATED")
        try:
            reject_pre("reparse_ancestor", dependency_args(junction / "junction-source.py"))
        finally:
            junction.rmdir()

        wrong_sha = root / "wrong-second-sha"
        negative = invoke(launcher, root, "prepare", primary_args(primary, wrong_sha) +
                          dependency_args(helper, digest=wrong(pin(DEPENDENCY))))
        decision(negative.returncode, negative.stdout, negative.stderr, hold=True)
        need(not (wrong_sha / SPEC).exists(), "WRONG_SECOND_DIGEST_PUBLISHED_SPEC")
        deliveries["wrong_second_sha"] = require_audit(wrong_sha, dependency_status=None)
        need(deliveries["wrong_second_sha"][1] != "DELIVERED", "WRONG_SECOND_DIGEST_DELIVERED")

        fault_second = root / "interrupt-before-second-delivery"
        native_deliver = file_personal.FilePersonal.deliver
        ids = []

        def interrupt_delivery(self, approval):
            marker = PRIMARY_MARKER if not ids else DEPENDENCY_MARKER
            d = json_file(fault_second / marker)
            need(d["file_task_id"] == approval.task, "TASK_ID_NOT_RETAINED_BEFORE_NATIVE_DELIVERY")
            ids.append(approval.task)
            if len(ids) == 2:
                raise OSError("synthetic interruption before second native delivery")
            need(len(ids) == 1, "UNSOLICITED_DELIVERY_REPLAY")
            return native_deliver(self, approval)

        args = primary_args(primary, fault_second) + dependency_args(helper)
        with patch.object(file_personal.FilePersonal, "deliver", new=interrupt_delivery):
            r = direct(prep.main, args)
            decision(*r, hold=True)
            need(len(ids) == 2 and not (fault_second / SPEC).exists(), "SECOND_FAULT_SCOPE_WRONG")
            saved = snapshot(fault_second)
            decision(*direct(prep.main, args))
            need(len(ids) == 2 and snapshot(fault_second) == saved, "FAILED_PREPARE_AUTOMATIC_RETRY")
        deliveries["before_second_delivery"] = require_audit(fault_second, dependency_status="UNKNOWN")

        fault_publish = root / "interrupt-final-publication"
        renames = []
        real_rename = os.rename
        def before_publish(previous, new, *rest, **more):
            if Path(new) == fault_publish / SPEC:
                pending = Path(previous)
                need(pending.parent == fault_publish and pending.is_file() and
                     json_file(pending)["required"] == ["helper.py"], "EXPECTED_PREPARED_PENDING_SPEC")
                renames.append(pending.name)
                raise OSError("synthetic interruption before atomic publication")
            return real_rename(previous, new, *rest, **more)

        args = primary_args(primary, fault_publish) + dependency_args(helper)
        with patch.object(prep.os, "rename", side_effect=before_publish):
            decision(*direct(prep.main, args), hold=True)
            need(len(renames) == 1 and not (fault_publish / SPEC).exists(),
                 "FINAL_PUBLICATION_FAULT_SCOPE_WRONG")
            saved = snapshot(fault_publish)
            decision(*direct(prep.main, args))
            need(len(renames) == 1 and snapshot(fault_publish) == saved, "PUBLICATION_ERROR_AUTOMATIC_RETRY")
        deliveries["before_final_publication"] = require_audit(fault_publish, dependency_status="DELIVERED")
        need(primary.read_bytes() == PRIMARY and helper.read_bytes() == DEPENDENCY and
             twin.read_bytes() == PRIMARY and same_label.read_bytes() == DEPENDENCY,
             "ORIGINAL_FIXTURE_BYTES_CHANGED")
        print(json.dumps({"status":"INSTALLED_W07_EXPLICIT_PREVIEW_DEPENDENCY_PASS",
                          "primary_only_target":True,"both_full_ranges_present":True,
                          "request_sha256":visible["request_sha256"],"legacy_single_source_unchanged":True,
                          "source_bytes_unchanged":True,"ordinary_windows_token_proof":"OUTER_INSTALL_HARNESS",
                          "side_effect_entrypoint_calls_in_direct_preview":0,
                          "preflight_refusals_without_workspace":preflight,
                          "native_task_statuses_by_primary_and_dependency":deliveries,
                          "faulted_final_spec_absent_no_replay":True,"formal_acceptance":False,
                          "durable_cross_time_file_identity_proven":False,"owner_machine":"not_run"},
                         sort_keys=True))


if __name__ == "__main__":
    _, package, scratch = sys.argv
    try:
        main(Path(package), Path(scratch))
    except Exception as exc:
        # The caller captured stdout and records only a bounded category.
        # Never emit values, environment, fixture paths, or tracebacks.
        why = exc.args[0] if type(exc) is RuntimeError and len(exc.args) == 1 else ""
        if not isinstance(why, str) or not re.fullmatch(r"[A-Z][A-Z_0-9]{1,76}", why):
            import traceback
            line = traceback.extract_tb(exc.__traceback__)[-1].lineno
            why = f"FIXTURE_{type(exc).__name__.upper()}_LINE_{line}"
        print(json.dumps({"status":"INSTALLED_W07_EXPLICIT_PREVIEW_DEPENDENCY_HOLD","reason":why}))
        raise SystemExit(2)
