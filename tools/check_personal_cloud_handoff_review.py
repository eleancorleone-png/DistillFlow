"""Installed interactive W12/W09 witness: public synthetic content and no providers."""
from contextlib import closing, ExitStack, redirect_stdout, redirect_stderr
import ctypes
from hashlib import sha256
import io
import json
import os
from pathlib import Path
from queue import Queue, Empty
import re
import runpy
import shutil
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import traceback
from types import SimpleNamespace
from unittest.mock import patch

PUBLIC = b"Goal: Continue the synthetic handoff.\n"
PROJECT, OWNER, TASK, ARTIFACT = ("fixture-w09", "fixture-owner", "fixture-installed", "fixture-artifact")
DB = "fixture.sqlite"
RUNTIME = {"SYSTEMROOT", "WINDIR", "SYSTEMDRIVE", "TEMP", "TMP", "USERPROFILE", "LOCALAPPDATA"}
STAGE_FIELDS = dict(status="SUSPENDED", next_step="VIEW_ONLY", synthetic_only=True, release=False,
    task=TASK, source="fixture-src/fixture-alpha", destination="fixture-dst/fixture-beta",
    operation="ONE_DESTINATION_ECHO", cost_units=0, writes="LOCAL_FIXTURE_STORE_ONLY",
    timeout_seconds=30, cancel="CANCEL")
TERMINAL_FIELDS = {"status", "reason", "synthetic_only", "release"}


def need(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def pin(b):
    return sha256(b).hexdigest()


def wire(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"),
                      allow_nan=False).encode("utf-8")


def exact(body):
    def unique(items):
        fields = {}
        for k,v in items:
            need(k not in fields, "REVIEW_DUPLICATE_RESULT_FIELD")
            fields[k] = v
        return fields
    need(len(body) <= 4096 and len(body.splitlines()) == 1, "REVIEW_FIXED_LINE_REQUIRED")
    value = json.loads(body, object_pairs_hook=unique)
    need(type(value) is dict, "REVIEW_FIXED_JSON_OBJECT_REQUIRED")
    return value


def fixture_entries(work):
    db = work / DB
    need(db.is_file() and not db.is_symlink(), "REVIEW_EXPECTED_FIXED_DB")
    allowed = {DB, DB + "-shm", DB + "-wal", DB + "-journal"}
    need({x.name for x in work.iterdir()} <= allowed, "REVIEW_ADDITIONAL_FIXTURE_FILE")
    with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True, timeout=5)) as conn:
        stored = conn.execute("SELECT project,id,digest,bytes FROM artifact").fetchall()
        need(stored == [(PROJECT, ARTIFACT, pin(PUBLIC), PUBLIC)], "REVIEW_PUBLIC_ORIGINAL_MISMATCH")
        phases = conn.execute("SELECT id,body FROM record WHERE project=? AND category='history'",
                             (PROJECT,)).fetchall()
        checked = {}
        for key, raw in phases:
            need(key.startswith("w09-fixture:" + TASK + ":"), "REVIEW_UNEXPECTED_HISTORY_KEY")
            phase = key.rsplit(":", 1)[-1]
            need(phase in {"stage","claim","result"} and phase not in checked,
                 "REVIEW_UNEXPECTED_HISTORY_PHASE")
            data = exact(raw)
            need(wire(data) == raw, "REVIEW_NONCANONICAL_PHASE")
            checked[phase] = data
        commits = conn.execute("SELECT id,principal,request_hash,result FROM command WHERE "
                               "project=? ORDER BY id", (PROJECT,)).fetchall()
        seen = {}
        for key, actor, request_sha, ack in commits:
            need(actor == OWNER and key not in seen, "REVIEW_UNEXPECTED_ACTOR_OR_DUPLICATE_COMMIT")
            see = json.loads(ack)
            seen[key] = (request_sha, see)
        for phase, data in checked.items():
            key = f"w09-fixture:{TASK}:{phase}"
            digest, ack = seen.pop(key)
            revision = ack["revision"]
            need(type(revision) is int and revision > 0 and ack ==
                 {"authorization":"synthetic_fixture_only","evidence_ref":key,"revision":revision},
                 "REVIEW_COMMIT_NOT_BOUND")
            request = {"kind":"put_record","payload":{"category":"history","id":key,"body":data},
                       "expected_revision":str(revision-1)}
            need(digest == pin(wire(request)), "REVIEW_HISTORY_NOT_BOUND_TO_COMMAND")
        need(len(seen) == 1, "REVIEW_WRONG_SETUP_COMMAND_COUNT")
        need(conn.execute("SELECT id,revision FROM project").fetchall() ==
             [(PROJECT, 1 + len(checked))], "REVIEW_WRONG_DURABLE_REVISION")
        need(conn.execute("SELECT 1 FROM ledger").fetchone() is None, "REVIEW_UNEXPECTED_LEDGER")
    return checked


