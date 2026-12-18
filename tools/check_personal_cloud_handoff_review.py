"""Installed interactive W12/W09 witness: public synthetic content and no providers."""
from dataclasses import asdict, replace
from contextlib import contextmanager, closing, ExitStack, redirect_stdout, redirect_stderr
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
ROUTE_FIELDS = dict(channel="fixture-dst", model="fixture-beta", protocol_version="1",
    capabilities=["text_echo","multiline_text"], max_input_chars=8192,
    required_capabilities=["text_echo"], available=True,
    qualification="supported_and_authorized", synthetic_budget_units=0,
    synthetic_attempt_units=0, reason="eligible")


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


F_TASK = "fixture-fallback-028"
F_SOURCE = (
    b"Goal: Continue the public synthetic handoff.\n"
    b"Requirement: Use only the fixed local fixture; no real provider, external send, or cost.\n"
    b"Requirement: Carry forward recorded progress: the public example is selected; no echo has run at suspension.\n"
    b"Requirement: Carry forward pending work: produce one explicitly confirmed synthetic echo.\n"
)
F_STEPS = ("stage", "claim", "no-effect", "alternate-claim", "result")


def fixture_entries(work, *, fallback=False):
    task = F_TASK if fallback else TASK
    steps = F_STEPS if fallback else ("stage", "claim", "result")
    db = work / DB
    need(db.is_file() and not db.is_symlink(), "REVIEW_EXPECTED_FIXED_DB")
    allowed = {DB, DB + "-shm", DB + "-wal", DB + "-journal"}
    need({x.name for x in work.iterdir()} <= allowed, "REVIEW_ADDITIONAL_FIXTURE_FILE")
    with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True, timeout=5)) as conn:
        stored = conn.execute("SELECT project,id,digest,bytes FROM artifact").fetchall()
        original = F_SOURCE if fallback else PUBLIC
        need(stored == [(PROJECT, ARTIFACT, pin(original), original)], "REVIEW_PUBLIC_ORIGINAL_MISMATCH")
        phases = conn.execute("SELECT id,body FROM record WHERE project=? AND category='history'",
                             (PROJECT,)).fetchall()
        checked = {}
        for key, raw in phases:
            need(key.startswith("w09-fixture:" + task + ":"), "REVIEW_UNEXPECTED_HISTORY_KEY")
            phase = key.rsplit(":", 1)[-1]
            need(phase in steps and phase not in checked,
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
            key = f"w09-fixture:{task}:{phase}"
            digest, ack = seen.pop(key)
            revision = ack["revision"]
            need(type(revision) is int and revision == 2 + steps.index(phase) and ack ==
                 {"authorization":"synthetic_fixture_only","evidence_ref":key,"revision":revision},
                 "REVIEW_COMMIT_NOT_BOUND")
            request = {"kind":"put_record","payload":{"category":"history","id":key,"body":data},
                       "expected_revision":str(revision-1)}
            need(digest == pin(wire(request)), "REVIEW_HISTORY_NOT_BOUND_TO_COMMAND")
        need(len(seen) == 1 and set(checked) == set(steps[:len(checked)]),
             "REVIEW_WRONG_SETUP_OR_HISTORY_GAP")
        need(conn.execute("SELECT id,revision FROM project").fetchall() ==
             [(PROJECT, 1 + len(checked))], "REVIEW_WRONG_DURABLE_REVISION")
        need(conn.execute("SELECT 1 FROM ledger").fetchone() is None, "REVIEW_UNEXPECTED_LEDGER")
    return checked


def expect_decision(decision, expected):
    need(type(decision) is dict, "REVIEW_ROUTE_DECISION_MISSING")
    projection = dict(decision)
    decision_pin = projection.pop("decision_sha256", None)
    need(type(decision_pin) is str and re.fullmatch("[a-f0-9]{64}", decision_pin)
         and decision_pin != "0" * 64 and wire(projection) == wire(expected),
         "REVIEW_ROUTE_DECISION_PROJECTION")


def expect_start(data):
    want = dict(data)
    allowed = want.pop("confirm", None)
    expect_decision(want.pop("route_decision", None), ROUTE_FIELDS)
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


@contextmanager
def live(command, cwd):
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
            yield child, events, diagnostics
        except Empty:
            raise RuntimeError("REVIEW_INTERACTION_TIMEOUT") from None
        finally:
            if child.poll() is None:
                child.kill()
                child.wait(timeout=10)

def interaction(launch, cwd, label, response, status, reasons, phases, code, prior=None):
    work = cwd / label
    command = app_args(launch, "handoff-review", "--work", work)
    with live(command, cwd) as (child, events, diagnostics):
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
             "distillflow/workspace.py", "distillflow/state.py", "distillflow/channels.py",
             "distillflow/fixture_fallback.py", "distillflow/synthetic.py", "distillflow/intent.py"]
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
    actual_endpoint = review._fixed_route_endpoint
    who = state.Session(OWNER, PROJECT)
    outcomes = {}

    def instrumented(label, wanted, reasons, phases, *, evaluator_count=0, approvals=0,
                     route_called=0, rc=2, stage_fault=False, should_read=True,
                     cancel=False, revoke=False, timeout=False, fail_emit=False, fail_route=False,
                     endpoint_case=None, postcall_unavailable=False):
        work = root / ("direct-" + label)
        authority = state.FixtureAuthority()
        events = []
        retained = []
        read_before = []
        projection_reads = []
        after_observations, postcall_rows = [], []
        did_continue = False
        drift = False

        def continue_once(*args, **kwargs):
            nonlocal did_continue
            need(not did_continue, "REVIEW_CONTINUATION_REPEATED")
            row = actual_continue(*args, **kwargs)
            need(row.get("status") == "FIXTURE_CONTINUED", "REVIEW_EXPECTED_REAL_CONTINUATION")
            did_continue = True
            return row

        def observe_progress(*args, **kwargs):
            row = actual_progress(*args, **kwargs)
            after_observations.append(did_continue)
            if not did_continue:
                return row
            need(row == {"status":"FIXTURE_CONTINUED", "next_step":"NO_ACTION", "synthetic_only":True},
                 "REVIEW_EXPECTED_REAL_RESULT_OBSERVATION")
            postcall_rows.append(fixture_entries(work))
            return {"status":"UNAVAILABLE", "next_step":"NONE", "synthetic_only":True}

        def observe(*args, **kwargs):
            value = actual_endpoint(*args, **kwargs)
            need(type(value) is channels.SyntheticEndpoint, "REVIEW_FIXED_ECHO_OBSERVATION_TYPE")
            if endpoint_case == "pre_unavailable" or (drift and endpoint_case == "availability"):
                value = replace(value, available=False)
            if drift and endpoint_case == "qualification_window":
                value = replace(value, qualification=replace(
                    value.qualification, expires_at=value.qualification.expires_at + 1000))
            projection_reads.append(value)
            return value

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
            nonlocal drift
            need(type(wait_s) in (int,float) and 0 < wait_s <= 30, "REVIEW_INVALID_READ_DEADLINE")
            before = fixture_entries(work)
            need(set(before) == {"stage"} and make.call_count == endpoint.call_count == route.call_count == 0,
                 "REVIEW_DIRECT_READ_CALLED_AFTER_EFFECT")
            drift = True
            read_before.append(before)
            if timeout:
                raise TimeoutError("synthetic timeout verdict")
            if revoke:
                authority.set_grant(who, read=False, write=False)
            return b"CANCEL" if cancel else expect_start(events[0]).encode("ascii")

        with ExitStack() as operations:
            if postcall_unavailable:
                actual_continue, actual_progress = review.handoff.continue_fixture, review._progress
                continuation = operations.enter_context(patch.object(review.handoff, "continue_fixture",
                                                      side_effect=continue_once))
                operations.enter_context(patch.object(review, "_progress", side_effect=observe_progress))
            operations.enter_context(patch.object(review, "FixtureAuthority", return_value=authority))
            operations.enter_context(patch.object(review, "_fixed_route_endpoint", side_effect=observe))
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
            if postcall_unavailable:
                need(did_continue and continuation.call_count == 1
                     and after_observations == [False, False, True]
                     and len(postcall_rows) == 1 and set(postcall_rows[0]) == phases,
                     "REVIEW_POSTCALL_OBSERVATION_ORDER")
        if postcall_unavailable:
            need(fixture_entries(work) == postcall_rows[0], "REVIEW_POSTCALL_ROWS_CHANGED")
        need(len(retained) == 1 and set(fixture_entries(work)) == phases,
             "REVIEW_DIRECT_TERMINAL_HISTORY_WRONG")
        if should_read:
            need(pin(wire(read_before[0]["stage"])) == retained[0], "REVIEW_DIRECT_RETAINED_PIN_REFETCHED")
        if fail_emit:
            need(events and events[0]["status"] == "SUSPENDED", "REVIEW_OUTPUT_FAULT_NOT_INJECTED")
            if len(events) > 1:
                need(events[-1]["status"] in {"UNAVAILABLE", "UNKNOWN"} and
                     events[-1]["release"] is False, "REVIEW_OUTPUT_FAILURE_REPORTED_SUCCESS")
        elif endpoint_case == "pre_unavailable":
            need(len(events) == 1 and "confirm" not in events[0], "REVIEW_BLOCKED_ROUTE_CHALLENGE")
            terminal = dict(events[0])
            expect_decision(terminal.pop("route_decision", None),
                            dict(ROUTE_FIELDS, available=False, reason="channel_unavailable"))
            expect_result(terminal, wanted, reasons)
        else:
            expect_result(events[-1], wanted, reasons)
        if endpoint_case is not None:
            need(len(projection_reads) == (1 if endpoint_case == "pre_unavailable" else 2),
                 "REVIEW_CURRENT_OBSERVATION_COUNT")
            need(all(type(row) is channels.SyntheticEndpoint for row in projection_reads),
                 "REVIEW_FIXED_OBSERVATION_TYPE")
            if endpoint_case != "pre_unavailable":
                need(projection_reads[0] != projection_reads[1], "REVIEW_EXPECTED_REAL_OBSERVATION_DRIFT")
        outcomes[label] = {"status":wanted, "local_history_phases":sorted(phases),
                           "approval_count":approvals,"endpoint_evaluations":evaluator_count,
                           "route_calls":route_called,
                           "route_observations":len(projection_reads)}
        if postcall_unavailable:
            outcomes[label].update(continuation_calls=continuation.call_count, postcall_observations=1,
                                   projection_only=True, postcall_rows_unchanged=True, release=False)

    instrumented("success", "FIXTURE_CONTINUED", {"CONFIRMED_SYNTHETIC_ECHO"}, {"stage","claim","result"},
                 evaluator_count=1, approvals=1, route_called=1, rc=0)
    instrumented("cancel", "CANCELLED", {"NOT_CONFIRMED"}, {"stage"}, cancel=True, rc=0)
    instrumented("timed_out", "UNAVAILABLE", {"CONFIRMATION_TIMEOUT"}, {"stage"}, timeout=True)
    instrumented("revoked_after_display", "UNAVAILABLE", {"CURRENT_SCOPE_UNAVAILABLE"}, {"stage"}, revoke=True)
    instrumented("unavailable_before_display", "UNAVAILABLE", {"ROUTE_UNAVAILABLE"}, {"stage"},
                 endpoint_case="pre_unavailable", should_read=False)
    instrumented("availability_drift_after_display", "UNAVAILABLE", {"ROUTE_DECISION_CHANGED"}, {"stage"},
                 endpoint_case="availability")
    instrumented("qualification_window_drift_after_display", "UNAVAILABLE", {"ROUTE_DECISION_CHANGED"},
                 {"stage"}, endpoint_case="qualification_window")
    instrumented("different_retained_pin", "UNAVAILABLE", {"CURRENT_SCOPE_UNAVAILABLE","INPUT_OR_SCOPE_UNAVAILABLE"},
                 {"stage"}, stage_fault=True, should_read=False)
    instrumented("interactive_output_unwritable", "UNAVAILABLE", set(), {"stage"},
                 fail_emit=True, should_read=False)
    instrumented("postcall_projection_unavailable_067", "UNKNOWN", {"CONTINUATION_UNCONFIRMED"},
                 {"stage","claim","result"}, evaluator_count=1, approvals=1, route_called=1,
                 postcall_unavailable=True)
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


