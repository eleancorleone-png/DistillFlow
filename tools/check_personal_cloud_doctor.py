"""Installed doctor CI check: exact source consistency, never authenticity.

Use after the existing installer externally verifies the bundle. This checker
separates real launcher outcomes from a guarded witness over its unchanged
bootstrap code. No worker hooks, network monitoring, or user-input scanning.
"""
from hashlib import sha1, sha256
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory

GOOD = {"status":"INSTALLED_SOURCE_CONSISTENT", "scope":"INSTALLED_SOURCE_RECORD_ONLY"}
HOLD = {"status":"HOLD", "error":"BUNDLE_SOURCE_INTEGRITY",
        "guidance":"REINSTALL_FROM_INDEPENDENTLY_SHA256_VERIFIED_ARCHIVE"}
MARKER = "FIXTURE_PRIVATE_ENV_PATH_INPUT_010"
TRIPWIRE = b'raise RuntimeError("FIXTURE_PACKAGE_IMPORT_TRIPWIRE_010")\n'
MEMBER = "distillflow/__init__.py"

# Run the actual embedded bootstrap in a separate isolated interpreter. Guard
# package executable code, not its source reads; verify_source must read source.
# This augments, not replaces, the subprocess end-to-end launcher assertions.
AUDIT_DRIVER = r"""
import os
from pathlib import Path
import runpy
import sys

installed = str(Path(sys.argv[1]))
launch = os.path.join(installed, "preview", "launch.py")
package = os.path.normcase(os.path.abspath(os.path.join(installed, "distillflow")))
private = os.path.normcase(os.path.abspath(sys.argv[2]))

def within(raw, directory):
    if type(raw) not in (str, bytes):
        return False
    value = os.path.normcase(os.path.abspath(os.fsdecode(raw)))
    return value == directory or value.startswith(directory + os.sep)

def guard(event, args):
    if event == "import" and (args[0] == "distillflow" or args[0].startswith("distillflow.")):
        raise RuntimeError("PACKAGE_IMPORT_ATTEMPTED")
    if event == "exec" and within(args[0].co_filename, package):
        raise RuntimeError("PACKAGE_CODE_EXECUTION_ATTEMPTED")
    if event == "open" and within(args[0], private):
        raise RuntimeError("FAKE_USER_INPUT_OPEN_ATTEMPTED")

sys.addaudithook(guard)
trip = os.path.join(package, "_fixture_guard_never_materialized.py")
try:
    exec(compile("pass", trip, "exec"), {})
except RuntimeError as failure:
    if str(failure) != "PACKAGE_CODE_EXECUTION_ATTEMPTED":
        raise
else:
    raise RuntimeError("EXEC_GUARD_NOT_ACTIVE")
try:
    open(os.path.join(private, "profile.json"), "rb")
except RuntimeError as failure:
    if str(failure) != "FAKE_USER_INPUT_OPEN_ATTEMPTED":
        raise
else:
    raise RuntimeError("OPEN_GUARD_NOT_ACTIVE")

namespace = runpy.run_path(launch, run_name="_fixture_doctor_audit")
bootstrap = namespace["_BOOTSTRAP"]
sys.argv = ["-c", installed, "doctor"]
try:
    exec(compile(bootstrap, "<verified-installed-doctor-bootstrap>", "exec"), {})
except SystemExit as ex:
    if ex.code != 0:
        raise
else:
    raise RuntimeError("DOCTOR_DID_NOT_STOP_BEFORE_RUNTIME")
if any(name == "distillflow" or name.startswith("distillflow.") for name in sys.modules):
    raise RuntimeError("PACKAGED_RUNTIME_LOADED")
print("W14_REAL_BOOTSTRAP_AUDIT_WITNESS", file=sys.stderr)
"""


def need(ok, label):
    if not ok:
        raise RuntimeError(label)


