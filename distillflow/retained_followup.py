"""Separate, time-limited review of ONE fixed public historical fixture.

Use only an operator-controlled dedicated 022 workspace and a separate private
output. No provider, current-source assertion, project permission, or resume.
The two prior pins identify scope; they are not permission to read it.
"""
from contextlib import contextmanager
from hmac import compare_digest
import json
import math
import os
from pathlib import Path

from . import edit_cli as edit
from . import handoff_review_cli as ui
from ._ollama import digest, require, wire
from .edit_intent_preflight import edit_intent_sha256, valid_edit_intent_pin


_OLD = "\ufeff  按原样保留，先检查函数。\r\n"
_NEW = "Goal: 检查另外的示例\r\nRequirement: Do 检查\r\nSuggestion: 保留"
_MAIN = b"def bump(n):\n    return n - 1\n"
_PROJECT = "fixture-edit-binding-022"


@contextmanager
def _single_delivery(engine, pin, proof):
    """Narrow R30 before its regular full audit; never supply alternative data.

    Only a trusted, currently readable dedicated store, not hostile storage.
    Keep the original no-write/no-delete handle AND a R30 read transaction
    across all ordinary RECOVERY opens. Both must close before publication.
    """
    path = engine.local_path(pin.database)
    engine.check_sidecars(path, True)
    with engine.held(path):
        with engine.database(pin.database, pin.project, pin.store) as (db, store):
            require(db.in_transaction and store == pin.store
                    and db.execute("PRAGMA query_only").fetchone() == (1,)
                    and db.execute("PRAGMA application_id").fetchone() == (engine.APP_ID,)
                    and db.execute("PRAGMA user_version").fetchone() == (301,), "STORE_FORMAT")
            schema = [(name, "table" if name in engine.TABLES else "trigger", sql)
                      for name, sql in engine.SCHEMA.items()]
            rows = db.execute("SELECT name,type,sql FROM main.sqlite_schema "
                              "WHERE sql IS NOT NULL").fetchmany(len(schema) + 1)
            require(sorted(rows) == sorted(schema), "STORE_SCHEMA")
            require(db.execute("SELECT singleton,version,project,store FROM main.identity LIMIT 2")
                    .fetchall() == [(1, engine.VERSION, pin.project, store)], "STORE_ID")
            # Metadata only. Even an additional reservation, unmatched delivery
            # or extra payload denies before FilePersonal's first full audit.
            task = proof["task"]
            require(db.execute("SELECT task,sha,size FROM main.requests LIMIT 2").fetchall()
                    == [(task, digest(_MAIN), len(_MAIN))]
                    and db.execute("SELECT task,nonce FROM main.reservations LIMIT 2").fetchall()
                    == [(task, proof["receipt"]["reservation"])]
                    and db.execute("SELECT task FROM main.payloads LIMIT 2").fetchall() == [(task,)]
                    and db.execute("SELECT task,checksum FROM main.receipts LIMIT 2").fetchall()
                    == [(task, proof["receipt_sha256"])], "DEDICATED_STORE")
            yield
            require(db.in_transaction, "STORE_WINDOW")
        engine.check_sidecars(path, True)


def _confirm(display, binding):
    """One fresh challenge. The operator supplied the new raw task separately."""
    nonce = ui._fresh_challenge()
    require(valid_edit_intent_pin(nonce), "CHALLENGE")
    start = ui._now()
    end = start + ui._INPUT_SECONDS
    last = start

    def current():
        nonlocal last
        now = ui._now()
        require(math.isfinite(now) and start <= last <= now < end, "CONSENT_EXPIRED")
        last = now
        return end - now

    scope = digest(wire(["DF.RetainedPublicReview/1", display, binding, nonce, start, end]))
    answer = "CONFIRM RETAINED " + scope + " " + nonce
    ui._emit(dict(display, confirm=answer))
    given = ui._read_line(current())
    require(type(given) is bytes and compare_digest(given, answer.encode("ascii")), "NO_CONSENT")
    current()
    return current


def _compile(pin, entries, manifest, task):
    files = edit.FilePersonal(pin, principal_id=pin.principal_id, project_id=pin.project_id,
                              mode=edit.FileMode.RECOVERY)
    with edit.LocalContext.open(files, retained_installation=pin, entries=entries,
                                expected_manifest_sha256=manifest) as view:
        editor = edit.CodeEdit(view)
        plan = editor.prepare(task=task, allowed=("main.py",), target="main.py", symbol="bump")
        preview = editor.preview(plan)
        require(plan.source_sha256 == digest(_MAIN) and plan.target == "main.py"
                and plan.symbol == "bump" and tuple(plan.selection) == (("main.py", 0, len(_MAIN)),)
                and preview.request_sha256 == digest(preview.payload), "REVIEW_SCOPE")
        raw = preview.payload.decode("utf-8")
        content = json.loads(raw)["messages"][0]["content"]
        require(("--- Task ---\n" + task + "\nEdit only the body of top-level function bump in main.py.")
                in content, "REVIEW_TASK")
        return dict(status="RETAINED_REVIEW", historical_snapshot=True, synthetic_only=True,
                    current_source_checked=False, authorized_dispatch=False, release=False,
                    target=plan.target, symbol=plan.symbol, source_sha256=plan.source_sha256,
                    manifest_sha256=manifest, request_sha256=preview.request_sha256, request_utf8=raw)