F_PRIMARY = "fixture-dst"
F_ALT = "fixture-alt"
F_CODE = "fixture_unavailable_before_effect"
F_DISCLOSE = dict(synthetic_only=True, release=False, alternate="fixture-alt/fixture-gamma",
                  operation="ALTERNATE_ECHO_ONCE", cost_units=0, outcome="no_effect",
                  certainty="no_effect", code=F_CODE, retry_class="explicit_control_review")


def history(work, count):
    rows = fixture_entries(work, fallback=True)
    need(set(rows) == set(F_STEPS[:count]), "REVIEW_FALLBACK_SEQUENCE")
    stage = rows["stage"]
    need(stage["profile"] == "W09-FIXED-FALLBACK/1" and stage["task_id"] == F_TASK
         and stage["principal_id"] == OWNER and stage["project_id"] == PROJECT
         and stage["source_artifact"] == ARTIFACT and stage["source_sha256"] == pin(F_SOURCE)
         and (stage["source_model"], stage["destination_model"], stage["alternate_model"])
             == ("fixture-alpha", "fixture-beta", "fixture-gamma")
         and len({stage[k + "_adapter"] for k in ("source", "destination", "alternate")}) == 3,
         "REVIEW_FALLBACK_STAGE")
    for index, (claim, adapter, phase, status, outcome) in enumerate((
        ("claim", "destination", "no-effect", "NO_EFFECT", "no_effect"),
        ("alternate-claim", "alternate", "result", "FIXTURE_CONTINUED", "fixture_success"),
    )):
        if claim not in rows:
            break
        item = rows[claim]
        need(item["stage_sha256"] == pin(wire(stage))
             and item["endpoint_sha256"] == stage[adapter + "_adapter"]
             and re.fullmatch("[a-f0-9]{64}", item["consent_sha256"])
             and (not index or item["consent_sha256"] != rows["claim"]["consent_sha256"]),
             "REVIEW_FALLBACK_CONSENT")
        if phase not in rows:
            break
        rec = rows[phase]
        need(rec["claim_sha256"] == pin(wire(item)) and rec["stage_sha256"] == pin(wire(stage))
             and rec["request_sha256"] == stage["destination_request"]
             and rec["source_sha256"] == stage["source_sha256"]
             and rec["synthetic_only"] is True and rec["release"] is False
             and rec["status"] == status and rec["outcome"] == outcome
             and type(rec["cost_units"]) is int and rec["cost_units"] == 0
             and re.fullmatch("fixture:receipt:[a-f0-9]{64}", rec["route_receipt"])
             and re.fullmatch("[a-f0-9]{64}", rec["evaluation_sha256"]),
             "REVIEW_FALLBACK_RECEIPT")
    if count >= 3:
        first = rows["no-effect"]
        need(first["error"] == dict(code=F_CODE, retry_class="explicit_control_review",
             certainty="no_effect", next_action="recheck_qualification_approval_and_budget",
             evidence_ref=first["route_receipt"]), "REVIEW_FALLBACK_ERROR")
    if count == 5:
        result = rows["result"]
        link = result["fallback"]
        need(result["result_sha256"] == stage["intent_sha256"]
             and result["facts_sha256"] == pin(wire(first))
             and link["request_binding"] == stage["destination_request"]
             and link["prior_channel"] == F_PRIMARY and link["requested_channel"] == F_ALT
             and link["prior_receipt_ref"] == first["route_receipt"]
             and link["next_receipt_ref"] == result["route_receipt"]
             and link["prior_approval_ref"] != link["next_approval_ref"]
             and link["trigger"] == F_CODE and link["disposition"] == "explicit_channel"
             and link["prior_cost_units"] == link["added_cost_units"]
                 == link["full_fixture_success_cost_units"] == 0, "REVIEW_FALLBACK_LINK")
    return rows


