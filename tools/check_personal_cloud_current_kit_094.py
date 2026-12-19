"""094 hosted-only standalone consumer; no checkout imports or product fixtures."""
import argparse
import base64
import csv
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
from zipfile import BadZipFile, ZIP_STORED, ZipFile


P = "1a109aea00d607fe49f98037220326a06335f579"
TREE = "9c86e9e84c5f6e67466c747527ad763dd0e902ec"
INNER = "5b63ebd68cd20c95fe83845276b34714cf708cb3878b21293568cc062757d35f"
INSTALLER = "68420946ac158e5dcdfd57722d19e49fb4d61e08fb89dd59e326d2de03627ba3"
LABEL = "distillflow-personal-cloud@0.79.0"
SIZE, COUNT, LIMIT = 1089403, 88, 1536 * 1024
NAMES = ("INSTALL.md", "bundle_installer.py", "distillflow-product.zip", "kit-manifest.json")
FLAGS = dict(execution_eligible=False, dispatch=False, release=False, formal_acceptance=False)
ROLES = ("baseline", "proposal", "policy")
DOMAIN = "DF-TASK-BOUND-INTEGER-REVIEW/1"
MARK = "W14_094_KIT_SELECTED_VERDICT_PASS"


class Hold(ValueError):
    pass


def need(value, code):
    if not value:
        raise Hold(code)


def progress(name):
    if os.name == "nt":
        print("DF094_PROGRESS_" + name, file=sys.stderr, flush=True)


def digest(raw):
    return sha256(raw).hexdigest()


def wire(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")


def exact(raw):
    def unique(pairs):
        out = dict(pairs)
        need(len(out) == len(pairs), "DUPLICATE_JSON_FIELD")
        return out
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique)


def write_new(path, raw):
    with path.open("xb") as stream:
        need(stream.write(raw) == len(raw), "CALLER_WRITE_SHORT")
    return path


def changed(pin):
    return ("1" if pin[0] == "0" else "0") + pin[1:]


def snapshot(root):
    result = {}
    for p in root.rglob("*"):
        sample = p.lstat()
        need(not p.is_symlink() and
             not getattr(sample, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400),
             "UNEXPECTED_LINK")
        mode = sample.st_mode
        need(stat.S_ISDIR(mode) or stat.S_ISREG(mode), "UNEXPECTED_FILE_TYPE")
        result[p.relative_to(root).as_posix()] = (
            mode, sample.st_dev, sample.st_ino, sample.st_mtime_ns,
            None if stat.S_ISDIR(mode) else digest(p.read_bytes())
        )
    return result


def outer(raw, pin, guide_pin, tool, stage, target):
    # Same 076 boundary: hash the verified bytes before constructing a ZIP,
    # constrain the four exact regular members, and stage only to fresh paths.
    need(0 < len(raw) <= LIMIT and digest(raw) == pin, "OUTER_PIN")
    need(not os.path.lexists(stage) and not os.path.lexists(target), "EXISTING_TARGET")
    with ZipFile(BytesIO(raw)) as z:
        rows = z.infolist()
        need(tuple(row.filename for row in rows) == NAMES
             and all(row.orig_filename == row.filename and row.create_system == 3
                     and row.external_attr >> 16 == 0o100644
                     and row.compress_type == ZIP_STORED and not row.flag_bits & 1
                     and 0 < row.file_size == row.compress_size < len(raw) for row in rows),
             "OUTER_MEMBERS")
        body = {name: z.read(name) for name in NAMES}
    need(digest(body[NAMES[0]]) == guide_pin and len(body[NAMES[0]]) <= 65536
         and digest(body[NAMES[1]]) == INSTALLER
         and len(body[NAMES[2]]) == SIZE and digest(body[NAMES[2]]) == INNER, "EMBEDDED_PINS")
    need(exact(body[NAMES[3]]) == {
        "schema": "DF-PERSONAL-CLOUD-INSTALL-KIT/1", "candidate_commit": P, "candidate_tree": TREE,
        "kit_source_commit": tool, "package_label": LABEL, "inner_sha256": INNER,
        "members": {name: {"bytes": len(body[name]), "sha256": digest(body[name])} for name in NAMES[:3]},
    }, "OUTER_MANIFEST")
    stage.mkdir(mode=0o700)
    for name in NAMES:
        write_new(stage / name, body[name])


