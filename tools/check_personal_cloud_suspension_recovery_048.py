"""Independent hosted installed witness for the fixed 048 public suspension."""
from base64 import b64decode, b64encode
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
                return challenge, out
            finally:
                if child.poll() is None:
                    child.kill()
                    child.wait(timeout=5)



RESTAGE_OK = "INSTALLED_PAUSED_WORK_RESTAGE_PASS_050"
RESTAGE_CHALLENGE = r"CONFIRM RESTAGE PAUSED_WORK [0-9a-f]{64}"


def restage_need(ok, reason):
    if not ok:
        raise RuntimeError("RESTAGE_050_" + reason)


def restage_snapshot(raw, old):
    # Check the actual native terminal line, including the ending in the pin.
    expected = json.dumps(old, sort_keys=True, allow_nan=False).encode("ascii")
    restage_need(raw in (expected + b"\n", expected + b"\r\n") and
                 old["status"] == "RECOVERED_SNAPSHOT", "ACTUAL_048_LINE")


def restage_db(path, row, original):
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        projects = db.execute("SELECT id FROM project").fetchall()
        artifacts = db.execute("SELECT project,id,digest,bytes FROM artifact").fetchall()
        records = db.execute("SELECT project,category,id,body FROM record").fetchall()
        lineage = db.execute("SELECT lineage FROM instance").fetchall()
        counts = [db.execute("SELECT count(*) FROM " + table).fetchone()[0]
                  for table in ("command", "ledger", "w04_state", "w04_journal")]
        fresh = row["task"].removeprefix("fixture-restaged-")
        project, owner = "fixture-restage-project-" + fresh, "fixture-restage-owner-" + fresh
        principals = db.execute("SELECT DISTINCT principal FROM command").fetchall()
        stage_id = "w09-fixture:" + row["task"] + ":stage"
        restage_need(projects == [(project,)] and principals == [(owner,)] and
                     counts == [2, 0, 0, 0] and len(lineage) == len(records) == 1 and
                     artifacts == [(project, "fixture-restaged-original", digest(original), original)]
                     and records[0][:3] == (project, "history", stage_id), "NEW_EXACT_STORE")
        stage = output_json(records[0][3], "RESTAGED_STAGE")
        restage_need(stage["project_id"] == project and stage["task_id"] == row["task"]
                     and stage["source_artifact"] == "fixture-restaged-original"
                     and stage["source_sha256"] == digest(original)
                     and digest(canonical(stage)) == row["stage_sha256"], "NEW_STAGE_BINDING")
        return lineage[0][0]


CONTINUE_OK = "INSTALLED_PAUSED_CONTEXT_CONTINUATION_PASS_055"