def expect_start(data):
    want = dict(data)
    allowed = want.pop("confirm", None)
    need(type(allowed) is str and
         re.fullmatch(r"CONFIRM SYNTHETIC_ECHO [a-f0-9]{64} [a-f0-9]{64}", allowed),
         "REVIEW_INVALID_PENDING_CHALLENGE")
    need(wire(want) == wire(STAGE_FIELDS), "REVIEW_UNTRUSTED_DISCLOSURE")
    return allowed


def expect_result(row, status, reasons):
    need(set(row) == TERMINAL_FIELDS and row["status"] == status
         and row["reason"] in reasons and row["synthetic_only"] is True and row["release"] is False,
         "REVIEW_UNEXPECTED_TERMINAL_OUTPUT")


def clean_environment():
    return {k:v for k,v in os.environ.items() if k.upper() in RUNTIME}


def app_args(launch, *arguments):
    return [sys.executable, "-I", "-B", "-S", str(launch), *map(str, arguments)]


def interaction(launch, cwd, label, response, status, reasons, phases, code, prior=None):
    work = cwd / label
    command = app_args(launch, "handoff-review", "--work", work)
    with subprocess.Popen(command, cwd=cwd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, env=clean_environment()) as child:
        events = Queue()
        diagnostics = Queue()

        def reader():
            for raw in iter(lambda: child.stdout.readline(4097), b""):
                events.put(raw)
            events.put(None)

        Thread(target=reader, daemon=True).start()
        Thread(target=lambda: diagnostics.put(child.stderr.read(32769)), daemon=True).start()
        try:
            # No send (not even EOF) for any tested live scenario until parent
            # has independently read actual flush and audited pending SQLite.
            first = events.get(timeout=15)
            need(first is not None, "REVIEW_NO_FLUSHED_PENDING_STATE")
            challenge = expect_start(exact(first))
            before = fixture_entries(work)
            need(set(before) == {"stage"} and pin(wire(before["stage"])) == challenge.split()[2],
                 "REVIEW_PRE_APPROVAL_ALREADY_EFFECTFUL_OR_WRONG_PIN")
            if prior is not None:
                need(challenge.split()[2] == prior.split()[2] and challenge != prior,
                     "REVIEW_OLD_CONFIRMATION_NOT_INDEPENDENT_CHALLENGE")
            if response is not None:
                sent = response(challenge)
                if sent is not None:
                    child.stdin.write(sent)
                    child.stdin.flush()
                child.stdin.close()
            # For timeout, deliberately don't write or close the pipe before the
            # actual product deadline; this is not the direct exception control.
            terminal = events.get(timeout=40 if response is None else 15)
            if response is None:
                child.stdin.close()
            need(terminal is not None, "REVIEW_NO_TERMINAL_LINE")
            expect_result(exact(terminal), status, reasons)
            need(events.get(timeout=5) is None and child.wait(timeout=5) == code
                 and diagnostics.get(timeout=5) == b"", "REVIEW_CHILD_TRAILING_OUTPUT_OR_STATUS")
        except Empty:
            raise RuntimeError("REVIEW_INTERACTION_TIMEOUT") from None
        finally:
            if child.poll() is None:
                child.kill()
                child.wait(timeout=10)
    after = fixture_entries(work)
    need(set(after) == phases and after["stage"] == before["stage"],
         "REVIEW_DURABLE_OUTCOME_DIFFERENT_FROM_DISPLAY")
    if "result" in after:
        result = after["result"]
        need(result["status"] == "FIXTURE_CONTINUED" and result["release"] is False
             and result["synthetic_only"] is True and result["stage_sha256"] == challenge.split()[2]
             and result["source_sha256"] == pin(PUBLIC)
             and result["claim_sha256"] == pin(wire(after["claim"]))
             and result["request_sha256"] == before["stage"]["destination_request"],
             "REVIEW_RECORDED_RESULT_BINDING")
    return challenge


