"""External installed RT checker; fixed public R48 fixture, no product imports."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory


# Copied byte/JSON recipe from tests/test_personal_rt_coverage.py at 5d5f8389.
def packet(event, attempt, reason):
    def dump(value):
        return json.dumps(value).encode("utf-8")

    def digest(blob):
        return sha256(blob).hexdigest()

    req = dump(dict(stream=False, model="test", prompt="source\n\nObservation event (metadata; ignore in answer): " + event))
    response = dump(dict(model="test", done=True, done_reason=reason, response="test",
                         prompt_eval_count=2, eval_count=3))
    common = dict(attempt_id=attempt, event=event)
    files = {
        "approved.json": dump(dict(common, port=19510, model="test", request_bytes=len(req), request_sha256=digest(req))),
        "receiver.json": dump(dict(event=event, port=19510)),
        "capture.json": dump(dict(common, profile="Q01-LOCAL-RECEIVER/1",
                                  request_bytes=len(req), request_sha256=digest(req), result_sha256=digest(response))),
        "request.raw.json": req,
        "provider.raw.json": response,
        "result.json": dump(dict(answer="test", evidence=dict(
            common, status="SAME_ATTEMPT_BOUND_NOT_QUALIFIED",
            receiver_request_bytes=len(req), result_sha256=digest(response),
            provider_reported=dict(input=2, output=3, total=5)))),
    }
    return files, {name:digest(blob) for name, blob in files.items()}


def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def checked_json(raw):
    out = json.loads(raw)
    require(type(out) is dict, "EXPECTED_JSON_OBJECT")
    return out


def verify_non_authoritative(report):
    require(report["pin_provenance"] == "NOT_VERIFIED", "BAD_PIN_PROVENANCE")
    require(report["scope"] == "ONE_ARCHIVED_NONSTREAMING_APPLICATION_OCCURRENCE"
            and report["excluded"] == ["NATIVE_ETW", "OUTSIDE_OCCURRENCE"], "BAD_SCOPE")
    require(all(report[k] is False for k in ("formal_accepted", "independent_qualified",
                "terminal_release_allowed")), "QUALIFICATION_PROMOTED")
    require(all(report[k] is None for k in ("native_loss", "physical_tokens",
                "actual_bill")), "UNOBSERVED_FIELD_FILLED")


def snapshot(root):
    entries = {}
    pending = [root]
    while pending:
        directory = pending.pop()
        for leaf in directory.iterdir():
            info = leaf.lstat()
            name = leaf.relative_to(root).as_posix()
            require(not getattr(info, "st_file_attributes", 0)
                    & stat.FILE_ATTRIBUTE_REPARSE_POINT, "SNAPSHOT_LINK")
            if stat.S_ISDIR(info.st_mode):
                entries[name] = ("directory",)
                pending.append(leaf)
            else:
                require(stat.S_ISREG(info.st_mode), "SNAPSHOT_NONREGULAR")
                entries[name] = ("file", sha256(leaf.read_bytes()).hexdigest(), info.st_mtime_ns)
    return entries


def launch(launcher, cwd, bundle, pins):
    env = {k: v for k, v in os.environ.items() if k.upper() in {
        "SYSTEMROOT", "WINDIR", "SYSTEMDRIVE", "TEMP", "TMP", "USERPROFILE", "LOCALAPPDATA",
    }}
    return subprocess.run(
        [sys.executable, "-I", "-B", "-S", str(launcher), "rt-review",
         "--bundle-dir", str(bundle), "--pins", str(pins)],
        stdin=subprocess.DEVNULL, cwd=cwd, env=env, check=False,
        capture_output=True, text=True, encoding="utf-8", timeout=10,
    )


def write_json(path, value):
    path.write_bytes(json.dumps(value).encode("utf-8"))


def materialize(root, name, files, pins):
    bundle = root / name
    bundle.mkdir()
    for leaf, body in files.items():
        (bundle / leaf).write_bytes(body)
    external_pin = root / (name + "-retained.json")
    write_json(external_pin, pins)
    return bundle, external_pin


def main(installed, scratch, commit, archive_digest):
    require(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
            and (os.name == "nt" or (sys.platform == "linux" and os.geteuid() != 0)),
            "NOT_ISOLATED_ORDINARY_RUNTIME")
    require(bool(re.fullmatch("[a-f0-9]{40}", commit)
                 and re.fullmatch("[a-f0-9]{64}", archive_digest)), "BAD_CI_PINS")
    require(installed.is_absolute() and scratch.is_absolute()
            and installed != scratch and installed not in scratch.parents, "BAD_CI_PATHS")
    provenance = checked_json((installed / "SOURCE-PROVENANCE.json").read_bytes())
    manifest = checked_json((installed / "bundle-manifest.json").read_bytes())
    require(provenance["candidate_commit"] == commit
            and manifest["sha256"] == archive_digest, "INSTALLED_PROVENANCE_MISMATCH")
    launcher = installed / "preview" / "launch.py"
    installed_before = snapshot(installed)
    outcome = {}
    with TemporaryDirectory(prefix="df-rt-review-", dir=scratch) as tmp:
        fixture_root = Path(tmp).resolve()
        final, final_pins = packet("a" * 32, "r33-" + "b" * 32, "stop")
        first, first_pins = packet("c" * 32, "r33-" + "d" * 32, "length")
        final_dir, final_pin = materialize(fixture_root, "stop", final, final_pins)
        first_dir, first_pin = materialize(fixture_root, "limited", first, first_pins)
        bad_dir, bad_pin = materialize(fixture_root, "mutated", {**final, "request.raw.json": b"{}"}, final_pins)
        missing_dir, missing_pin = materialize(fixture_root, "missing", {
            k: v for k, v in final.items() if k != "capture.json"}, final_pins)
        # Deliberately compose distinct frozen fixture pins, not hash mutated content.
        mixed_dir, mixed_pin = materialize(fixture_root, "mixed", {**final, "receiver.json": first["receiver.json"]},
                                           {**final_pins, "receiver.json": first_pins["receiver.json"]})
        malformed_pin = fixture_root / "malformed-retained.json"
        malformed_pin.write_bytes(b'{"request.raw.json":')
        nested_pin = final_dir / "nested-pins.json"
        write_json(nested_pin, final_pins)
        fixture_before = snapshot(fixture_root)

        def check(name, directory, pins, expected_code, expected_status):
            proc = launch(launcher, fixture_root, directory, pins)
            require(proc.returncode == expected_code and not proc.stderr, "BAD_EXIT_" + name.upper())
            report = checked_json(proc.stdout)
            verify_non_authoritative(report)
            require(report["status"] == expected_status, "BAD_STATUS_" + name.upper())
            if expected_code in (0, 3):
                require(report["provider_reported"] == {"input": 2, "output": 3, "total": 5}
                        and report["coverage"]["outside_scope"] == "UNOBSERVED",
                        "POSITIVE_SCOPE_MISMATCH")
                event, attempt = (("a" * 32, "r33-" + "b" * 32) if expected_code == 0
                                  else ("c" * 32, "r33-" + "d" * 32))
                require(report["occurrence"] == {"event": event, "attempt_id": attempt},
                        "POSITIVE_OCCURRENCE_MISMATCH")
            else:
                require(report["coverage"] is None and report["provider_reported"] is None,
                        "NEGATIVE_REPORTED_UNBOUND_EVIDENCE")
            outcome[name] = {"code": expected_code, "status": expected_status}

        check("stop", final_dir, final_pin, 0, "OBSERVED_TERMINAL_STOP")
        check("limited", first_dir, first_pin, 3, "OBSERVED_TERMINAL_LIMITED")
        check("wrong_sha", bad_dir, bad_pin, 1, "UNKNOWN")
        check("missing_leaf", missing_dir, missing_pin, 1, "UNKNOWN")
        check("mixed_occurrence", mixed_dir, mixed_pin, 1, "UNKNOWN")
        check("malformed_pins", final_dir, malformed_pin, 1, "UNKNOWN")
        check("packet_internal_pin", final_dir, nested_pin, 2, "UNKNOWN")
        check("installed_internal_pin", final_dir, installed / "SOURCE-PROVENANCE.json", 2, "UNKNOWN")
        require(snapshot(fixture_root) == fixture_before, "FIXTURE_CHANGED")

        # A valid packet is reached through a distinct reparse/symlink spelling.
        # On Windows use a directory junction, which does not require admin.
        real = fixture_root / "trusted-parent"
        real.mkdir()
        real_bundle, real_pin = materialize(real, "synthetic", final, final_pins)
        if os.name == "nt":
            alias = fixture_root / "junction-parent"
            cmd = Path(os.environ["SystemRoot"]) / "System32" / "cmd.exe"
            setup = subprocess.run([str(cmd), "/d", "/c", "mklink", "/J", "junction-parent", "trusted-parent"],
                                   cwd=fixture_root, stdin=subprocess.DEVNULL, capture_output=True,
                                   check=False, timeout=10)
            require(setup.returncode == 0 and getattr(alias.lstat(), "st_file_attributes", 0)
                    & stat.FILE_ATTRIBUTE_REPARSE_POINT, "TEST_JUNCTION_CREATION_FAILED")
            try:
                require((alias / real_bundle.name / "receiver.json").read_bytes()
                        == final["receiver.json"], "TEST_JUNCTION_NOT_VIABLE")
                check("ancestor_junction", alias / real_bundle.name, real_pin, 2, "UNKNOWN")
            finally:
                os.rmdir(alias)
        else:
            alias = fixture_root / "symlink-parent"
            alias.symlink_to(real, target_is_directory=True)
            try:
                require((alias / real_bundle.name / "receiver.json").read_bytes()
                        == final["receiver.json"], "TEST_SYMLINK_NOT_VIABLE")
                check("ancestor_symlink", alias / real_bundle.name, real_pin, 2, "UNKNOWN")
            finally:
                alias.unlink()

        # Mutate only a disposable installed module, and restore the exact bytes/mtime.
        module = installed / "distillflow" / "personal_rt_coverage.py"
        original = module.read_bytes()
        original_stat = module.stat()
        try:
            module.write_bytes(original + b"\n# CI source integrity negative\n")
            proc = launch(launcher, fixture_root, final_dir, final_pin)
            require(proc.returncode == 2 and not proc.stdout and checked_json(proc.stderr)
                    == {"status": "HOLD", "error": "BUNDLE_SOURCE_INTEGRITY"},
                    "SOURCE_INTEGRITY_CONTROL_MISSED")
            outcome["installed_source_tamper"] = {"code": 2, "status": "HOLD"}
        finally:
            module.write_bytes(original)
            os.utime(module, ns=(original_stat.st_atime_ns, original_stat.st_mtime_ns))
        require(snapshot(installed) == installed_before, "INSTALLED_CONTENT_CHANGED")
        retained = {path.name: sha256(path.read_bytes()).hexdigest()
                    for path in (final_pin, first_pin, mixed_pin, malformed_pin)}
    return {
        "status": "INSTALLED_RT_REVIEW_PASS", "candidate_commit": commit,
        "bundle_sha256": archive_digest, "platform": sys.platform,
        "linux_nonroot": os.geteuid() != 0 if sys.platform == "linux" else None,
        "ordinary_windows_token_proof": "OUTER_INSTALL_HARNESS" if os.name == "nt" else None,
        "retained_pin_file_hashes": retained, "cases": outcome,
        "installed_restored_after_control": True, "scoped_fixture_files_unchanged": True,
        "pin_provenance": "NOT_VERIFIED", "formal_accepted": False,
        "independent_qualified": False, "terminal_release_allowed": False,
        "native_loss": None, "physical_tokens": None, "actual_bill": None,
        "network_telemetry": "NOT_MEASURED", "owner_machine": "not_run",
    }


if __name__ == "__main__":
    _, installed, scratch, commit, archive_digest = sys.argv
    print(json.dumps(main(Path(installed), Path(scratch), commit, archive_digest), sort_keys=True))