def challenge_for(row, rows, second=False):
    shown = dict(row)
    challenge = shown.pop("confirm", None)
    step = "ALTERNATE" if second else "PRIMARY"
    need(type(challenge) is str and re.fullmatch(
         rf"CONFIRM {step} [a-f0-9]{{64}} [a-f0-9]{{64}}", challenge), "REVIEW_FALLBACK_CHALLENGE")
    expected = dict(STAGE_FIELDS, task=F_TASK, alternate="fixture-alt/fixture-gamma",
                    operation="PRIMARY_ONLY", request_sha256=rows["stage"]["destination_request"],
                    stage_sha256=pin(wire(rows["stage"])), original=F_SOURCE.decode("ascii"),
                    source_sha256=pin(F_SOURCE))
    del expected["next_step"]
    if second:
        expected.update(F_DISCLOSE, status="NO_EFFECT", facts_sha256=pin(wire(rows["no-effect"])))
    need(wire(shown) == wire(expected), "REVIEW_FALLBACK_DISCLOSURE")
    return challenge


def no_reopen(launch, work, count):
    rows = history(work, count)
    for args in (("--fallback",), ()):
        check = subprocess.run(app_args(launch, "handoff-review", "--work", work, *args),
                               cwd=work.parent, input=b"CANCEL\n", capture_output=True,
                               timeout=12, env=clean_environment(), check=False)
        need(check.returncode == 2 and not check.stderr and exact(check.stdout)["status"] == "UNAVAILABLE"
             and wire(history(work, count)) == wire(rows), "REVIEW_FALLBACK_REOPENED")