def run(args):
    """Called only for the strict, separate preview switch group."""
    require(os.name == "nt" and args.action == "preview" and args.context == "advised"
            and not any((args.ledger, args.attempt_key, args.approve_public_request))
            and valid_edit_intent_pin(args.manifest_sha256)
            and valid_edit_intent_pin(args.expected_edit_intent_sha256), "RETAINED_MODE")
    import ctypes
    require(not ctypes.WinDLL("shell32", use_last_error=True).IsUserAnAdmin(), "ORDINARY_USER")
    manifest, prior = args.manifest_sha256, args.expected_edit_intent_sha256
    task = args.retained_followup_task
    require(task == _NEW, "PUBLIC_TASK")
    spec_path = edit._path(args.spec, ".json")
    out = edit._path(args.out, ".json", new=True)
    installed = Path(__file__).resolve().parents[1]
    root = spec_path.parent
    require(spec_path.name == "edit-spec.json" and not root.is_relative_to(installed)
            and not installed.is_relative_to(root) and not out.is_relative_to(root)
            and not out.is_relative_to(installed), "WORK_ROOT")
    edit._require_new_intent_output(out)
    engine = edit._engine()
    # Only the explicitly selected, fixed-name specification may be read here.
    # Deny writes/deletes during the prompt and consumption. Do not open the DB.
    with engine.held(spec_path):
        spec, pin, entries = edit._catalog_inputs(args)
        require(pin.principal_id == "operator" and pin.project_id == _PROJECT
                and pin.database == str(root / "local.p30db")
                and len(entries) == 1 and entries[0].label == "main.py" and entries[0].previous is None
                and spec["task"] == _OLD and spec["target"] == "main.py"
                and spec["symbol"] == "bump" and not spec["required"], "HISTORICAL_SCOPE")
        proof = spec["files"]["main.py"]
        require(proof["expected_sha256"] == digest(_MAIN)
                and proof["expected_bytes"] == len(_MAIN), "PUBLIC_SOURCE")
        edit._preview_accept(spec, pin, manifest_pin=manifest, expected_intent=prior)
        candidate = dict(spec, task=task)
        edit._preview_accept(candidate, pin)
        new_pin = edit_intent_sha256(candidate, manifest)
        require(new_pin != prior, "SAME_INTENT")
        display = dict(status="RETAINED_CONFIRMATION_REQUIRED", task=task,
                       timeout_seconds=ui._INPUT_SECONDS, historical_snapshot=True,
                       project=pin.project_id, principal=pin.principal_id,
                       target="main.py", symbol="bump", source_sha256=digest(_MAIN),
                       manifest_sha256=manifest, previous_intent_sha256=prior,
                       intent_sha256=new_pin, receipt_sha256=proof["receipt_sha256"],
                       output_path_sha256=digest(str(out).encode("utf-8")),
                       operation="READ_AND_AUDIT_DEDICATED_RETAINED_SAMPLE_ONCE_FOR_LOCAL_REVIEW",
                       current_source_checked=False, authorized_dispatch=False, release=False,
                       synthetic_only=True, notice="仅审计留存样例，生成新任务的本地审阅件。未核当前源码，不发送、不应用。")
        binding = [str(spec_path), pin.database, pin.store, proof["task"], str(out)]
        current = _confirm(display, binding)
        edit._require_new_intent_output(out)
        current()
        with _single_delivery(engine, pin, proof):
            current()
            record = _compile(pin, entries, manifest, task)
            current()
        require(edit.manifest_sha256(pin, entries) == manifest
                and edit_intent_sha256(spec, manifest) == prior
                and edit_intent_sha256(candidate, manifest) == new_pin, "REVIEW_CHANGED")
        record.update(previous_intent_sha256=prior, intent_sha256=new_pin)
    # A partial or lost write is not permission to retry. Never overwrite.
    require(edit._path(str(out), ".json", new=True) == out, "OUTPUT_CHANGED")
    edit._require_new_intent_output(out)
    current()
    with out.open("xb") as stream:
        artifact = edit._save(stream, record)
    current()
    ui._emit(dict(status="RETAINED_REVIEW", request_sha256=record["request_sha256"],
                  artifact_sha256=artifact, intent_sha256=new_pin, authorized_dispatch=False,
                  historical_snapshot=True, release=False, synthetic_only=True))
    return 0