def verify_continuation(installed, cwd, scratch, archive, producer_area, raw):
    # The caller has reaped the installed 050 producer and independently verified its DB.
    line = output_json(raw, "ACTUAL_050_TERMINAL")
    end = b"\r\n" if raw.endswith(b"\r\n") else b"\n"
    restage_need(raw.endswith(end) and len(raw.splitlines()) == 1
                 and line["status"] == "RESTAGED_PAUSED", "055_GENUINE_LINE")
    retired = scratch / "retired-050-database"
    project = producer_area / "restaged-task"
    before_db = files(project)
    project.rename(retired)
    restage_need(not project.exists() and not (producer_area / "restaged-task" / SOURCE).exists()
                 and files(retired) == before_db, "055_RETIRED_DATABASE")
    area = scratch / "continue-055-inbox"
    private(area)
    selected = area / "retained-terminal.json"
    selected.write_bytes(raw)
    before_archive, before_caller = files(archive), files(cwd)
    launch = installed / "preview/launch.py"

    def call(*opts):
        return subprocess.run([sys.executable, "-I", "-B", "-S", str(launch),
                               "handoff-continue-prepare", *opts],
                              cwd=cwd, env=ENV, stdin=subprocess.DEVNULL,
                              capture_output=True, timeout=15)

    def verify_unsent(result, pin):
        restage_need(result.returncode == 0 and not result.stderr and
                     len(result.stdout.splitlines()) == 1, "055_UNSENT_EXIT")
        row = output_json(result.stdout, "055_UNSENT")
        restage_need(set(row) == {"status", "origin", "dispatch", "release", "execution_eligible",
                                 "formal_acceptance", "historical", "selected_sha256", "instruction_request"}
                     and row["status"] == "UNSENT" and row["origin"] == "UNVERIFIED"
                     and row["selected_sha256"] == pin
                     and all(row[k] is False for k in ("dispatch", "release", "execution_eligible",
                                                      "formal_acceptance"))
                     and row["historical"] == {"state": "PAUSED_DECLARED", "current_state": "UNVERIFIED",
                                               "pending": "UNKNOWN"}, "055_TRUTHFUL_STATUS")
        packet = row["instruction_request"]
        restage_need(set(packet) == {"original_b64", "sha256", "source_sha256"}, "055_REQUEST_FIELDS")
        try:
            payload = b64decode(packet["original_b64"], validate=True)
        except (TypeError, ValueError):
            raise RuntimeError("RESTAGE_050_055_REQUEST_BASE64") from None
        actual = output_json(payload, "055_W06")
        goal = "Continue the synthetic handoff."
        restage_need(set(actual) == {"schema_version", "task_id", "source_sha256", "records",
                                    "protected_spans", "ambiguities"}
                     and actual["task_id"] == "public-paused-handoff"
                     and payload == canonical(actual) and packet["sha256"] == digest(payload)
                     and packet["source_sha256"] == actual["source_sha256"] == digest(TASK_ORIGINAL.encode())
                     and actual["records"] == [{"role": "goal", "text": goal,
                                                "ranges": [[6, 6 + len(goal)]]}]
                     and actual["schema_version"] == "1" and actual["ambiguities"] == []
                     and actual["protected_spans"] == [{"kind": "goal", "start": 6, "end": 6 + len(goal),
                                                        "sha256": digest(goal.encode()),
                                                        "bytes_b64": b64encode(goal.encode()).decode("ascii")}],
                     "055_W06_GOAL_ONLY")
        for forbidden in (str(selected), str(retired), line["snapshot_sha256"], line["stage_sha256"],
                          line["task"], line["state_role"]):
            restage_need(forbidden.encode() not in result.stdout + payload, "055_NO_OLD_METADATA")

    pin = digest(raw)
    valid_args = ("--file", str(selected), "--sha256", pin)
    verify_unsent(call(*valid_args), pin)
    # A shaped forgery is not distinguishable by a caller-supplied digest.
    def encode(changes):
        return json.dumps({**line, **changes}, sort_keys=True, allow_nan=False).encode("ascii") + end

    lookalike = encode({"task": "fixture-restaged-" + "b" * 32, "stage_sha256": "c" * 64})
    forged = area / "shape-only.json"
    forged.write_bytes(lookalike)
    verify_unsent(call("--file", str(forged), "--sha256", digest(lookalike)), digest(lookalike))

    def reject(label, *opts):
        result = call(*opts)
        row = output_json(result.stdout, "055_" + label)
        restage_need(result.returncode == 2 and not result.stderr and len(result.stdout.splitlines()) == 1
                     and row.get("status") == "HOLD" and "instruction_request" not in row
                     and not any(item in result.stdout for item in
                                 (TASK_ORIGINAL.strip().encode(), line["task"].encode(), str(area).encode())),
                     "055_DENIAL_" + label)

    negative = []
    for name, data in (
        ("WRONG_GOAL", encode({"task_original": "Goal: Different public task.\n"})),
        ("UNRESOLVED", encode({"status": "UNKNOWN"})),
        ("COMPLETED", encode({"status": "COMPLETE"})),
        ("DISPATCH", encode({"dispatch": True})),
        ("WRONG_TYPE", encode({"release": 0})),
        ("EXTRA_PERMISSION", encode({"authority": "fixture"})),
        ("TRUNCATED", raw[:-len(end) - 1] + end),
        ("DUPLICATE_KEY", raw.replace(b"{", b'{"dispatch": false, ', 1)),
        ("TRANSCRIPT", b'{"status":"CONFIRM"}\n' + raw),
        ("OVERSIZE", b" " * 65537 + end),
    ):
        fixture = area / (name + ".json")
        fixture.write_bytes(data)
        reject(name, "--file", str(fixture), "--sha256", digest(data))
        restage_need(fixture.read_bytes() == data, "055_NEGATIVE_UNCHANGED")
        negative.append(name)
    linked = area / "hard-link.json"
    os.link(selected, linked)
    for name, opts in (
        ("HARDLINK", ("--file", str(linked), "--sha256", pin)),
        ("WRONG_PIN", ("--file", str(selected), "--sha256", "0" * 64)),
        ("RELATIVE", ("--file", selected.name, "--sha256", pin)),
        ("DIRECTORY", ("--file", str(area), "--sha256", pin)),
        ("MISSING", ("--file", str(area / "missing.json"), "--sha256", pin)),
        ("MISSING_FILE_OPTION", ("--sha256", pin)),
        ("MISSING_PIN_OPTION", ("--file", str(selected))),
        ("DUPLICATE_FILE_OPTION", (*valid_args, "--file", str(selected))),
        ("DUPLICATE_PIN_OPTION", (*valid_args, "--sha256", pin)),
    ):
        reject(name, *opts)
        negative.append(name)
    linked.unlink()
    restage_need(selected.read_bytes() == raw and forged.read_bytes() == lookalike
                 and files(archive) == before_archive and files(retired) == before_db
                 and not project.exists() and not list(producer_area.iterdir())
                 and files(cwd) == before_caller, "055_OBSERVED_SCOPE_UNCHANGED")
    return dict(status=CONTINUE_OK, genuine_050_terminal_bytes=True, producer_exited=True,
                fresh_installed_child_file_and_pin_only=True, old_database_path_removed=True,
                observed_database_and_caller_unchanged=True, w06_goal_records=1, w06_constraints=0,
                unverified_lookalike_stays_unverified=True, negative_cases=negative,
                historical_current_state="UNVERIFIED", historical_pending="UNKNOWN",
                authority_restored=False, dispatch=False, release=False, formal_acceptance=False,
                os_wide_telemetry=False)