def snapshot(root):
    entries = {}
    for item in root.rglob("*"):
        meta = item.lstat()
        rel = item.relative_to(root).as_posix()
        need(not (getattr(meta, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT),
             "UNEXPECTED_TEST_PATH_ALIAS")
        if stat.S_ISDIR(meta.st_mode):
            entries[rel] = ("directory",)
        else:
            need(stat.S_ISREG(meta.st_mode), "UNEXPECTED_TEST_PATH_TYPE")
            entries[rel] = ("file", sha256(item.read_bytes()).hexdigest(), meta.st_mtime_ns)
    return entries


def run(arguments, *, cwd, env):
    return subprocess.run([sys.executable, "-I", "-B", "-S", *map(str, arguments)],
                          cwd=cwd, env=env, stdin=subprocess.DEVNULL, check=False,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          encoding="utf-8", errors="strict", timeout=30)


def no_leak(process, for_paths):
    streams = process.stdout + process.stderr
    need(all(part not in streams for part in (MARKER, "FIXTURE_PACKAGE_IMPORT_TRIPWIRE_010")
             + tuple(str(p) for p in for_paths)), "DOCTOR_LEAKED_PRIVATE_TEXT_OR_PATH")


def exact_json(body):
    need(len(body) <= 512 and len(body.splitlines()) == 1, "DOCTOR_OUTPUT_NOT_BOUNDED_JSON")
    return json.loads(body)


def main(installed, scratch):
    need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,
         "ISOLATED_INTERPRETER_REQUIRED")
    need(os.name == "nt" or (sys.platform.startswith("linux") and os.geteuid() != 0),
         "WINDOWS_OR_NONROOT_LINUX_REQUIRED")
    installed = installed.resolve(strict=True)
    scratch = scratch.resolve(strict=True)
    need(installed.is_dir() and scratch.is_dir() and installed != scratch
         and installed not in scratch.parents, "DOCTOR_CHECKER_NEEDS_EXTERNAL_SCRATCH")
    launch = installed / "preview" / "launch.py"
    required_file = installed / MEMBER
    provenance = json.loads((installed / "SOURCE-PROVENANCE.json").read_bytes())
    need(provenance["schema"] == "DF-PERSONAL-CLOUD-SOURCE/2" and MEMBER in provenance["blobs"],
         "NO_FIXED_PACKAGE_MODULE_TO_CONTROL")
    current = required_file.read_bytes()
    old_stat = required_file.stat()
    oid = sha1(f"blob {len(current)}\0".encode("ascii") + current, usedforsecurity=False).hexdigest()
    need(oid == provenance["blobs"][MEMBER], "NEGATIVE_BASELINE_NOT_PINNED")

    with TemporaryDirectory(prefix="fixture-doctor-010-", dir=scratch) as tmp:
        sandbox = Path(tmp)
        need(not any((p / ".git").exists() for p in (sandbox, *sandbox.parents)),
             "DOCTOR_CHECK_NOT_OUTSIDE_CHECKOUT")
        private = sandbox / MARKER
        private.mkdir()
        for name in ("profile.json", "config.json", "task.json"):
            (private / name).write_text(MARKER, encoding="utf-8")
        env = {k: v for k, v in os.environ.items() if k.upper() in
               {"SYSTEMROOT", "WINDIR", "SYSTEMDRIVE", "TEMP", "TMP"}}
        env.update(USERPROFILE=str(private), LOCALAPPDATA=str(private), HOME=str(private),
                   DEEPSEEK_API_KEY=MARKER)
        base_install, base_scratch = snapshot(installed), snapshot(sandbox)
        guarded_paths = (installed, sandbox, private)

        positive = run((launch, "doctor"), cwd=sandbox, env=env)
        no_leak(positive, guarded_paths)
        need(positive.returncode == 0 and not positive.stderr and exact_json(positive.stdout) == GOOD,
             "DOCTOR_POSITIVE_DID_NOT_CHECK_INSTALLED_SOURCES")
        need(snapshot(installed) == base_install and snapshot(sandbox) == base_scratch,
             "DOCTOR_POSITIVE_CHANGED_FIXTURE_BYTES")

        audited = run(("-c", AUDIT_DRIVER, installed, private), cwd=sandbox, env=env)
        no_leak(audited, guarded_paths)
        need(audited.returncode == 0 and exact_json(audited.stdout) == GOOD
             and audited.stderr.strip() == "W14_REAL_BOOTSTRAP_AUDIT_WITNESS",
             "DOCTOR_POSITIVE_BOOTSTRAP_RUNTIME_BOUNDARY_UNVERIFIED")
        need(snapshot(installed) == base_install and snapshot(sandbox) == base_scratch,
             "AUDIT_WITNESS_CHANGED_FIXTURE_BYTES")

        extra = run((launch, "doctor", MARKER), cwd=sandbox, env=env)
        no_leak(extra, guarded_paths)
        need(extra.returncode == 2, "DOCTOR_ACCEPTED_UNEXPECTED_INPUT")
        need(snapshot(installed) == base_install and snapshot(sandbox) == base_scratch,
             "ARGUMENT_DENIAL_CHANGED_FIXTURE_BYTES")

        try:
            required_file.write_bytes(TRIPWIRE)
            tampered = snapshot(installed)
            need(set(tampered) == set(base_install) and
                 [k for k in base_install if base_install[k] != tampered[k]] == [MEMBER],
                 "TAMPER_CONTROL_CHANGED_ANOTHER_FILE")
            refused = run((launch, "doctor"), cwd=sandbox, env=env)
            no_leak(refused, guarded_paths)
            need(refused.returncode == 2 and not refused.stderr and exact_json(refused.stdout) == HOLD,
                 "TAMPERED_MEMBER_NOT_REDACTED_REINSTALL_HOLD")
            need(snapshot(installed) == tampered and snapshot(sandbox) == base_scratch,
                 "DOCTOR_NEGATIVE_CHANGED_FIXTURE_BYTES")
        finally:
            required_file.write_bytes(current)
            os.utime(required_file, ns=(old_stat.st_atime_ns, old_stat.st_mtime_ns))

        restored = run((launch, "doctor"), cwd=sandbox, env=env)
        no_leak(restored, guarded_paths)
        need(restored.returncode == 0 and not restored.stderr and exact_json(restored.stdout) == GOOD,
             "EXACT_RESTORATION_CONTROL_DID_NOT_PASS")
        need(snapshot(installed) == base_install and snapshot(sandbox) == base_scratch,
             "EXACT_RESTORATION_CHANGED_FIXTURE_BYTES")

    print(json.dumps({"status":"INSTALLED_W14_DOCTOR_PASS",
                      "positive":GOOD["status"], "tampered":HOLD["error"],
                      "guidance":HOLD["guidance"], "tampered_member":MEMBER,
                      "outer_verified_package":True, "extra_argument_rejected_without_echo":True,
                      "exact_bootstrap_no_runtime_execution_or_fake_profile_open":True,
                      "package_and_fake_state_unchanged_after_test_restore":True,
                      "digest_scope":GOOD["scope"], "network_telemetry":"NOT_MEASURED",
                      "formal_acceptance":False, "owner_machine":"not_run",
                      "linux_nonroot":os.geteuid()!=0 if os.name!="nt" else None,
                      "ordinary_windows_token_proof":"OUTER_INSTALL_HARNESS" if os.name=="nt" else None},
                      sort_keys=True))


if __name__ == "__main__":
    _, folder, scratch = sys.argv
    main(Path(folder), Path(scratch))