def fallback_pipe(launch, root, case, prior=None):
    work = root / case
    command = app_args(launch, "handoff-review", "--work", work, "--fallback")
    with live(command, root) as (child, events, diagnostics):
        def receive():
            line = events.get(timeout=15)
            need(line is not None, "REVIEW_FALLBACK_MISSING_DISPLAY")
            return exact(line)

        def send(answer):
            child.stdin.write(answer.encode("ascii") + b"\n")
            child.stdin.flush()

        prompt = receive()
        before = history(work, 1)
        primary = challenge_for(prompt, before)
        send(primary + ("\n" + prior if case == "prefill" else ""))
        summary = receive()
        pending = history(work, 3)
        need(wire(before["stage"]) == wire(pending["stage"])
             and wire(summary) == wire(dict(F_DISCLOSE, status="PRIMARY_REVIEW",
                                        facts_sha256=pin(wire(pending["no-effect"])))),
             "REVIEW_FALLBACK_FACTS_BEFORE_SECOND")
        alternate = challenge_for(receive(), pending, second=True)
        need(primary.split()[-1] != alternate.split()[-1] and alternate != prior,
             "REVIEW_FALLBACK_CHALLENGE_REUSED")
        if case != "prefill":
            need(wire(history(work, 3)) == wire(pending), "REVIEW_FALLBACK_PREMATURE_CLAIM")
            send({"success": alternate, "cancel": "CANCEL", "first_again": primary}[case])
        child.stdin.close()
        terminal = receive()
        if case == "success":
            expect_result(terminal, "FIXTURE_CONTINUED", {"CONFIRMED_SYNTHETIC_FALLBACK"})
        elif case == "cancel":
            expect_result(terminal, "CANCELLED", {"NOT_CONFIRMED"})
        else:
            need(set(terminal) == TERMINAL_FIELDS and terminal["status"] in ("UNAVAILABLE", "HOLD_NO_REPLAY")
                 and terminal["synthetic_only"] is True and terminal["release"] is False,
                 "REVIEW_FALLBACK_STALE_ACCEPTED")
        code = 0 if case in ("success", "cancel") else 2
        need(events.get(timeout=5) is None and child.wait(timeout=5) == code
             and diagnostics.get(timeout=5) == b"", "REVIEW_FALLBACK_CHILD_STATUS")
    count = 5 if case == "success" else 3
    final = history(work, count)
    need(all(wire(final[k]) == wire(v) for k, v in pending.items()), "REVIEW_FALLBACK_HISTORY_CHANGED")
    if case in ("success", "cancel"):
        no_reopen(launch, work, count)
    return alternate, final