def verify_restage(installed, cwd, scratch, archive, raw, *, continue_055=False):
    launch = installed / "preview/launch.py"
    old = output_json(raw, "ACTUAL_048_TERMINAL")
    restage_snapshot(raw, old)
    # A separate external observer fixes the digest of captured pipe bytes.
    input_pin = digest(raw)
    old_lineages = []
    for leaf in (SOURCE, COPY):
        with closing(sqlite3.connect((archive / leaf).as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
            old_lineages.append(db.execute("SELECT lineage FROM instance").fetchone()[0])
    old_before = files(archive)
    old_path = scratch / "valid"
    restage_need(not old_path.exists(), "OLD_PATH_UNAVAILABLE")
    inbox = scratch / "restage-input"
    private(inbox)
    selected = inbox / "selected.json"
    selected.write_bytes(raw)
    baseline_caller = files(cwd)
    old_confirm = None
    target_replacement = "not_tested"
    negatives = []

    def scope_unchanged():
        return files(archive) == old_before and files(cwd) == baseline_caller and not old_path.exists()

    def call_args(snapshot, pin, dest):
        return [sys.executable, "-I", "-B", "-S", str(launch),
                "handoff-restage", "--snapshot", str(snapshot), "--sha256", pin, "--workdir", str(dest)]

    def interaction(label, snapshot, area):
        nonlocal old_confirm, target_replacement
        auth = call_args(snapshot, input_pin, area)
        with subprocess.Popen(auth, cwd=cwd, env=ENV, stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE) as proc:
            with ThreadPoolExecutor(1) as pool:
                try:
                    first = output_json(pool.submit(proc.stdout.readline).result(timeout=25), "RESTAGE_PROMPT")
                    challenge = first.get("confirm", "")
                    restage_need(first.get("status") == "CONFIRM" and first.get("task_original") == old["task_original"]
                        and first.get("snapshot_sha256") == input_pin and first.get("operation") == "PREPARE_NEW_PAUSED_FIXTURE"
                        and first.get("timeout_seconds") == 30 and first.get("cancel") == "CANCEL"
                        and first.get("synthetic_only") is True and all(first.get(k) is False for k in
                            ("dispatch", "release", "execution_eligible"))
                        and re.fullmatch(RESTAGE_CHALLENGE, challenge) and not list(area.iterdir())
                        and scope_unchanged(), "NO_PREAPPROVAL_WRITE")
                    choice = {"valid": challenge, "wrong": "WRONG", "cancel": "CANCEL",
                              "eof": None, "stale": old_confirm, "expiry": None,
                              "source_identity": challenge, "occupied": challenge,
                              "target_identity": challenge}[label]
                    moved = None
                    if label == "stale":
                        restage_need(challenge != old_confirm, "FRESH_CHALLENGE")
                    if label == "source_identity":
                        replacement = snapshot.with_suffix(".standby")
                        replacement.write_bytes(raw)
                        previous = snapshot.stat()
                        os.replace(replacement, snapshot)
                        restage_need(not os.path.samestat(previous, snapshot.stat()) and
                                     snapshot.read_bytes() == raw, "ACTUAL_SOURCE_REPLACEMENT")
                    if label == "occupied":
                        (area / "unselected.txt").write_bytes(b"witness-owned occupied target")
                    if label == "target_identity":
                        moved = area.with_name("restage-retired-target")
                        previous = area.stat()
                        try:
                            area.rename(moved)
                        except OSError as err:
                            restage_need(os.name == "nt" and getattr(err, "winerror", None) in (5, 32, 33) and os.path.samestat(previous, area.stat())
                                         and not moved.exists(), "TARGET_LEASE_REFUSAL")
                            target_replacement = "windows_held_directory_denied_replacement"
                            choice, moved = "CANCEL", None
                        else:
                            private(area)
                            restage_need(not os.path.samestat(previous, area.stat()) and
                                         not list(moved.iterdir()), "ACTUAL_TARGET_REPLACEMENT")
                            target_replacement = "different_directory_identity_denied_after_confirmation"
                    if label == "expiry":
                        start = monotonic()
                        out = pool.submit(proc.stdout.readline).result(timeout=50)
                        restage_need(monotonic() - start >= 25, "REAL_EXPIRY")
                        tail, err = proc.communicate(timeout=12)
                        restage_need(not tail, "EXPIRY_TRAILING")
                    else:
                        out, err = proc.communicate(None if choice is None else
                                                      (choice + "\n").encode("ascii"), timeout=25)
                    row = output_json(out, "RESTAGE_TERMINAL")
                    restage_need(not err and len(out.splitlines()) == 1 and
                                not any(str(p).encode() in out for p in (area, snapshot, archive, cwd))
                                and scope_unchanged() and snapshot.read_bytes() == raw,
                                "TERMINAL_SCOPE_" + label.upper())
                    if label == "valid":
                        old_confirm = challenge
                        task = row.get("task", "")
                        restage_need(proc.returncode == 0 and row.get("status") == "RESTAGED_PAUSED"
                                     and row.get("task_original") == old["task_original"]
                                     and row.get("snapshot_sha256") == input_pin
                                     and row.get("synthetic_only") is True
                                     and all(row.get(k) is False for k in ("dispatch", "release", "execution_eligible"))
                                     and re.fullmatch(r"fixture-restaged-[a-f0-9]{32}", task)
                                     and row.get("state_role") == "restaged-task/fixture.sqlite",
                                     "ACTUAL_RESTAGE")
                        project = area / "restaged-task"
                        db = project / SOURCE
                        restage_need({x.name for x in area.iterdir()} == {"restaged-task"} and
                                     {x.name for x in project.iterdir()} == {SOURCE}, "CLOSED_NEW_STORE")
                        lineage = restage_db(db, row, old["task_original"].encode("utf-8"))
                        restage_need(lineage not in old_lineages and row["stage_sha256"] != old["stage_sha256"],
                                     "NO_OLD_IDENTITY")
                        before = db.read_bytes()
                        probe = subprocess.run([sys.executable, "-I", "-B", "-S", "-c", PROBE, str(installed), str(db)],
                                               cwd=cwd, env=ENV, stdin=subprocess.DEVNULL,
                                               capture_output=True, timeout=15)
                        restage_need(probe.returncode == 0 and probe.stdout.strip() == b"FRESH_READ_AND_WRITER_DENIED"
                                     and not probe.stderr and db.read_bytes() == before, "NO_AUTHORITY_AFTER_EXIT")
                    else:
                        restage_need(proc.returncode == 2 and row.get("status") == "HOLD", "HOLD_" + label.upper())
                        leaves = {"unselected.txt"} if label == "occupied" else set()
                        restage_need({p.name for p in area.iterdir()} == leaves and
                                     (moved is None or not list(moved.iterdir())) and
                                     (label != "occupied" or
                                      (area / "unselected.txt").read_bytes() == b"witness-owned occupied target"),
                                     "NO_EFFECT_" + label.upper())
                    return out
                finally:
                    if proc.poll() is None:
                        proc.kill()
                        proc.wait(timeout=8)

    for label in ("valid", "wrong", "cancel", "eof", "stale", "expiry",
                  "source_identity", "occupied", "target_identity"):
        workdir = scratch / ("restage-" + label)
        private(workdir)
        current = selected
        if label == "source_identity":
            current = inbox / "identity-source.json"
            current.write_bytes(raw)
        actual_terminal = interaction(label, current, workdir)
        if label == "valid" and continue_055:
            continuation_proof = verify_continuation(installed, cwd, scratch, archive,
                                                     workdir, actual_terminal)
        if label != "valid":
            negatives.append(label)

    def parsed_line(record):
        return json.dumps(record, sort_keys=True, allow_nan=False).encode("ascii") + b"\n"

    invalid = (
        ("wrong_pin", raw, "f" * 64 if input_pin != "f" * 64 else "0" * 64),
        ("right_pin_wrong_original", parsed_line({**old, "task_original": "Other public sample"}), None),
        ("right_pin_wrong_state", parsed_line({**old, "status": "HOLD"}), None),
        ("right_pin_action_field", parsed_line({**old, "dispatch": True}), None),
        ("right_pin_extra_permission", parsed_line({**old, "authority": "public-test"}), None),
        ("right_pin_bad_type", parsed_line({**old, "execution_eligible": 0}), None),
        ("right_pin_duplicate_key", raw.replace(b"{", b'{"dispatch": false, ', 1), None),
        ("right_pin_extra_line", raw + b"{}\n", None),
        ("right_pin_noncanonical", raw.replace(b'{"', b'{ "', 1), None),
        ("right_pin_oversize", b' ' * 8193, None))
    for name, body, bad_pin in invalid:
        fixture = inbox / (name + ".json")
        fixture.write_bytes(body)
        workdir = scratch / ("restage-" + name)
        private(workdir)
        x = subprocess.run(call_args(fixture, bad_pin or digest(body), workdir), cwd=cwd, env=ENV,
                           stdin=subprocess.DEVNULL, capture_output=True, timeout=15)
        projected = output_json(x.stdout, "INVALID_" + name.upper())
        restage_need(x.returncode == 2 and not x.stderr and projected.get("status") == "HOLD" and
                     not any(p in x.stdout for p in (str(fixture).encode(), b"Other public sample",
                         str(workdir).encode(), b"CONFIRM RESTAGE")) and
                     not list(workdir.iterdir()) and fixture.read_bytes() == body and scope_unchanged(),
                     "INVALID_" + name.upper())
        negatives.append(name)

    for name, args in (
        ("duplicate_snapshot", ["--snapshot", str(selected)]),
        ("unknown_option", ["--execute", "public-fixture"]),
    ):
        workdir = scratch / ("restage-" + name)
        private(workdir)
        x = subprocess.run(call_args(selected, input_pin, workdir) + args, cwd=cwd, env=ENV,
                           stdin=subprocess.DEVNULL, capture_output=True, timeout=15)
        restage_need(x.returncode == 2 and not x.stderr and
                     output_json(x.stdout, "OPTIONS_" + name.upper()).get("status") == "HOLD" and
                     not list(workdir.iterdir()) and selected.read_bytes() == raw and scope_unchanged(),
                     "OPTIONS_" + name.upper())
        negatives.append(name)

    report = dict(status=RESTAGE_OK, actual_048_terminal_and_exact_raw_pin=True,
                snapshot_sha256=input_pin, old_directory_moved=True,
                exact_new_stage_without_claim_result_ledger=True, no_preapproval_write=True,
                fresh_process_without_restaged_authority=True, no_old_permission_recovered=True,
                target_identity_probe=target_replacement, local_fixture_negatives=negatives,
                synthetic_only=True, formal_acceptance=False, release=False)
    if continue_055:
        report["continuation_055"] = continuation_proof
    return report


def verify(installed, scratch, *, restage=False, continue_055=False):
    scratch.mkdir(mode=0o700)
    cwd = scratch / "caller"
    cwd.mkdir(mode=0o700)
    (cwd / "neighbour.txt").write_bytes(b"untouched witness-owned neighbour")
    launch = installed / "preview/launch.py"
    for label in ("VALID", "WRONG", "CANCEL", "EOF", "STALE", "COLLISION", "EXPIRED"):
        area = scratch / label.lower()
        private(area)
        token, raw = execute(launch, cwd, area, label, old=original_challenge if label == "STALE" else None)
        if label == "VALID":
            original_challenge = token
            if restage:
                archived = scratch / "retired-048-databases"
                area.rename(archived)
                restage_proof = verify_restage(installed, cwd, scratch, archived, raw,
                                                 continue_055=continue_055)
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
    summary = {"status": "INSTALLED_RESTRICTED_SUSPENSION_RECOVERY_PASS_048",
            "actual_distinct_sqlite": True, "no_overwrite": True,
            "fixed_source_and_suspended_stage_match_both_databases": True,
            "fresh_process_without_live_authority_read_and_writer_denied": True,
            "source_neighbour_and_caller_unchanged_in_observed_scope": True,
            "negatives": ["wrong", "cancel", "eof", "stale", "occupied_copy", "expiry",
                          "relative", "nonempty", "duplicate"],
            "cross_process_live_authority": False, "os_wide_telemetry": False,
            "synthetic_only": True, "dispatch": False, "release": False, "formal_acceptance": False}
    if restage:
        summary["restage_050"] = restage_proof
    return summary


if __name__ == "__main__":
    continue_055 = sys.argv[3:] == ["--restage-050", "--continue-055"]
    restage = continue_055 or sys.argv[3:] == ["--restage-050"]
    need((len(sys.argv) == 3 or restage) and sys.flags.isolated and sys.flags.no_site and
         sys.dont_write_bytecode, "INVOCATION")
    try:
        print(json.dumps(verify(Path(sys.argv[1]).resolve(strict=True),
                                Path(sys.argv[2]).resolve(), restage=restage, continue_055=continue_055), sort_keys=True))
    except (TimeoutError, subprocess.TimeoutExpired):
        raise RuntimeError("RECOVERY_048_WITNESS_WAIT_EXPIRED") from None