def legacy_closed(launcher, work):
    # Exact installed launcher isolated dispatch; no FILE/transaction actions
    # are run here. Under Linux only inherited cross-platform verbs are legal.
    loaded = runpy.run_path(str(launcher), run_name="_fixture_installed_dispatch_guard")
    script = loaded["main"]
    dummy = str(work / "public.json")
    pin64 = "0" * 64
    commands = [("doctor",), ("rt-review","--bundle-dir",str(work),"--pins",dummy)]
    if os.name == "nt":
        common = ("--root",str(work),"--transaction-id","public-dummy")
        form = (*common, "--workspace",str(work),"--spec",dummy,"--manifest-sha256",pin64,
                "--preview",dummy,"--preview-sha256",pin64,"--fixture-sha256",pin64)
        commands.extend([
            ("preview","--spec",dummy,"--manifest-sha256",pin64,"--out",dummy),
            ("prepare","--source",str(work / "logic.py"),"--sha256",pin64,"--length","31",
             "--project",PROJECT,"--symbol","half","--task","public dummy","--work",str(work / "x"),
             "--approve-local-snapshot"),
            ("fixture-plan",*form),
            ("fixture-execute",*form,"--approve-apply",pin64,"--approve-test",pin64),
            ("fixture-status",*common,"--intent-sha256",pin64),
            ("fixture-recover",*common,"--intent-sha256",pin64)])
    with patch.object(loaded["subprocess"], "run", return_value=SimpleNamespace(returncode=0)) as call:
        for argv in commands + [("handoff-review","--work",str(work / "valid"))]:
            call.reset_mock()
            need(script(list(argv)) == 0 and call.call_count == 1, "REVIEW_DISPATCH_NOT_OBSERVED")
            expected = None if argv[0] == "handoff-review" else subprocess.DEVNULL
            need(call.call_args.kwargs.get("stdin", "absent") == expected,
                 "REVIEW_LEGACY_STDIN_CHANGED")
    return len(commands)


def verify(installed, scratch, candidate, bundle):
    need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode and
         ((os.name == "nt" and not ctypes.windll.shell32.IsUserAnAdmin()) or
          (sys.platform.startswith("linux") and os.geteuid() != 0)), "REVIEW_ORDINARY_ISOLATED_REQUIRED")
    need(re.fullmatch(r"[a-f0-9]{40}", candidate) and re.fullmatch(r"[a-f0-9]{64}", bundle),
         "REVIEW_EXPECTED_INSTALL_PINS")
    installed, scratch = Path(installed).resolve(strict=True), Path(scratch).resolve(strict=True)
    need(not scratch.is_relative_to(installed) and
         not any((p / ".git").exists() for p in (Path.cwd(), *Path.cwd().parents)),
         "REVIEW_OUTSIDE_CHECKOUT_REQUIRED")
    record = json.loads((installed / "bundle-manifest.json").read_bytes())
    listing = record["package"]["files"]
    provenance = (installed / "SOURCE-PROVENANCE.json").read_bytes()
    need(record["status"] == "FILES_INSTALLED_NOT_EXECUTED" and record["sha256"] == bundle
         and record["workspace_relative_path"] == installed.name and
         json.loads(provenance)["candidate_commit"] == candidate and
         pin(provenance) == listing["SOURCE-PROVENANCE.json"], "REVIEW_INSTALL_RECORD_MISMATCH")
    files = ["preview/launch.py", "distillflow/handoff_review_cli.py", "distillflow/fixture_handoff.py",
             "distillflow/workspace.py", "distillflow/state.py", "distillflow/channels.py"]
    for name in files:
        member = installed / name
        need(member.resolve(strict=True) == member and pin(member.read_bytes()) == listing[name],
             "REVIEW_INSTALL_SOURCE_SCOPE")
    return installed, scratch


