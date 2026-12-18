"""077: capture only each actual installed terminal result, then read it without its DB."""
from contextlib import ExitStack, redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import traceback
from unittest.mock import patch


OLD = runpy.run_path(str(Path(__file__).with_name("check_personal_cloud_handoff_review.py")))
need, pin, wire = (OLD[name] for name in ("need", "pin", "wire"))
verify, exact, entries = (OLD[name] for name in ("verify", "exact", "fixture_entries"))
live, app_args, clean_env = (OLD[name] for name in ("live", "app_args", "clean_environment"))
PUBLIC = OLD["PUBLIC"]
TASK = OLD["TASK"]
DISCLOSURE = "result_output"
EXTRA_DISCLOSURE = "BOUNDED_TERMINAL_RECEIPT"
TERMINAL_KEYS = {
    "schema", "status", "reason", "synthetic_only", "release", "task", "source",
    "destination", "cost_units", "task_original", "source_sha256", "request_sha256",
    "result_sha256", "result_text", "result_kind", "claim_sha256", "next_action",
}


def pending(line):
    need(line is not None, "REVIEW_077_NO_FLUSHED_PENDING_STATE")
    row = exact(line)
    need(row.pop(DISCLOSURE, None) == EXTRA_DISCLOSURE, "REVIEW_077_NO_RESULT_DISCLOSURE")
    return OLD["expect_start"](row)


def literal_line(raw):
    need(type(raw) is bytes and 0 < len(raw) <= 4096 and raw.isascii()
         and raw.endswith(b"\n") and b"\n" not in raw[:-1] and b"\r" not in raw,
         "REVIEW_077_NOT_ONE_RAW_ASCII_LF_LINE")
    return exact(raw)


def safe_claim(value):
    return type(value) is str and re.fullmatch(r"[a-f0-9]{64}", value) is not None


def interactive(launcher, root, case):
    work = root / ("produce-" + case)
    with live(app_args(launcher, "handoff-review", "--work", work, "--include-result"),
              root) as (proc, events, diagnostics):
        prompt_line = events.get(timeout=15)
        challenge = pending(prompt_line)
        del prompt_line
        stage_pin, challenge_nonce = challenge.split()[2:]
        before = entries(work)
        need(set(before) == {"stage"} and pin(wire(before["stage"])) == stage_pin,
             "REVIEW_077_EFFECT_BEFORE_CONFIRMED")
        approved = case in ("one", "two")
        command = challenge.encode("ascii") if approved else {
            "cancel": b"CANCEL", "invalid": b"yes",
        }[case]
        proc.stdin.write(command + b"\n")
        proc.stdin.flush()
        proc.stdin.close()
        del command, challenge
        terminal = events.get(timeout=15)
        need(terminal is not None and events.get(timeout=5) is None
             and proc.wait(timeout=5) == (2 if case == "invalid" else 0)
             and diagnostics.get(timeout=5) == b"", "REVIEW_077_PRODUCER_EXIT_OR_EXTRA_OUTPUT")
    after = entries(work)
    need(after["stage"] == before["stage"], "REVIEW_077_STAGE_CHANGED")
    row = literal_line(terminal)
    if not approved:
        need(set(after) == {"stage"}, "REVIEW_077_UNCONFIRMED_EFFECT")
        OLD["expect_result"](row, "CANCELLED" if case == "cancel" else "UNAVAILABLE",
                             {"NOT_CONFIRMED"} if case == "cancel" else {"CONFIRMATION_REJECTED"})
        return {"status": row["status"], "result_rows": 0}
    need(set(after) == {"stage", "claim", "result"} and set(row) == TERMINAL_KEYS,
         "REVIEW_077_WRONG_RESULT_SHAPE_OR_DURABLE_EFFECT")
    claim, actual = after["claim"], after["result"]
    need(row["status"] == "FIXTURE_CONTINUED" and row["synthetic_only"] is True
         and row["release"] is False and safe_claim(row["claim_sha256"])
         and row["claim_sha256"] == pin(wire(claim)) == actual["claim_sha256"]
         and row["result_sha256"] == actual["result_sha256"]
         and actual["request_sha256"] == before["stage"]["destination_request"]
         and actual["stage_sha256"] == stage_pin and actual["source_sha256"] == pin(PUBLIC),
         "REVIEW_077_RESULT_NOT_THE_RETAINED_OCCURRENCE")
    forbidden = [challenge_nonce, OLD["OWNER"], claim["contender"], claim["approval_sha256"],
                 actual["route_receipt"], str(work), "fixture.sqlite"]
    need(all(secret.encode("ascii") not in terminal for secret in forbidden[:-2])
         and all(secret.encode("utf-8") not in terminal for secret in forbidden[-2:])
         and b"CONFIRM SYNTHETIC_ECHO" not in terminal, "REVIEW_077_NONPUBLIC_FIELD_IN_SAFE_RESULT")
    need(row["schema"] == "DF.PUBLIC.W09.HANDOFF.RESULT/1"
         and row["reason"] == "CONFIRMED_SYNTHETIC_ECHO" and row["task"] == TASK
         and row["source"] == OLD["STAGE_FIELDS"]["source"]
         and row["destination"] == OLD["STAGE_FIELDS"]["destination"]
         and type(row["cost_units"]) is int and row["cost_units"] == 0
         and row["source_sha256"] == actual["source_sha256"]
         and row["request_sha256"] == actual["request_sha256"]
         and row["task_original"] == PUBLIC.decode("ascii")
         and row["result_kind"] == "FIXED_REQUEST_TEXT_ECHO_PROJECTION"
         and row["next_action"] == "REVIEW_ONLY_NO_REPLAY" and type(row["result_text"]) is str,
         "REVIEW_077_UNEXPECTED_PUBLIC_PROJECTION")
    projected = row["result_text"].encode("ascii")
    public_ir = exact(projected)
    need(wire(public_ir) == projected and pin(projected) == row["result_sha256"]
         == before["stage"]["intent_sha256"] and public_ir["task_id"] == TASK
         and public_ir["source_sha256"] == pin(PUBLIC)
         and public_ir["records"] == [{"role": "goal",
               "text": PUBLIC[6:-1].decode("ascii"), "ranges": [[6, len(PUBLIC) - 1]]}]
         and public_ir["ambiguities"] == [], "REVIEW_077_PROJECTED_ECHO_NOT_W06_BYTES")
    return terminal, row, actual, work


