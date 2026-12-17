"""Independent hosted installed witness for the fixed 048 public suspension."""
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from contextlib import closing
import csv
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
from time import monotonic

SOURCE = "fixture.sqlite"
COPY = "recovered.sqlite"
CONFIRM = r"CONFIRM RESTRICTED_RECOVERY [0-9a-f]{64}"
DIGEST = r"[0-9a-f]{64}"
TASK_ORIGINAL = "Goal: Continue the synthetic handoff.\n"
ENV = {key: value for key, value in os.environ.items()
       if key.upper() in {"SYSTEMROOT", "WINDIR", "SYSTEMDRIVE", "TEMP", "TMP", "USERPROFILE", "LOCALAPPDATA"}}
PROBE = r'''
from pathlib import Path
import sys
root, target = map(Path, sys.argv[1:])
sys.path.insert(0, str(root))
from distillflow import state
sys.path.pop(0)
assert Path(state.__file__).resolve() == root / "distillflow" / "state.py"
assert target.is_file()
for restricted, reason in ((True, "restricted_binding_mismatch"), (False, "writer_fenced_or_restricted")):
    try:
        store = state.State(target, state.FixtureAuthority(), restricted=restricted)
    except state.StateError as failure:
        assert failure.args == (reason,)
    else:
        store.close()
        raise AssertionError("fresh fixture authority unexpectedly succeeded")
print("FRESH_READ_AND_WRITER_DENIED")
'''


def need(ok, reason):
    if not ok:
        raise RuntimeError("RECOVERY_048_" + reason)


def output_json(raw, label):
    try:
        return json.loads(raw)
    except (TypeError, ValueError, UnicodeError):
        raise RuntimeError("RECOVERY_048_" + label + "_OUTPUT") from None


def digest(raw):
    return sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode("utf-8")


def local_tool(args, cwd):
    tool = Path(os.environ["SystemRoot"]) / "System32" / args[0]
    result = subprocess.run([str(tool), *args[1:]], cwd=cwd, stdin=subprocess.DEVNULL,
                            capture_output=True, timeout=15, check=False)
    need(result.returncode == 0, "PRIVATE_DIRECTORY_SETUP")
    return result.stdout


def private(path):
    path.mkdir(mode=0o700)
    if os.name == "nt":
        raw = local_tool(["whoami.exe", "/user", "/fo", "CSV", "/nh"], path.parent)
        row = list(csv.reader(raw.decode("oem").strip().splitlines()))
        need(len(row) == 1 and len(row[0]) == 2 and
             re.fullmatch(r"S-1-5-21(?:-[0-9]+){4}", row[0][1]), "ORDINARY_SID")
        local_tool(["icacls.exe", str(path), "/grant:r", "*" + row[0][1] + ":(OI)(CI)F",
                    "*S-1-5-18:(OI)(CI)F", "*S-1-5-32-544:(OI)(CI)F"], path.parent)
        local_tool(["icacls.exe", str(path), "/inheritance:r"], path.parent)
    else:
        need(os.geteuid() != 0 and path.stat().st_uid == os.geteuid()
             and path.stat().st_mode & 0o777 == 0o700, "LINUX_PRIVATE_NONROOT")
    need(not list(path.iterdir()), "SETUP_NOT_EMPTY")


def files(path):
    return {x.name: x.read_bytes() for x in path.iterdir() if x.is_file()}


def sqlite_read(path, task, original, expected_sha):
    # Independent read-only examination of these known synthetic witness DBs;
    # raw store inspection does not grant product access or imply encryption.
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        projects = db.execute("SELECT id FROM project").fetchall()
        artifacts = db.execute("SELECT project,id,digest,bytes FROM artifact").fetchall()
        records = db.execute("SELECT project,category,id,body FROM record").fetchall()
        commands = db.execute("SELECT count(*) FROM command").fetchone()[0]
        accum = [db.execute("SELECT count(*) FROM " + name).fetchone()[0]
                 for name in ("ledger", "w04_state", "w04_journal")]
        need(len(projects) == len(artifacts) == len(records) == 1 and commands == 2 and
             accum == [0, 0, 0], "DATABASE_FIXED_CLOSED_ENVELOPE")
        project = projects[0][0]
        rec = records[0]
        stage = output_json(rec[3], "FIXED_STAGE")
        need(artifacts[0][0] == rec[0] == project and artifacts[0][2] == digest(original)
             and bytes(artifacts[0][3]) == original and rec[1] == "history"
             and rec[2] == "w09-fixture:" + task + ":stage" and stage["project_id"] == project
             and stage["task_id"] == task and stage["source_artifact"] == artifacts[0][1]
             and stage["source_sha256"] == digest(original) and
             digest(canonical(stage)) == expected_sha, "DATABASE_SOURCE_AND_STAGE_BINDING")
        return project, rec[2]