def _result_snapshot(work, count):
    """Witness only: short-lived read-only connections to the fixed disposable sample."""
    rows = history(work, count)
    with closing(sqlite3.connect((work / DB).as_uri() + "?mode=ro", uri=True, timeout=5)) as db:
        revision, = db.execute("SELECT revision FROM project WHERE id=?", (PROJECT,)).fetchone()
        water, = db.execute("SELECT write_seq FROM instance").fetchone()
        commands = db.execute("SELECT id, request_hash, hex(result) FROM command "
                              "WHERE project=? AND principal=? ORDER BY id", (PROJECT, OWNER)).fetchall()
        need(revision == count + 1 and len(commands) == revision, "REVIEW_RESULT_REVISION")
    return dict(revision=revision, write_seq=water, logical_sha256=pin(wire([rows, commands])))


def observed_fallback(installed, root, case):
    """Separate installed module run. Observe actual W05 results; never replace a successful call."""
    # Loaded by direct_cases above from the verified install, not the checkout.
    from distillflow import channels, handoff_review_cli as ui, state, fixture_fallback
    for module in (channels, ui, state, fixture_fallback):
        member = installed / "distillflow" / (module.__name__.split(".")[-1] + ".py")
        need(Path(module.__file__).resolve(strict=True) == member, "REVIEW_FALLBACK_MODULE")

    work = root / ("observe-" + case)
    clock, submit = ui._now, state.State.submit
    primary, alternate = channels.SyntheticRoute.evaluate, channels.SyntheticRoute.fallback
    evaluate, echo = channels.SyntheticEndpoint._evaluate, channels.EchoFixture.echo
    emitted, reads, calls, endpoints, echoes, injections = [], [], [], [], [], []
    submissions, result_boundary, result_attempts = [], [], []
    post_loss = ("lost_ack", "lost_expired", "lost_revoked")
    expired = ("late", "result_expired", "lost_expired")
    failed_before_submit = case == "before_commit"
    reached = case not in ("late", "revoked", "interrupt")
    retained = reached and not failed_before_submit
    loss = "synthetic lost result acknowledgment"

    def read(wait):
        need(0 < wait <= 30 and len(reads) <= 1, "REVIEW_FALLBACK_WAIT")
        second = bool(reads)
        rows = history(work, 3 if second else 1)
        reply = challenge_for(emitted[-1], rows, second)
        reads.append(reply)
        return reply.encode("ascii")

    def invoke(route, method, *args, **kwargs):
        index = 0 if method is primary else 1
        # External read before W05: the corresponding claim already committed.
        rows = history(work, 2 + 2 * index)
        request = route._request
        payload = request.fixture.text.encode("utf-8")
        ir = exact(payload)
        expected = []
        offset = 0
        for i, line in enumerate(F_SOURCE.splitlines(keepends=True)):
            label, value = line.removesuffix(b"\n").split(b": ", 1)
            start = offset + len(label) + 2
            expected.append(dict(role="confirmed" if i else "goal", text=value.decode("ascii"),
                                 ranges=[[start, start + len(value)]]))
            offset += len(line)
        need(wire(ir) == payload and ir["records"] == expected and ir["ambiguities"] == []
             and ir["task_id"] == request.task_id == request.fixture.fixture_id == F_TASK
             and ir["source_sha256"] == request.task_revision == pin(F_SOURCE)
             and rows["stage"]["intent_sha256"] == pin(payload)
             and rows["stage"]["destination_request"] == request.binding(),
             "REVIEW_FALLBACK_W06_CARRY_FORWARD")
        if calls:
            need(calls[0][4] is request and calls[0][5] == payload,
                 "REVIEW_FALLBACK_REQUEST_CHANGED")
        calls.append((route, index, len(reads), kwargs.get("channel_id"), request, payload))
        return method(route, *args, **kwargs)

    def endpoint(self, *a, **kw):
        endpoints.append((self.capability.channel_id, self.available, self.fixture_outcome))
        return evaluate(self, *a, **kw)

    def actual_echo(self, *a, **kw):
        echoes.append(len(endpoints))
        return echo(self, *a, **kw)

    def committed(store, actor, command, **kwargs):
        submissions.append(command.command_id)
        final = command.command_id.endswith(":result")
        if final:
            result_attempts.append((kwargs.get("_require_insert"), kwargs.get("fault")))
            if failed_before_submit:
                result_boundary.append(_result_snapshot(work, 4))
                injections.append(case)
                raise OSError(loss)
        out = submit(store, actor, command, **kwargs)
        if command.command_id.endswith(":alternate-claim") and case in ("late", "revoked", "interrupt"):
            injections.append(case)
            if case == "revoked":
                store.authority.set_grant(actor, read=False, write=False)
            if case == "interrupt":
                raise OSError("synthetic interruption after committed claim")
        if final:
            # Observe the actual commit before possible loss. Never fabricate a success.
            result_boundary.append(_result_snapshot(work, 5))
            if case != "success":
                injections.append(case)
            if case in ("result_revoked", "lost_revoked"):
                store.authority.set_grant(actor, read=False, write=False)
            if case in post_loss:
                raise OSError(loss)
            if case == "wrong_ack":
                return dict(out, revision=out["revision"] + 1)
        return out

    with ExitStack() as scope:
        for obj, name, fn in (
            (ui, "_emit", lambda row: emitted.append(dict(row))), (ui, "_read_line", read),
            (ui, "_now", lambda: clock() + (3600 if injections and case in expired else 0)),
            (state.State, "submit", committed),
            (channels.SyntheticRoute, "evaluate", lambda s, *a, **kw: invoke(s, primary, *a, **kw)),
            (channels.SyntheticRoute, "fallback", lambda s, *a, **kw: invoke(s, alternate, *a, **kw)),
            (channels.SyntheticEndpoint, "_evaluate", endpoint), (channels.EchoFixture, "echo", actual_echo),
        ):
            scope.enter_context(patch.object(obj, name, new=fn))
        rc = ui.main(["--work", str(work), "--fallback"], installed_root=installed)
    expected = [ARTIFACT] + [f"w09-fixture:{F_TASK}:{phase}" for phase in F_STEPS[:5 if reached else 4]]
    need(submissions == expected and len(result_boundary) == int(reached)
         and result_attempts == ([(True, None)] if reached else []), "REVIEW_RESULT_SUBMIT_SEQUENCE")
    boundary = {}
    if reached:
        after = _result_snapshot(work, 5 if retained else 4)
        before = result_boundary[0]
        need(before == after, "REVIEW_RESULT_CHANGED_WHILE_RECONCILING")
        boundary = dict(submit_calls=len(result_attempts), revision=[before["revision"], after["revision"]],
                        write_seq=[before["write_seq"], after["write_seq"]],
                        logical_sha256=[before["logical_sha256"], after["logical_sha256"]])
    n = 2 if reached else 1
    need(len(reads) == 2 and len(emitted) == 4 and injections == ([] if case == "success" else [case])
         and [c[1:4] for c in calls] == [(0, 1, F_PRIMARY), (1, 2, F_ALT)][:n]
         and calls[0][0] is calls[-1][0] and endpoints == [
             (F_PRIMARY, True, "unavailable_before_effect"), (F_ALT, True, "echo")][:n]
         and echoes == ([2] if reached else []), "REVIEW_FALLBACK_CALL_COUNTS")
    route = calls[0][0]
    rows = history(work, 5 if retained else 4)
    first, second = route._initial, route._fallback
    need(first.receipt.result is None and first.receipt.outcome == "no_effect"
         and first.receipt.attempt_cost_units == 0 and asdict(first.receipt.error) == rows["no-effect"]["error"]
         and (second is not None) == reached, "REVIEW_FALLBACK_PRIMARY")
    for item, phase, claim in ((first, "no-effect", "claim"), (second, "result", "alternate-claim"))[:1 + int(retained)]:
        receipt, approval = item.receipt, item.decision.approval
        need(pin(wire(asdict(item))) == rows[phase]["evaluation_sha256"]
             and receipt.receipt_ref == rows[phase]["route_receipt"]
             and receipt.decision_ref == item.decision.reference()
             and receipt.request_binding == route._request.binding() == approval.request_binding
             and receipt.approval_ref == approval.approval_ref
             and approval.adapter_bindings == (receipt.capability.binding(),)
             and pin(wire(asdict(approval))) == rows[claim]["approval_sha256"]
             and approval.limit_units == route._request.budget_units == 0, "REVIEW_FALLBACK_EXACT_EVALUATION")
    if reached:
        need(second.receipt.result.text == route._request.fixture.text
             and second.receipt.result.fixture_id == F_TASK
             and second.receipt.request_binding == route._request.binding()
             and pin(wire(asdict(second.decision.approval))) == rows["alternate-claim"]["approval_sha256"],
             "REVIEW_FALLBACK_ECHO")
    if retained:
        need(pin(second.receipt.result.text.encode("utf-8")) == rows["result"]["result_sha256"]
             and asdict(second.fallback) == rows["result"]["fallback"], "REVIEW_FALLBACK_RETAINED_ECHO")
    if case == "success":
        need(rc == 0, "REVIEW_FALLBACK_EXIT")
        expect_result(emitted[-1], "FIXTURE_CONTINUED", {"CONFIRMED_SYNTHETIC_FALLBACK"})
    elif case == "lost_ack":
        need(rc == 2, "REVIEW_RETAINED_MUST_NOT_EXIT_SUCCESS")
        expect_result(emitted[-1], "RETAINED_RESULT_VERIFIED", {"ACK_UNCONFIRMED_NO_REPLAY"})
    else:
        need(rc == 2 and emitted[-1]["status"] in ("UNAVAILABLE", "HOLD_NO_REPLAY", "UNKNOWN")
             and emitted[-1]["release"] is False and emitted[-1]["synthetic_only"] is True,
             "REVIEW_FALLBACK_UNCERTAIN_SUCCESS")
        if reached:
            expect_result(emitted[-1], "UNKNOWN", {"CONTINUATION_UNCONFIRMED"})
        elif case == "interrupt":
            expect_result(emitted[-1], "HOLD_NO_REPLAY", {"CLAIM_RETAINED_NO_REPLAY"})
    if case in ("interrupt", "lost_ack", "before_commit"):
        no_reopen(installed / "preview" / "launch.py", work, len(rows))
    return dict(status=emitted[-1]["status"], reason=emitted[-1]["reason"], exit_code=rc,
                primary_calls=len(calls[:1]), alternate_calls=len(calls[1:]), echoes=len(echoes),
                result_rows=int("result" in rows), result_boundary=boundary)