def inventories(*roots):
    # Bounded disposable roots + candidate installation. Product-wide OS telemetry is not inferred.
    def inventory(root):
        return {str(p.relative_to(root)): ("SYMLINK" if p.is_symlink() else
                                           pin(p.read_bytes()) if p.is_file() else "DIR")
                for p in sorted(root.rglob("*"))}
    return [inventory(root) for root in roots]


def read_once(launch, cwd, installed, produced_work, file, file_pin, claim_pin, *, expect_match):
    before = inventories(cwd, installed)
    need(not any(p.exists() for p in produced_work), "REVIEW_077_OLD_FIXTURE_PATH_AVAILABLE")
    result = subprocess.run(
        app_args(launch, "handoff-review", "--result-file", file,
                 "--result-sha256", file_pin, "--claim-sha256", claim_pin),
        cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, env=clean_env(), timeout=15)
    need(inventories(cwd, installed) == before and not any(p.exists() for p in produced_work)
         and result.stderr == b"", "REVIEW_077_READER_MUTATION_OR_DIAGNOSTICS")
    value = literal_line(result.stdout)
    if expect_match:
        need(result.returncode == 0 and value.get("content") == "MATCH"
             and value.get("provenance") == "UNVERIFIED" and value.get("status") == "HANDOFF_RESULT_REVIEW"
             and value.get("result_file_sha256") == file_pin,
             "REVIEW_077_READER_FALSE_NEGATIVE")
    else:
        need(result.returncode == 2 and value.get("status") == "HOLD"
             and value.get("release") is False and value.get("content") != "MATCH"
             and "result" not in value and "request" not in value,
             "REVIEW_077_READER_FALSE_POSITIVE")
    return value