def positive_fields(row):
    need(type(row) is dict and all(row.get(k) is False for k in
                                   ("dispatch", "release", "execution_eligible"))
         and row.get("source_role") == SOURCE and row.get("recovery_role") == COPY
         and row.get("task_original") == TASK_ORIGINAL and
         re.fullmatch(r"fixture-[a-z0-9][a-z0-9-]{0,48}", row.get("task", ""))
         and all(re.fullmatch(DIGEST, row.get(k, "")) for k in
                 ("backup_sha256", "stage_sha256")), "PUBLIC_PROJECTION")
    need(not ({"principal", "principal_id", "writer", "authority", "package",
               "history", "backup", "credentials"} & row.keys()), "PUBLIC_DISCLOSURE")


def execute(launch, cwd, area, label, old=None):
    command = [sys.executable, "-I", "-B", "-S", str(launch),
               "handoff-restore-preview", "--workdir", str(area)]
    original_argument_dir = files(cwd)
    with subprocess.Popen(command, cwd=cwd, env=ENV, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE) as child:
        with ThreadPoolExecutor(1) as pool:
            try:
                first = output_json(pool.submit(child.stdout.readline).result(timeout=20), "FIRST_LINE")
                if first.get("status") != "CONFIRM":
                    stage = first.get("reason")
                    if stage not in {"TARGET_DIRECTORY_SELECTION", "TARGET_DIRECTORY_RECHECK",
                                     "LOCAL_STAGING", "SOURCE_SETUP", "FIXED_CHECKPOINT",
                                     "SOURCE_IDENTITY", "RESTRICTED_PREVIEW", "CONFIRM_DISPLAY",
                                     "RECOVERY_UNAVAILABLE"}:
                        stage = "UNCLASSIFIED"
                    need(False, "PROMPT_" + label + "_" + stage)
                positive_fields(first)
                need(not any(str(p).encode() in canonical(first) for p in (area, cwd, launch.parent)),
                     "PROMPT_ABSOLUTE_PATH_NOT_EXPOSED")
                challenge = first.get("confirm", "")
                need(re.fullmatch(CONFIRM, challenge) and first.get("timeout_seconds") == 30
                     and (area / SOURCE).is_file() and not (area / COPY).exists(),
                     "NO_RECOVERY_BEFORE_CONFIRMATION_" + label)
                old_snapshot = (area / SOURCE).read_bytes()
                progress = sqlite_read(area / SOURCE, first["task"],
                                       first["task_original"].encode("utf-8"), first["stage_sha256"])
                need({x.name for x in area.iterdir()} == {SOURCE}, "SOURCE_CLOSED_AND_NO_COPY")
                choice = {
                    "VALID": challenge, "COLLISION": challenge, "WRONG": "CONFIRM WRONG",
                    "CANCEL": "CANCEL", "EOF": None, "STALE": old, "EXPIRED": None
                }[label]
                if label == "STALE":
                    need(challenge != old, "FRESH_CHALLENGE_DISTINCT")
                if label == "COLLISION":
                    (area / COPY).write_bytes(b"ordinary synthetic neighbour must not be overwritten")
                if label == "EXPIRED":
                    waiting_at = monotonic()
                    pending = pool.submit(child.stdout.readline)
                    out = pending.result(timeout=42)
                    need(monotonic() - waiting_at >= 26, "REAL_CONFIRMATION_EXPIRY")
                    last, err = child.communicate(timeout=7)
                    need(not last, "EXPIRED_TRAILING_OUTPUT")
                else:
                    out, err = child.communicate(None if choice is None else
                                                 (choice + "\n").encode("ascii"), timeout=20)
                row = output_json(out, "TERMINAL_" + label)
                need(not err and len(out.splitlines()) == 1, "TERMINAL_SHAPE_" + label)
                need(not any(str(p).encode() in out for p in (area, cwd, launch.parent)),
                     "ABSOLUTE_PATH_NOT_EXPOSED")
                if label == "VALID":
                    need(child.returncode == 0 and row.get("status") == "RECOVERED_SNAPSHOT"
                         and row.get("snapshot_status") == "SUSPENDED_HISTORY_ONLY", "RECOVER_READBACK")
                    positive_fields(row)
                    need(all(row[k] == first[k] for k in ("task", "task_original", "backup_sha256",
                                                        "stage_sha256")), "PROMPT_AND_RESULT_IDENTITY")
                    copy = area / COPY
                    need(copy.is_file() and not os.path.samefile(copy, area / SOURCE)
                         and sqlite_read(copy, row["task"], TASK_ORIGINAL.encode(),
                                         row["stage_sha256"]) == progress,
                         "ACTUAL_DISTINCT_SQLITE_SNAPSHOT")
                    state_before_probe = files(area)
                    probe = subprocess.run([sys.executable, "-I", "-B", "-S", "-c", PROBE,
                                            str(launch.parent.parent), str(copy)],
                                           cwd=cwd, env=ENV, stdin=subprocess.DEVNULL,
                                           capture_output=True, timeout=12)
                    need(probe.returncode == 0 and probe.stdout.strip() == b"FRESH_READ_AND_WRITER_DENIED"
                         and not probe.stderr and files(area) == state_before_probe,
                         "FRESH_PROCESS_NO_READ_OR_WRITER")
                else:
                    need(child.returncode == 2 and row.get("status") == "HOLD", "EXPECTED_HOLD_" + label)
                    if label == "COLLISION":
                        need((area / COPY).read_bytes() == b"ordinary synthetic neighbour must not be overwritten",
                             "NO_OVERWRITE_COLLISION")
                    else:
                        need(not (area / COPY).exists(), "NO_RECOVERY_ON_" + label)
                expected_leaves = {SOURCE, COPY} if label in {"VALID", "COLLISION"} else {SOURCE}
                need(files(cwd) == original_argument_dir and {x.name for x in area.iterdir()} == expected_leaves
                     and (area / SOURCE).read_bytes() == old_snapshot, "UNCHANGED_FIXED_SCOPE_" + label)
                return challenge
            finally:
                if child.poll() is None:
                    child.kill()
                    child.wait(timeout=5)