def absent(paths):
    for probe in paths:
        need(probe.is_absolute(), "PROBE_NOT_ABSOLUTE")
        try:
            probe.lstat()
        except FileNotFoundError:
            continue
        raise Hold("PRODUCER_PATH_NOT_ABSENT")

def identity(args):
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes
        sid = args.expected_windows_sid
        need(sid and re.fullmatch(r"S-1-5-21-(?:[0-9]+-){3}[0-9]+", sid), "WINDOWS_EXPECTED_SID")
        env = {"SYSTEMROOT": os.environ["SYSTEMROOT"]}
        whoami = Path(env["SYSTEMROOT"]) / "System32" / "whoami.exe"
        def sids(flag):
            out = subprocess.run([str(whoami), flag, "/fo", "csv", "/nh"], cwd=args.workdir,
                                 env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=15)
            need(out.returncode == 0 and not out.stderr, "WINDOWS_WHOAMI")
            return {field.upper() for row in csv.reader(out.stdout.decode("ascii", errors="replace").splitlines())
                    for field in row if re.fullmatch(r"S-[0-9-]+", field, re.I)}
        groups = sids("/groups")
        need(sids("/user") == {sid} and "S-1-5-32-545" in groups and "S-1-5-32-544" not in groups
             and ctypes.windll.shell32.IsUserAnAdmin() == 0, "WINDOWS_NOT_ORDINARY_TOKEN")
        kernel = ctypes.windll.kernel32
        adv = ctypes.windll.advapi32
        # Explicit pointer-width signatures retain the Windows pseudo-handle on 64-bit Python.
        kernel.GetCurrentProcess.argtypes = ()
        kernel.GetCurrentProcess.restype = wintypes.HANDLE
        kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
        kernel.CloseHandle.restype = wintypes.BOOL
        adv.OpenProcessToken.argtypes = (wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE))
        adv.OpenProcessToken.restype = wintypes.BOOL
        adv.GetTokenInformation.argtypes = (wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID,
                                            wintypes.DWORD, ctypes.POINTER(wintypes.DWORD))
        adv.GetTokenInformation.restype = wintypes.BOOL
        token = wintypes.HANDLE()
        need(adv.OpenProcessToken(kernel.GetCurrentProcess(), 8, ctypes.byref(token)), "WINDOWS_TOKEN_OPEN")
        try:
            elevated, size = wintypes.DWORD(), wintypes.DWORD()
            need(adv.GetTokenInformation(token, 20, ctypes.byref(elevated), ctypes.sizeof(elevated),
                                         ctypes.byref(size)) and elevated.value == 0, "WINDOWS_ELEVATION")
        finally:
            kernel.CloseHandle(token)
        return "windows"
    need(sys.platform == "linux" and os.getuid() != 0 and os.geteuid() == os.getuid()
         and args.expected_windows_sid is None, "LINUX_NOT_NONROOT")
    return "linux"