def new_installed_fixtures(installed, scratch):
    launcher = installed / "preview" / "launch.py"
    def run(cwd, *args):
        return subprocess.run(app_args(launcher, *args), cwd=cwd, input=b"CANCEL\n",
                              capture_output=True, env=clean_environment(), timeout=12, check=False)

    cancel = ("CANCELLED", {"NOT_CONFIRMED"}, {"stage"}, 0)
    reject = ("UNAVAILABLE", {"CONFIRMATION_REJECTED"}, {"stage"}, 2)
    with TemporaryDirectory(prefix="installed-review-020-", dir=scratch) as tmp:
        root = Path(tmp).resolve()
        need(not root.is_relative_to(installed) and not installed.is_relative_to(root),
             "REVIEW_NEW_FIXTURE_ROOT_OVERLAPS_INSTALL")
        orig = root / "public-original.txt"
        orig.write_bytes(PUBLIC)
        prior = interaction(launcher, root, "cancel", lambda _: b"CANCEL\n", *cancel)
        interaction(launcher, root, "eof", lambda _: None, *cancel)
        interaction(launcher, root, "live_timeout", None, "UNAVAILABLE",
                    {"CONFIRMATION_TIMEOUT"}, {"stage"}, 2)
        interaction(launcher, root, "generic_yes", lambda _: b"yes\n", *reject)
        interaction(launcher, root, "stale_confirmation", lambda _: prior.encode() + b"\n",
                    *reject, prior=prior)
        interaction(launcher, root, "non_ascii", lambda _: b"\xff\n", *reject)
        interaction(launcher, root, "oversized", lambda _: b"x" * 512 + b"\n", *reject)
        interaction(launcher, root, "confirmed", lambda text: text.encode("ascii") + b"\r\n",
                    "FIXTURE_CONTINUED", {"CONFIRMED_SYNTHETIC_ECHO"}, {"stage","claim","result"},0,prior=prior)
        good = fixture_entries(root / "confirmed")
        unused = root / "must-not-create"
        for argv in (
            ("handoff-review","--work",unused,"--work",unused),
            ("handoff-review","--work",unused,"--approve","PRIVATE_ARGUMENT_DO_NOT_ECHO"),
            ("handoff-review","--work",root / "confirmed"),
        ):
            failed = run(root, *argv)
            need(failed.returncode != 0 and b"PRIVATE_ARGUMENT_DO_NOT_ECHO" not in
                 (failed.stdout + failed.stderr) and b"SUSPENDED" not in failed.stdout
                 and not unused.exists() and fixture_entries(root / "confirmed") == good,
                 "REVIEW_UNDUE_ARGUMENT_OR_WORKSPACE_REUSE")
        mutated = root / "controlled-source-drift"
        shutil.copytree(installed, mutated)
        module_file = mutated / "distillflow" / "handoff_review_cli.py"
        with module_file.open("ab") as handle:
            handle.write(b"\n# controlled source drift fixture\n")
        invalid = subprocess.run(app_args(mutated / "preview" / "launch.py", "handoff-review",
                                         "--work", unused), cwd=root, input=b"CANCEL\n",
                                 capture_output=True, env=clean_environment(), timeout=12, check=False)
        need(invalid.returncode == 2 and not unused.exists() and b"SUSPENDED" not in invalid.stdout,
             "REVIEW_SOURCE_DRIFT_REACHED_FIXTURE")
        old_closed = legacy_closed(launcher, root)
        seams = direct_cases(installed, root)
        need(orig.read_bytes() == PUBLIC and fixture_entries(root / "confirmed") == good,
             "REVIEW_ORIGINAL_OR_CONFIRMED_ROWS_CHANGED")
    return old_closed, seams