def controlled(installed, root, case):
    """Same installed module and real Echo; inject only uncertainty or unavailable stdout."""
    sys.path.insert(0, str(installed))
    try:
        from distillflow import channels, handoff_review_cli as ui, state
    finally:
        sys.path.pop(0)
    for module in (channels, ui, state):
        member = installed / "distillflow" / (module.__name__.split(".")[-1] + ".py")
        need(Path(module.__file__).resolve(strict=True) == member, "REVIEW_077_NOT_INSTALLED_INJECTION")
    work = root / ("controlled-" + case)
    current, output, checkpoint = [], [], []
    actual, echo, submit = ui.handoff.continue_fixture, channels.EchoFixture.echo, state.State.submit

    def read(wait):
        need(0 < wait <= 30 and len(output) == 1 and set(entries(work)) == {"stage"},
             "REVIEW_077_CONTROL_NOT_PENDING")
        return pending((json.dumps(output[0], sort_keys=True) + "\n").encode("ascii")).encode("ascii")

    def continuation(*a, **kw):
        outcome = actual(*a, **kw)
        need(outcome["status"] == "FIXTURE_CONTINUED" and not checkpoint,
             "REVIEW_077_CONTROL_NO_REAL_SUCCESS_OR_REPEAT")
        checkpoint.append(entries(work))
        if case == "postcall_uncertain":
            raise OSError("synthetic loss after completed call")
        if case == "access_revoked":
            a[0].authority.set_grant(a[1], read=False, write=False)
        return outcome

    def display(row):
        output.append(dict(row))
        if case == "terminal_stdout_lost" and row.get("status") != "SUSPENDED":
            raise OSError("synthetic closed terminal consumer")

    with ExitStack() as stack:
        for obj, method, fn in ((ui, "_emit", display), (ui, "_read_line", read),
                               (ui.handoff, "continue_fixture", continuation)):
            stack.enter_context(patch.object(obj, method, side_effect=fn))
        exact_echo = stack.enter_context(patch.object(channels.EchoFixture, "echo",
                                                     autospec=True, side_effect=echo))
        writes = stack.enter_context(patch.object(state.State, "submit",
                                                  autospec=True, side_effect=submit))
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            rc = ui.main(["--work", str(work), "--include-result"], installed_root=installed)
        current.extend(call.args[2].command_id for call in writes.call_args_list)
        evaluations = exact_echo.call_count
    need(rc == 2 and not stdout.getvalue() and not stderr.getvalue() and len(output) == 2
         and evaluations == len(checkpoint) == 1
         and current == [OLD["ARTIFACT"], *[f"w09-fixture:{TASK}:{p}"
                                          for p in ("stage", "claim", "result")]]
         and entries(work) == checkpoint[0], "REVIEW_077_CONTROL_REPLAYED_OR_CHANGED_EFFECT")
    terminal = output[-1]
    if case != "terminal_stdout_lost":
        OLD["expect_result"](terminal, "UNKNOWN", {"CONTINUATION_UNCONFIRMED"})
    else:
        need(terminal.get("status") == "FIXTURE_CONTINUED" and terminal.get("release") is False,
             "REVIEW_077_WRONG_LOST_TERMINAL")
    return {"terminal_emit_attempts": 1, "observed_echo_evaluations": evaluations,
            "retained_result_rows": 1, "exit_code": rc,
            "terminal_status_attempted": terminal["status"], "replayed": False}