def run(args):
    root, archive, python = args.workdir, args.kit, args.python
    need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode, "ISOLATED_PYTHON_REQUIRED")
    need(root.is_absolute() and root.resolve(strict=True) == root and root.is_dir()
         and not any(root.iterdir()), "EMPTY_ORDINARY_WORKDIR")
    need(archive.is_absolute() and archive.resolve(strict=True) == archive and archive.is_file()
         and root not in archive.parents and python.is_absolute() and python.is_file()
         and python.samefile(sys.executable), "STAGED_INPUT_OR_PYTHON")
    need(all(re.fullmatch("[0-9a-f]{64}", x) for x in (args.outer_sha256, args.guide_sha256))
         and re.fullmatch("[0-9a-f]{40}", args.kit_source_commit), "TRUST_PINS")
    anchors, probes = args.absent_anchor, args.absent_probe
    need(len(anchors) == len(set(anchors)) == len(probes) == len(set(probes)) == 2
         and all(p.is_absolute() and ".." not in p.parts for p in anchors + probes)
         and all(sum(anchor in probe.parents for probe in probes) == 1 for anchor in anchors)
         and anchors[0] not in anchors[1].parents and anchors[1] not in anchors[0].parents,
         "SOURCE_AND_PRODUCTION_ANCHORS_REQUIRED")
    consumer_paths = (root, archive, python.resolve(strict=True), Path(__file__).resolve(strict=True))
    need(all(path != anchor and anchor not in path.parents for anchor in anchors for path in consumer_paths),
         "CONSUMER_UNDER_PRODUCER_ANCHOR")
    progress("IDENTITY")
    platform = identity(args)
    absent(anchors + probes)
    with archive.open("rb") as stream:
        raw = stream.read(LIMIT + 1)
    stage, target = root / "verified-kit", root / "workspace"
    def unpack(pin):
        outer(raw, pin, args.guide_sha256, args.kit_source_commit, stage, target)
    try:
        unpack(changed(args.outer_sha256))
    except Hold as exc:
        need(str(exc) == "OUTER_PIN" and not any(root.iterdir()), "WRONG_OUTER_PIN_EFFECT")
    else:
        raise Hold("WRONG_OUTER_PIN_ACCEPTED")
    unpack(args.outer_sha256)

    # Read the exact guide as the same ordinary account, not a producer-side copy.
    guide = (stage / NAMES[0]).read_bytes()
    guide_text = guide.decode("utf-8")
    need(digest(guide) == args.guide_sha256 and all(term in guide_text for term in (
        "0.79.0", "doctor", "--retain-draft", "--binding-preview", "--bound-evaluate",
        "task-bound-verdict-readback", "stdout=subprocess.PIPE", '"xb"')), "VISIBLE_PINNED_GUIDE")

    cwd = root / "caller"
    cwd.mkdir(mode=0o700)
    env = {"SYSTEMROOT": os.environ["SYSTEMROOT"]} if platform == "windows" else {}
    installer_env = dict(env)
    if platform == "windows":
        installer_env.update({k: os.environ[k] for k in ("USERPROFILE", "HOMEDRIVE", "HOMEPATH")
                              if k in os.environ})

    def invoke(script, *words, install_env=False):
        return subprocess.run([str(python), "-I", "-B", "-S", str(script), *map(str, words)], cwd=cwd,
                              env=installer_env if install_env else env, stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=35, check=False)

    def checked(proc, code, phase):
        need(proc.returncode == code and not proc.stderr and len(proc.stdout.splitlines()) == 1
             and proc.stdout.endswith(b"\n"), phase + "_EXIT_OR_WIRE")
        return exact(proc.stdout)

    def capture(proc, code, path, phase):
        row = checked(proc, code, phase)
        write_new(path, proc.stdout)
        saved = path.read_bytes()
        need(saved == proc.stdout and digest(saved) == digest(proc.stdout), phase + "_CAPTURE")
        return row, digest(proc.stdout)

    installer, bundle = stage / NAMES[1], stage / NAMES[2]
    def installer_run(*words):
        return checked(invoke(installer, *words, install_env=True), 0, "INSTALLER")
    progress("INSTALL")
    verify = installer_run("verify", bundle, "--sha256", INNER)
    package = verify["package"]
    need(verify["status"] == "VERIFIED_NOT_INSTALLED" and package["id"] + "@" + package["version"] == LABEL
         and len(package["files"]) == COUNT and not target.exists(), "VERIFY_BEFORE_INSTALL")
    target.mkdir(mode=0o700)
    need(installer_run("init-workspace", target) == {"status": "WORKSPACE_READY"}, "WORKSPACE_INIT")
    receipt = installer_run("install", bundle, "--sha256", INNER, "--workspace", target)
    installed = target / LABEL
    need(receipt["status"] == "FILES_INSTALLED_NOT_EXECUTED" and receipt["sha256"] == INNER
         and receipt["workspace_relative_path"] == LABEL and receipt["package"] == package
         and exact((installed / "bundle-manifest.json").read_bytes()) == receipt, "SAME_INSTALL_RECEIPT")
    source = exact((installed / "SOURCE-PROVENANCE.json").read_bytes())
    need(source["candidate_commit"] == P and source["candidate_tree"] == TREE, "SAME_INSTALL_SOURCE")
    launch = installed / "preview" / "launch.py"
    frozen = snapshot(installed)
    try:
        unpack(args.outer_sha256)
    except Hold as exc:
        need(str(exc) == "EXISTING_TARGET" and snapshot(installed) == frozen, "EXISTING_INSTALL_CHANGED")
    else:
        raise Hold("EXISTING_INSTALL_OVERWRITE_ALLOWED")

    def product(*words):
        return invoke(launch, *words)
    progress("DOCTOR")
    doctor = {"status": "INSTALLED_SOURCE_CONSISTENT", "scope": "INSTALLED_SOURCE_RECORD_ONLY"}
    need(checked(product("doctor"), 0, "DOCTOR") == doctor, "DOCTOR_SCOPE")

    originals, moved, saved = (cwd / name for name in ("originals", "moved", "saved"))
    for folder in (originals, moved, saved):
        folder.mkdir(mode=0o700)
    task_raw = b"Goal: Compare synthetic canal lock heights.\nRequirement: Keep the upstream reading first.\n"
    task = write_new(originals / "task.txt", task_raw)
    baseline = write_new(originals / "baseline.txt", b"def level(n):\n    return n - 7\n")
    proposal = write_new(originals / "proposal.json", wire({"before": "n - 7", "after": "n + 6"}))
    capsule_path = saved / "current.capsule"
    progress("DRAFT")
    cap, cap_pin = capture(product("task-intent-prepare", "--file", task,
                                   "--sha256", digest(task_raw), "--retain-draft"), 0, capsule_path, "DRAFT")
    need(cap == dict(schema="DF-LOCAL-DRAFT/1", source_b64=base64.b64encode(task_raw).decode("ascii"),
                     source_sha256=digest(task_raw), prepared_sha256=cap["prepared_sha256"])
         and re.fullmatch("[0-9a-f]{64}", cap["prepared_sha256"]), "CURRENT_NATIVE_DRAFT")
    task.rename(moved / task.name)
    need(not task.exists() and (moved / task.name).read_bytes() == task_raw, "TASK_MOVED_BEFORE_VERIFY")

    def observation(actual, expected):
        return dict(actual=actual, status="matched" if actual == expected else "mismatch")

    progress("EVALUATE")
    verdicts = {}
    for name, code, expected in (("match", 0, 4), ("mismatch", 3, 5)):
        rule = dict(schema="DF-INTEGER-REVIEW/1", target="level", signature=["n"],
                    cases=[dict(inputs=[3], expected=9), dict(inputs=[-2], expected=expected)])
        policy = write_new(originals / (name + "-policy.json"), wire(rule))
        roles = dict(zip(ROLES, (baseline, proposal, policy)))
        pins = {role: digest(path.read_bytes()) for role, path in roles.items()}
        common = ["--draft-capsule", capsule_path, "--draft-capsule-sha256", cap_pin,
                  *[item for role in ROLES for item in ("--" + role + "-sha256", pins[role])]]
        role_args = [item for role in ROLES for item in ("--" + role, roles[role])]
        preview = checked(product("integer-data-review", "--binding-preview", *common), 0, "BINDING_PREVIEW")
        binding = preview["binding"]
        bound_pin = preview["binding_sha256"]
        need(preview == dict(FLAGS, status="BINDING_PREVIEW", binding=binding, binding_sha256=bound_pin)
             and binding == dict(domain=DOMAIN, task_source_sha256=digest(task_raw),
                                 task_request_sha256=binding["task_request_sha256"],
                                 verification_roles=[[role, pins[role]] for role in ROLES])
             and re.fullmatch("[0-9a-f]{64}", binding["task_request_sha256"])
             and bound_pin == digest(wire(binding)), "ACTUAL_ROLE_BINDING")
        output = saved / (name + "-current.json")
        if name == "match":
            # Exit 2 is not the mismatch verdict. A refused process creates no result.
            denied = product("integer-data-review", "--bound-evaluate", *common,
                             "--expected-binding-sha256", changed(bound_pin), *role_args)
            need(checked(denied, 2, "EVALUATION_REFUSAL") ==
                 dict(FLAGS, status="HOLD", reason="TASK_BOUND_INTEGER_REVIEW_UNAVAILABLE")
                 and not output.exists(), "EVALUATION_REFUSAL_NO_FILE")
        before = snapshot(cwd)
        proc = product("integer-data-review", "--bound-evaluate", *common,
                       "--expected-binding-sha256", bound_pin, *role_args)
        need(snapshot(cwd) == before, "EVALUATION_NO_CALLER_MUTATION_BEFORE_CAPTURE")
        row, retained_pin = capture(proc, code, output, "CURRENT_EVALUATION")
        need(row["status"] == ("CANDIDATE_MATCHED" if code == 0 else "CANDIDATE_MISMATCH")
             and row["binding"] == binding and row["binding_sha256"] == bound_pin
             and all(row[key] is False for key in FLAGS)
             and row["cases"] == [
                 dict(number=1, expected=9, baseline=observation(-4, 9), candidate=observation(9, 9)),
                 dict(number=2, expected=expected, baseline=observation(-9, expected),
                      candidate=observation(4, expected)),
             ], "ORDERED_ACTUAL_VERDICT")
        verdicts[name] = output, code, proc.stdout, retained_pin, bound_pin

    for path in list(originals.iterdir()):
        path.rename(moved / path.name)
        need(not path.exists(), "ROLE_MATERIAL_MOVED")
    need(not any(originals.iterdir()) and len(list(moved.iterdir())) == 5, "ORIGINALS_ABSENT")
    # Remove the draft from its original path too. Reader receives only result path and pin.
    capsule_path.rename(moved / capsule_path.name)
    need(not capsule_path.exists(), "CAPSULE_MOVED_BEFORE_READBACK")
    progress("READBACK")
    before_readback = snapshot(cwd)
    for path, code, raw_verdict, retained_pin, _ in verdicts.values():
        words = ("task-bound-verdict-readback", "--file", path, "--expected-sha256")
        received = product(*words, retained_pin)
        need(received.returncode == code and not received.stderr and received.stdout == raw_verdict
             and digest(received.stdout) == retained_pin, "NEW_PROCESS_EXACT_CURRENT_RESULT")
        denied = product(*words, changed(retained_pin))
        need(denied.returncode == 2 and raw_verdict not in denied.stdout and raw_verdict not in denied.stderr,
             "READBACK_WRONG_PIN")
        if denied.stdout:
            refusal = exact(denied.stdout)
            need(refusal.get("status") == "HOLD" and "cases" not in refusal and "binding" not in refusal,
                 "NONREVEALING_WRONG_PIN")
    need(snapshot(cwd) == before_readback and snapshot(installed) == frozen
         and checked(product("doctor"), 0, "DOCTOR_AFTER") == doctor
         and snapshot(installed) == frozen, "INSTALLED_AND_CALLER_FILES_UNCHANGED_BY_READBACK")
    absent(anchors + probes)
    need(verdicts["match"][3] != verdicts["mismatch"][3], "DISTINCT_ACTUAL_VERDICTS")
    return dict(FLAGS, status=MARK, platform=platform, candidate_commit=P, kit_source_commit=args.kit_source_commit,
                outer_sha256=args.outer_sha256, outer_bytes=len(raw), inner_sha256=INNER,
                installer_sha256=INSTALLER, guide_sha256=args.guide_sha256, draft_sha256=cap_pin,
                match_sha256=verdicts["match"][3], mismatch_sha256=verdicts["mismatch"][3],
                match_binding_sha256=verdicts["match"][4], mismatch_binding_sha256=verdicts["mismatch"][4],
                match_exit=0, mismatch_exit=3, wrong_pin_exit=2, wrong_pin_refusals=2,
                originals_moved=True, same_install=True, exact_current_bytes=True, staged_guide_read=True,
                absent_probes=len(probes), absent_anchors=len(anchors), denied_probes=0,
                observed_files_unchanged_by_readback=True, os_wide_telemetry=False,
                source_authenticity_attested=False)


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    for key in ("kit", "python", "workdir"):
        parser.add_argument("--" + key, type=Path, required=True)
    for key in ("outer-sha256", "guide-sha256", "kit-source-commit"):
        parser.add_argument("--" + key, required=True)
    for key in ("absent-anchor", "absent-probe"):
        parser.add_argument("--" + key, action="append", type=Path, default=[])
    parser.add_argument("--expected-windows-sid")
    progress("MAIN")
    args = parser.parse_args()
    try:
        summary = run(args)
    except Hold as exc:
        print("W14_094_KIT_SELECTED_VERDICT_HOLD:" + str(exc), file=sys.stderr)
        return 2
    except (OSError, ValueError, KeyError, BadZipFile, subprocess.SubprocessError) as exc:
        # No paths, raw task bytes, raw stdout, credentials, or process command lines.
        print("W14_094_KIT_SELECTED_VERDICT_HOLD:" + "CONSUMER_INPUT_OR_PROCESS", file=sys.stderr)
        return 2
    progress("REPORT")
    print(MARK + " " + wire(summary).decode("ascii"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