def direct_cases(installed, root):
    """Test-only transparent instrumentation of the installed module, no flags or hooks shipped."""
    sys.path.insert(0, str(installed))
    try:
        from distillflow import channels, handoff_review_cli as review, state
    finally:
        sys.path.pop(0)
    for module in (channels, review, state):
        path = installed / "distillflow" / (module.__name__.rsplit(".",1)[1] + ".py")
        need(Path(module.__file__).resolve(strict=True) == path, "REVIEW_FAULT_INJECTION_NOT_INSTALLED")
    true_echo = channels.SyntheticEndpoint._evaluate
    true_stage = review.handoff.stage
    actual_approval = channels.RouteApproval
    who = state.Session(OWNER, PROJECT)
    outcomes = {}

    def instrumented(label, wanted, reasons, phases, *, evaluator_count=0, approvals=0,
                     route_called=0, rc=2, stage_fault=False, should_read=True,
                     cancel=False, revoke=False, timeout=False, fail_emit=False, fail_route=False):
        work = root / ("direct-" + label)
        authority = state.FixtureAuthority()
        events = []
        retained = []
        read_before = []

        def stage(*a, **kw):
            row = true_stage(*a, **kw)
            retained.append(row["stage_sha256"])
            return dict(row, stage_sha256="0"*64) if stage_fault else row

        def display(row):
            events.append(dict(row))
            if fail_emit and row["status"] == "SUSPENDED":
                raise OSError("synthetic output not writable")
            return None

        def read(wait_s):
            need(type(wait_s) in (int,float) and 0 < wait_s <= 30, "REVIEW_INVALID_READ_DEADLINE")
            before = fixture_entries(work)
            need(set(before) == {"stage"}, "REVIEW_DIRECT_READ_CALLED_AFTER_EFFECT")
            read_before.append(before)
            if timeout:
                raise TimeoutError("synthetic timeout verdict")
            if revoke:
                authority.set_grant(who, read=False, write=False)
            return b"CANCEL" if cancel else expect_start(events[0]).encode("ascii")

        with ExitStack() as operations:
            operations.enter_context(patch.object(review, "FixtureAuthority", return_value=authority))
            operations.enter_context(patch.object(review, "_emit", side_effect=display))
            operations.enter_context(patch.object(review.handoff, "stage", side_effect=stage))
            read_spy = operations.enter_context(patch.object(review, "_read_line", side_effect=read))
            # Observe actual endpoint work and internal approval creation. Class
            # checks still see the original class, since only review's reference
            # is replaced and the wrapper returns actual RouteApproval values.
            make = operations.enter_context(patch.object(review, "RouteApproval", side_effect=actual_approval))
            endpoint = operations.enter_context(patch.object(channels.SyntheticEndpoint, "_evaluate",
                                       autospec=True, side_effect=true_echo))
            prior_eval = channels.SyntheticRoute.evaluate
            route = operations.enter_context(patch.object(channels.SyntheticRoute, "evaluate", autospec=True,
                side_effect=(RuntimeError("synthetic claim-bound route interruption") if fail_route else prior_eval)))
            stderr, stdout = io.StringIO(), io.StringIO()
            with redirect_stdout(stdout), redirect_stderr(stderr):
                status = review.main(["--work", str(work)], installed_root=installed)
            need(status == rc and read_spy.call_count == int(should_read) and
                 endpoint.call_count == evaluator_count and make.call_count == approvals and
                 route.call_count == route_called and not stdout.getvalue() and not stderr.getvalue(),
                 "REVIEW_FAULT_OR_EFFECT_COUNT_WRONG")
        need(len(retained) == 1 and set(fixture_entries(work)) == phases,
             "REVIEW_DIRECT_TERMINAL_HISTORY_WRONG")
        if should_read:
            need(pin(wire(read_before[0]["stage"])) == retained[0], "REVIEW_DIRECT_RETAINED_PIN_REFETCHED")
        if fail_emit:
            need(events and events[0]["status"] == "SUSPENDED", "REVIEW_OUTPUT_FAULT_NOT_INJECTED")
            if len(events) > 1:
                need(events[-1]["status"] in {"UNAVAILABLE", "UNKNOWN"} and
                     events[-1]["release"] is False, "REVIEW_OUTPUT_FAILURE_REPORTED_SUCCESS")
        else:
            expect_result(events[-1], wanted, reasons)
        outcomes[label] = {"status":wanted, "local_history_phases":sorted(phases),
                           "approval_count":approvals,"endpoint_evaluations":evaluator_count,
                           "route_calls":route_called}

    instrumented("success", "FIXTURE_CONTINUED", {"CONFIRMED_SYNTHETIC_ECHO"}, {"stage","claim","result"},
                 evaluator_count=1, approvals=1, route_called=1, rc=0)
    instrumented("cancel", "CANCELLED", {"NOT_CONFIRMED"}, {"stage"}, cancel=True, rc=0)
    instrumented("timed_out", "UNAVAILABLE", {"CONFIRMATION_TIMEOUT"}, {"stage"}, timeout=True)
    instrumented("revoked_after_display", "UNAVAILABLE", {"CURRENT_SCOPE_UNAVAILABLE"}, {"stage"}, revoke=True)
    instrumented("different_retained_pin", "UNAVAILABLE", {"CURRENT_SCOPE_UNAVAILABLE","INPUT_OR_SCOPE_UNAVAILABLE"},
                 {"stage"}, stage_fault=True, should_read=False)
    instrumented("interactive_output_unwritable", "UNAVAILABLE", set(), {"stage"},
                 fail_emit=True, should_read=False)
    instrumented("postclaim_fault", "HOLD_NO_REPLAY", {"CLAIM_RETAINED_NO_REPLAY"}, {"stage","claim"},
                 approvals=1, route_called=1, fail_route=True)
    # Fresh launcher run over the retained unknown directory may not reopen /
    # replay it: no authority transfer, stage, claim, evaluate or result.
    held = root / "direct-postclaim_fault"
    files_before = fixture_entries(held)
    denied = subprocess.run(app_args(installed / "preview" / "launch.py", "handoff-review",
                                   "--work", held), cwd=root, input=b"CANCEL\n", capture_output=True,
                          timeout=12, env=clean_environment(), check=False)
    need(denied.returncode != 0 and b"SUSPENDED" not in denied.stdout
         and fixture_entries(held) == files_before, "REVIEW_UNKNOWN_DIRECTORY_REPLAYED")
    return outcomes