def verify(installed, scratch):
    scratch.mkdir(mode=0o700)
    cwd = scratch / "caller"
    cwd.mkdir(mode=0o700)
    (cwd / "neighbour.txt").write_bytes(b"untouched witness-owned neighbour")
    launch = installed / "preview/launch.py"
    for label in ("VALID", "WRONG", "CANCEL", "EOF", "STALE", "COLLISION", "EXPIRED"):
        area = scratch / label.lower()
        private(area)
        token = execute(launch, cwd, area, label, old=original_challenge if label == "STALE" else None)
        if label == "VALID":
            original_challenge = token
    invalid = scratch / "invalid_nonempty"
    private(invalid)
    (invalid / "neighbour.txt").write_bytes(b"only the witness's synthetic sentinel")
    for name, args in (
        ("RELATIVE", ["--workdir", "invalid_nonempty"]),
        ("NONEMPTY", ["--workdir", str(invalid)]),
        ("DUPLICATE", ["--workdir", str(invalid), "--workdir", str(invalid)])):
        before = files(invalid), files(cwd)
        check = subprocess.run([sys.executable, "-I", "-B", "-S", str(launch),
                                "handoff-restore-preview", *args],
                               cwd=cwd, env=ENV, stdin=subprocess.DEVNULL,
                               timeout=12, capture_output=True)
        need(check.returncode == 2 and (files(invalid), files(cwd)) == before and
             str(invalid).encode() not in check.stdout + check.stderr, "INVALID_" + name)
    return {"status": "INSTALLED_RESTRICTED_SUSPENSION_RECOVERY_PASS_048",
            "actual_distinct_sqlite": True, "no_overwrite": True,
            "fixed_source_and_suspended_stage_match_both_databases": True,
            "fresh_process_without_live_authority_read_and_writer_denied": True,
            "source_neighbour_and_caller_unchanged_in_observed_scope": True,
            "negatives": ["wrong", "cancel", "eof", "stale", "occupied_copy", "expiry",
                          "relative", "nonempty", "duplicate"],
            "cross_process_live_authority": False, "os_wide_telemetry": False,
            "synthetic_only": True, "dispatch": False, "release": False, "formal_acceptance": False}


if __name__ == "__main__":
    need(len(sys.argv) == 3 and sys.flags.isolated and sys.flags.no_site and
         sys.dont_write_bytecode, "INVOCATION")
    try:
        print(json.dumps(verify(Path(sys.argv[1]).resolve(strict=True),
                                Path(sys.argv[2]).resolve()), sort_keys=True))
    except (TimeoutError, subprocess.TimeoutExpired):
        raise RuntimeError("RECOVERY_048_WITNESS_WAIT_EXPIRED") from None