def main(installed, scratch, candidate, bundle):
    installed, scratch = verify(installed, scratch, candidate, bundle)
    launch = installed / "preview" / "launch.py"
    with TemporaryDirectory(prefix="w09-077-", dir=scratch) as temp:
        root = Path(temp).resolve()
        control = {case: interactive(launch, root, case) for case in ("cancel", "invalid")}
        for name in control:
            shutil.rmtree(root / ("produce-" + name))
        one, two = (interactive(launch, root, case) for case in ("one", "two"))
        left, right = one[1], two[1]
        need(left["claim_sha256"] != right["claim_sha256"]
             and left["result_sha256"] == right["result_sha256"]
             and one[2]["stage_sha256"] == two[2]["stage_sha256"]
             and one[2]["request_sha256"] == two[2]["request_sha256"] and one[0] != two[0],
             "REVIEW_077_OCCURRENCES_NOT_DISTINCT_SAME_BODY")
        for produced in (one, two):
            rerun = subprocess.run(app_args(launch, "handoff-review", "--work", produced[3],
                                            "--include-result"), cwd=root, stdin=subprocess.DEVNULL,
                                   capture_output=True, env=clean_env(), timeout=15)
            need(rerun.returncode == 2 and "claim_sha256" not in literal_line(rerun.stdout)
                 and rerun.stderr == b"" and entries(produced[3])["result"] == produced[2],
                 "REVIEW_077_EXISTING_WORK_REPLAYED")
        isolated = root / "reader-current-work"
        isolated.mkdir()
        first, second = isolated / "one.json", isolated / "two.json"
        first.write_bytes(one[0])
        second.write_bytes(two[0])
        # Remove complete producer directories (SQLite and any sidecars) before all product reads.
        old_dirs = (one[3], two[3])
        for work in old_dirs:
            shutil.rmtree(work)
        need(not any(root.rglob(OLD["DB"] + "*")), "REVIEW_077_OLD_DATABASE_STILL_PRESENT")
        file_pins = pin(first.read_bytes()), pin(second.read_bytes())
        claim_pins = one[2]["claim_sha256"], two[2]["claim_sha256"]
        need(file_pins == (pin(one[0]), pin(two[0])), "REVIEW_077_COPY_CHANGED_TERMINAL_BYTES")
        need(all(map(safe_claim, (*file_pins, *claim_pins))), "REVIEW_077_INVALID_EXTERNAL_PINS")

        def read(file, file_pin, occurrence, *, ok=False):
            # Watch both the isolated reader's cwd and sibling scratch files; no old DB exists.
            baseline = inventories(root)
            value = read_once(launch, isolated, installed, old_dirs, file, file_pin,
                              occurrence, expect_match=ok)
            need(baseline == inventories(root), "REVIEW_077_READER_CHANGED_SIBLING")
            return value

        first_match = read(first, file_pins[0], claim_pins[0], ok=True)
        confused = read(second, file_pins[1], claim_pins[0])
        second_match = read(second, file_pins[1], claim_pins[1], ok=True)
        need(first_match["result"] == left and second_match["result"] == right,
             "REVIEW_077_READER_CHANGED_SAFE_RESULT")
        read(first, file_pins[1], claim_pins[0])
        read(first, file_pins[0], "invalid-pin")
        read(isolated / "absent.json", file_pins[0], claim_pins[0])
        tampered = isolated / "wrong-digest.json"
        wrong = dict(left, result_sha256="0" * 64)
        tampered.write_bytes(json.dumps(wrong, sort_keys=True).encode("ascii") + b"\n")
        read(tampered, pin(tampered.read_bytes()), claim_pins[0])
        bad_forms = {
            "crlf": one[0][:-1] + b"\r\n", "no-lf": one[0][:-1],
            "trailing-blank": one[0] + b"\n", "noncanonical": b" " + one[0],
            "duplicate": b'{"claim_sha256":"' + claim_pins[0].encode("ascii")
                         + b'",' + one[0][1:],
        }
        for label, data in bad_forms.items():
            refusal = isolated / (label + ".json")
            refusal.write_bytes(data)
            read(refusal, pin(data), claim_pins[0])
        scopes = {name: controlled(installed, root, name) for name in
                  ("postcall_uncertain", "access_revoked", "terminal_stdout_lost")}

    return dict(status="INSTALLED_W09_CONFIRMED_HANDOFF_RESULT_READBACK_PASS_077",
                candidate_commit=candidate, bundle_sha256=bundle, fresh_producer_count=2,
                fresh_reader_match_count=2, exact_second_file_for_first_claim=confused["status"],
                original_databases_unavailable=True, reader_mutation_observed=False,
                reader_mutation_scope="ISOLATED_READER_SCRATCH_AND_CANDIDATE_BYTES_AND_PATHS",
                safe_terminal_only_saved=True, manual_inputs_retained=False,
                genuine_terminal_file_sha256=list(file_pins),
                genuine_claim_sha256=list(claim_pins), same_body_sha256=left["result_sha256"],
                same_public_w06_request_sha256=one[2]["request_sha256"],
                native_observation="ONE_COMMITTED_CLAIM_AND_RESULT_PER_PRODUCER_NOT_OS_TELEMETRY",
                native_refusals=control, correctly_repinned_malformed_forms=sorted(bad_forms),
                wrong_file_pin_refused=True, invalid_claim_pin_refused=True, missing_file_refused=True,
                correctly_repinned_incorrect_result_refused=True,
                existing_producer_workspace_refused=True, controlled_uncertainty=scopes,
                content="MATCH", provenance="UNVERIFIED", real_provider_called=False,
                cross_process_authority=False, owner_machine="not_run",
                formal_acceptance=False, release=False)


if __name__ == "__main__":
    try:
        print(json.dumps(main(*sys.argv[1:]), sort_keys=True))
    except Exception as exc:
        category = exc.args[0] if type(exc) is RuntimeError and exc.args else None
        if not isinstance(category, str) or not re.fullmatch(r"REVIEW_[A-Z_0-9]{4,70}", category):
            line = next((f.lineno for f in reversed(traceback.extract_tb(exc.__traceback__))
                         if f.filename == __file__), 0)
            category = f"REVIEW_077_WITNESS_LINE_{line}"
        print(json.dumps({"status": "HOLD", "reason": category, "release": False}, sort_keys=True))
        raise SystemExit(2)