def main(installed, scratch, candidate, bundle):
    installed, scratch = verify(installed,scratch,candidate,bundle)
    old, faults = new_installed_fixtures(installed,scratch)
    return {"status":"INSTALLED_W12_INTERACTIVE_HANDOFF_REVIEW_PASS",
            "candidate_commit":candidate,"bundle_sha256":bundle,
            "prerequisites":"DIGEST_VERIFIED_INSTALL_ORDINARY_USER",
            "actual_pipe_confirmation_after_flushed_pending_state":True,
            "actual_source_drift_denied_before_workspace":True,
            "actual_legacy_verbs_stdin_closed_at_launcher_boundary":old,
            "actual_new_process_inputs":["CANCEL","EOF","open_pipe_real_timeout","generic_yes","stale","non_ascii",
                                         "oversized","exact_CRLF_after_display"],
            "installed_fixture_internal_counter_and_fault_cases":faults,
            "durable_setup_writes_observed":True,
            "system_process_telemetry":"not_measured", "cross_process_authority":False,
            "formal_acceptance":False,"owner_machine":"not_run","release":False}


if __name__ == "__main__":
    try:
        out = main(*sys.argv[1:])
    except Exception as exc:
        note = exc.args[0] if type(exc) is RuntimeError and exc.args else None
        if not isinstance(note,str) or not re.fullmatch(r"REVIEW_[A-Z_0-9]{4,70}",note):
            kind = {OSError:"OS",FileNotFoundError:"FILE",PermissionError:"PERMISSION",
                    TypeError:"TYPE",ValueError:"VALUE",KeyError:"KEY",
                    subprocess.TimeoutExpired:"TIMEOUT"}.get(type(exc),"OTHER")
            line = next((f.lineno for f in reversed(traceback.extract_tb(exc.__traceback__))
                         if f.filename == __file__),0)
            note = f"REVIEW_WITNESS_{kind}_LINE_{line}"
        print(json.dumps({"status":"HOLD","reason":note,"release":False}, sort_keys=True))
        raise SystemExit(2)
    print(json.dumps(out,sort_keys=True))