def fallback_cases(installed, scratch):
    launch = installed / "preview" / "launch.py"
    with TemporaryDirectory(prefix="f028-", dir=scratch) as tmp:
        root = Path(tmp).resolve()
        prior, rows = fallback_pipe(launch, root, "success")
        for case in ("cancel", "first_again", "prefill"):
            fallback_pipe(launch, root, case, prior)
        unused = root / "unused"
        bad = subprocess.run(app_args(launch, "handoff-review", "--work", unused, "--fallback", "--fallback"),
                             cwd=root, input=b"CANCEL\n", capture_output=True, env=clean_environment(), timeout=12)
        need(bad.returncode != 0 and not unused.exists(), "REVIEW_FALLBACK_DUPLICATE_FLAG")
        counters = {case: observed_fallback(installed, root, case)
                    for case in ("success", "late", "revoked", "interrupt", "lost_ack",
                                 "before_commit", "wrong_ack", "result_expired", "result_revoked",
                                 "lost_expired", "lost_revoked")}
        return dict(status="INSTALLED_W09_BOUNDED_FALLBACK_PASS",
                    result_readback="INSTALLED_W09_RETAINED_OUTCOME_033",
                    result_boundary_scope="INSTALLED_MODULE_INJECTION_SAME_IO_ERROR_BEFORE_OR_AFTER_SUBMIT",
                    comparison="FIXED_SYNTHETIC_LOGICAL_STATE_AT_BOUNDARY_AND_AFTER_RETURN_NOT_OS_TELEMETRY",
                    actual_pipe=["two_fresh_confirmations", "second_cancel", "first_again_denied",
                                 "prefilled_old_alternate_denied", "duplicate_flag_denied"],
                    actual_pipe_retained_phase_sha256={p: pin(wire(rows[p])) for p in F_STEPS},
                    actual_pipe_first_code=rows["no-effect"]["error"]["code"],
                    actual_pipe_original_visible_before_both_choices=True,
                    installed_w06_four_source_bound_records_and_one_unchanged_w05_request=True,
                    installed_module_counters_and_faults=counters, retained_directory_reexecution=False,
                    synthetic_only=True, release=False, formal_acceptance=False, w04_settlement="not_proven")


def main(installed, scratch, candidate, bundle):
    installed, scratch = verify(installed,scratch,candidate,bundle)
    old, faults = new_installed_fixtures(installed,scratch)
    return {"status":"INSTALLED_W12_INTERACTIVE_HANDOFF_REVIEW_PASS",
            "candidate_commit":candidate,"bundle_sha256":bundle,
            "prerequisites":"DIGEST_VERIFIED_INSTALL_ORDINARY_USER",
            "actual_pipe_confirmation_after_flushed_pending_state":True,
            "installed_route_gate_049":"EXACT_PUBLIC_DECISION_AND_PREFLIGHT_ZERO_EFFECT",
            "controlled_live_observation_changes_not_external_provider":True,
            "actual_source_drift_denied_before_workspace":True,
            "actual_legacy_verbs_stdin_closed_at_launcher_boundary":old,
            "actual_new_process_inputs":["CANCEL","EOF","open_pipe_real_timeout","generic_yes","stale","non_ascii",
                                         "oversized","exact_CRLF_after_display"],
            "installed_fixture_internal_counter_and_fault_cases":faults,
            "fallback":fallback_cases(installed, scratch),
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
