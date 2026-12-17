"""Independent W09 precise-record installed proof using public fixtures only."""
import ast
from collections import Counter
from contextlib import closing
from hashlib import sha1, sha256
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
from tempfile import TemporaryDirectory
from types import ModuleType
from unittest.mock import patch

BASELINE_SHA = "56064c07f3c3b056b1347db2f7d0988b3a58d03f"
BASELINE_BLOB = "b62da780e286b759b108491f0b82c09da2884358"
COMMIT_CHECK_BASELINE = "efc84de44a318dab599604f74bc90b146e7fc723"
COMMIT_CHECK_BLOB = "9d4aeaaceb446ecdb3053a43c0d383ea8f798d43"
OWNER = "fixture-owner-012"
PUBLIC = b"Goal: Continue the synthetic handoff.\n"
ARTIFACT = "fixture-named-source-012"
OTHER = "fixture-unrelated-012"
TASK = "fixture-selected-012"
OTHER_TASK = "fixture-unselected-012"
PROJECT = "fixture-project-012"
STAGES = ("stage", "claim", "result")
REC_COLS = {("record", f) for f in ("project", "category", "id", "body")}
COM_COLS = {("command", f) for f in ("project", "principal", "id", "request_hash", "result")}
ART_COLS = {("artifact", f) for f in ("project", "id", "digest", "bytes")}


def need(ok, tag):
    if not ok:
        raise RuntimeError(tag)


def pin(body):
    return sha256(body).hexdigest()


def frozen(db):
    return (tuple((p.name, pin(p.read_bytes())) for p in
                  (db.path, Path(str(db.path) + "-wal")) if p.exists()),
            db._db.total_changes, db._db.in_transaction, db._water())


def record_keys():
    return [f"w09-fixture:{TASK}:{at}" for at in STAGES]


def watch(db, call, *, project=PROJECT, principal=OWNER, record=False, artifact=False, error=None):
    """Fixture-only trace. Guard table/column access and inspect literal binds."""
    con = db._db
    statements, authz = [], []
    allowed = (REC_COLS | COM_COLS if record else set()) | (ART_COLS if artifact else set())
    before = frozen(db)
    need(before[2] is False, "UNEXPECTED_FIXTURE_TRANSACTION")

    def permit(action, table, column, source, trigger):
        authz.append((action, table, column, source, trigger))
        if action == sqlite3.SQLITE_SELECT:
            return sqlite3.SQLITE_OK
        if action == sqlite3.SQLITE_FUNCTION and record and column in ("length", "typeof") and not trigger:
            return sqlite3.SQLITE_OK
        if action == sqlite3.SQLITE_READ and (table, column) in allowed and source == "main" and not trigger:
            return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY

    con.set_trace_callback(statements.append)
    con.set_authorizer(permit)
    error_recorded = None
    out = None
    try:
        try:
            out = call()
        except (_StateError, _HandoffDenied) as exc:
            error_recorded = (type(exc), str(exc))
        except sqlite3.DatabaseError:
            raise RuntimeError("PRECISE_W09_READ_TOUCHED_UNRELATED_SQL") from None
    finally:
        con.set_authorizer(None)
        con.set_trace_callback(None)

    need(error_recorded == error, "UNEXPECTED_W09_REVIEW_OUTCOME")
    need(before == frozen(db), "W09_READ_CHANGED_PERSISTENT_STATE")
    need(len(statements) == int(record) + int(artifact), "W09_READ_WRONG_STATEMENT_COUNT")
    need({(table, col) for action, table, col, _, _ in authz
          if action == sqlite3.SQLITE_READ} == allowed, "W09_READ_WRONG_COLUMNS")
    for statement in statements:
        low = " ".join(statement.lower().split())
        need(low.startswith(("select ", "with wanted")) and "'" + project + "'" in low
             and OTHER not in low and OTHER_TASK not in low, "W09_QUERY_NOT_BOUND_TO_SCOPE")
        if low.startswith("with wanted"):
            expected = Counter([*record_keys(), project, project, principal, "history", "blob", "blob", "text"])
            need(record and " left join record " in low and " left join command " in low and
                 "c.principal='" + principal + "'" in low and
                 "r.id=wanted.id" in low and "c.id=wanted.id" in low and
                 "case when c.id is not null" in low and
                 Counter(re.findall(r"'([^']*)'", statement)) == expected,
                 "W09_HISTORY_QUERY_NOT_BOUND_TO_EXACT_KEYS")
        elif " from artifact " in low:
            need(artifact and " where " in low and
                 set(re.findall(r"'([^']*)'", statement)) == {project, ARTIFACT},
                 "W09_ARTIFACT_QUERY_NOT_BOUND_TO_EXACT_SOURCE")
        else:
            raise RuntimeError("UNRECOGNIZED_W09_STATEMENT")
    return out


def gitblob(raw):
    return sha1(f"blob {len(raw)}\0".encode("ascii") + raw, usedforsecurity=False).hexdigest()


def historical_commit_reader(path, state):
    raw = path.read_bytes()
    need(gitblob(raw) == COMMIT_CHECK_BLOB, "HISTORICAL_COMMIT_METHOD_SOURCE_DRIFT")
    tree = ast.parse(raw, str(path))
    classes = [node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "State"]
    need(len(classes) == 1, "HISTORICAL_COMMIT_STATE_CLASS")
    found = [node for node in classes[0].body if isinstance(node, ast.FunctionDef)
             and node.name == "_w09_history_records"]
    need(len(found) == 1, "HISTORICAL_EXACT_COMMIT_METHOD")
    scope = dict(vars(state))
    exec(compile(ast.Module(body=found, type_ignores=[]), str(path), "exec"), scope)
    return raw, scope["_w09_history_records"]


def main(installed, scratch, candidate, bundle_hash, baseline, historical_state):
    need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode and
         (os.name == "nt" or (sys.platform.startswith("linux") and os.geteuid() != 0)),
         "FIXTURE_ISOLATED_ORDINARY_REQUIRED")
    installed = installed.resolve(strict=True)
    scratch = scratch.resolve(strict=True)
    need(installed.is_dir() and scratch.is_dir() and installed != scratch and
         installed not in scratch.parents, "FIXTURE_INSTALL_SCOPE")
    need(re.fullmatch(r"[a-f0-9]{40}", candidate) and re.fullmatch(r"[a-f0-9]{64}", bundle_hash),
         "FIXTURE_PINS")
    rec = json.loads((installed / "bundle-manifest.json").read_bytes())
    prov = (installed / "SOURCE-PROVENANCE.json").read_bytes()
    checks = rec["package"]["files"]
    need(rec["sha256"] == bundle_hash and json.loads(prov)["candidate_commit"] == candidate
         and pin(prov) == checks["SOURCE-PROVENANCE.json"], "FIXTURE_INSTALL_BINDING")
    names = ("fixture_handoff", "channels", "intent", "state", "contracts", "workspace", "__init__")
    for name in names:
        member = f"distillflow/{name}.py"
        need(pin((installed / member).read_bytes()) == checks[member], "FIXTURE_SOURCE_DRIFT")

    old = baseline.read_bytes()
    old_blob = gitblob(old)
    need(old_blob == BASELINE_BLOB, "FIXED_HISTORICAL_SOURCE_DRIFT")
    sys.path.insert(0, str(installed))
    from distillflow import channels, contracts, fixture_handoff as handoff, state, workspace

    for mod in (channels, contracts, handoff, state, workspace):
        path = installed / "distillflow" / (mod.__name__.rsplit(".", 1)[1] + ".py")
        need(Path(mod.__file__).resolve(strict=True) == path, "FIXTURE_IMPORT_SCOPE")
    global _StateError, _HandoffDenied
    _StateError, _HandoffDenied = state.StateError, handoff.HandoffDenied
    old_w09 = ModuleType("distillflow._w09_pinned_baseline")
    old_w09.__package__ = "distillflow"
    exec(compile(old, str(baseline), "exec"), old_w09.__dict__)
    need(old_w09.State is state.State, "BASELINE_REPLAY_NOT_USING_RETAINED_BROAD_STATE")

    historical_bytes, old_commit_read = historical_commit_reader(historical_state, state)
    owner = state.Session(OWNER, PROJECT)
    same_project_other = state.Session("fixture-other-owner-018", PROJECT)
    other = state.Session(owner.principal_id, "fixture-wrong-project-012")

    def adapter(ch, model):
        return channels.AdapterCapability(ch, model, "1", "1", "fixture-zero", 0, 8192,
                                          ("text_echo", "multiline_text"))

    src, dst = adapter("fixture-src-012", "fixture-alpha-012"), adapter("fixture-dst-012", "fixture-beta-012")
    endpoint = channels.SyntheticEndpoint(dst, channels.Qualification(
        dst.binding(), "supported_and_authorized", "fixture:read-boundary", 1, 20))

    def put(db, identifier, content):
        db.submit(owner, contracts.Command("1", identifier, owner.principal_id, owner.project_id,
                  str(db.revision(owner)), "put_artifact",
                  dict(id=identifier, bytes_hex=content.hex(), content_type="text/plain",
                       source="fixture-public", retention_class="synthetic_local_only")))

    def prepare(db):
        db.create_project(owner)
        put(db, ARTIFACT, PUBLIC)
        put(db, OTHER, b"public fixture unrelated body")
        db.submit(owner, contracts.Command("1", f"w09-fixture:{OTHER_TASK}:stage", owner.principal_id,
                  owner.project_id, str(db.revision(owner)), "put_record",
                  {"category":"history","id":f"w09-fixture:{OTHER_TASK}:stage","body":{"unrelated":True}}))
        return handoff.stage(db, owner, task_id=TASK, source_artifact=ARTIFACT,
                             source_sha256=pin(PUBLIC), source=src, destination=dst)

    def read_pin(staged):
        return dict(task_id=TASK, expected_stage_sha256=staged["stage_sha256"])

    def corrupt(db, name):
        # Fixture-only synthetic corruption after valid API writes. Only a
        # separately named asset's BLOB changes; its previously stored digest remains.
        rows = db._db.execute("SELECT id,digest,bytes FROM artifact WHERE project=? ORDER BY id", (PROJECT,)).fetchall()
        instance = db._water()
        db._db.execute("UPDATE artifact SET bytes=? WHERE project=? AND id=?",
                       (b"deliberate public fixture corruption", PROJECT, name))
        after = dict((a, (b, c)) for a, b, c in db._db.execute(
            "SELECT id,digest,bytes FROM artifact WHERE project=? ORDER BY id", (PROJECT,)).fetchall())
        need(db._water() == instance and set(after) == {row[0] for row in rows}
             and all(after[a][0] == b and (after[a][1] != c if a == name else after[a][1] == c)
                     for a,b,c in rows), "FIXTURE_CORRUPTION_SCOPE")

    def red(db, operation, tag):
        before = frozen(db)
        try:
            operation()
        except state.StateError as exc:
            need(str(exc) == "artifact_corrupt", tag)
        else:
            raise RuntimeError(tag)
        need(frozen(db) == before, "BASELINE_READ_CHANGED_STATE")
        return "artifact_corrupt"

    with TemporaryDirectory(prefix="w09-precise-012-", dir=scratch) as raw:
        root = Path(raw)
        auth = state.FixtureAuthority()
        auth.set_grant(owner, read=True, write=True)
        auth.set_grant(other, read=True, write=True)
        auth.set_grant(same_project_other, read=True, write=True)
        path = root / "fixture.sqlite"
        with closing(state.State(path, auth, create=True)) as db:
            stamped = prepare(db)
            before_damage = handoff.status(db, owner, **read_pin(stamped))
            need(before_damage == {"status":"SUSPENDED","synthetic_only":True,"release":False},
                 "PRE_CORRUPTION_STATE_NOT_SUSPENDED")
            db.create_project(other)
            corrupt(db, OTHER)
        with closing(state.State(path, auth)) as db:
            revision = db.revision(owner)
            with patch.object(channels.SyntheticEndpoint, "_evaluate", autospec=True,
                              side_effect=RuntimeError("UNEXPECTED_W05_EVALUATOR")) as eval_mock:
                old_failure = red(db, lambda: old_w09.status(db, owner, **read_pin(stamped)),
                                  "HISTORICAL_W09_DID_NOT_REPRODUCE_FAILURE")
                full_audit_failure = red(db, lambda: db.read_category(owner, "history"),
                                         "FULL_AUDIT_INCORRECTLY_PASSED")
                good = watch(db, lambda: handoff.status(db, owner, **read_pin(stamped)),
                             record=True, artifact=True)
                need(good == before_damage, "EXACT_W09_ALREADY_AUTHORIZED_STATE_LOST")
                full_after = red(db, lambda: db.read_category(owner, "history"),
                                 "NARROW_OPEN_MASKED_LATER_FULL_AUDIT")
                wrong = dict(task_id=TASK, expected_stage_sha256="0"*64)
                watch(db, lambda: handoff.status(db, owner, **wrong), record=True,
                      error=(handoff.HandoffDenied, "FIXTURE_STAGE_BINDING"))
                watch(db, lambda: handoff.status(db, other, **read_pin(stamped)),
                      project=other.project_id, record=True,
                      error=(handoff.HandoffDenied, "FIXTURE_STAGE_BINDING"))
                watch(db, lambda: handoff.status(db, same_project_other, **read_pin(stamped)),
                      principal=same_project_other.principal_id, record=True,
                      error=(handoff.HandoffDenied, "FIXTURE_STAGE_BINDING"))
                need(db.revision(owner) == revision, "SUSPENDED_READ_CHANGED_REVISION")
                corrupt(db, ARTIFACT)
                watch(db, lambda: handoff.status(db, owner, **read_pin(stamped)), record=True, artifact=True,
                      error=(state.StateError, "artifact_corrupt"))
                auth.set_grant(owner, read=False, write=False)
                watch(db, lambda: handoff.status(db, owner, **read_pin(stamped)),
                      error=(state.StateError, "denied"))
                need(eval_mock.call_count == 0, "STATUS_DISPATCHED_W05")

        claim_auth = state.FixtureAuthority()
        claim_auth.set_grant(owner, read=True, write=True)
        claim_path = root / "claim.sqlite"
        with closing(state.State(claim_path, claim_auth, create=True)) as db:
            staged = prepare(db)
            approval = channels.RouteApproval("fixture:claim-012", staged["request"].binding(),
                                (dst.binding(),), 0, 1, 20, channels.SyntheticRoute.POLICY_REVISION)
            inputs = dict(**read_pin(staged), endpoint=endpoint, approval=approval, now=2)
            # Harness interrupts at the W05 boundary after actual W02 claim commit,
            # so no evaluator runs and no result is written.
            with patch.object(channels.SyntheticRoute, "evaluate",
                              side_effect=RuntimeError("FIXTURE_AFTER_CLAIM")) as stop:
                try:
                    handoff.continue_fixture(db, owner, **inputs)
                except RuntimeError as exc:
                    need(str(exc) == "FIXTURE_AFTER_CLAIM", "FIXTURE_DID_NOT_REACH_CLAIM")
                else:
                    raise RuntimeError("FIXTURE_CLAIM_INTERRUPTION_NOT_EXERCISED")
                need(stop.call_count == 1, "FIXTURE_CLAIM_INTERRUPTION_COUNT")
            corrupt(db, OTHER)
        with closing(state.State(claim_path, claim_auth)) as db:
            revision = db.revision(owner)
            with patch.object(channels.SyntheticRoute, "evaluate",
                              side_effect=RuntimeError("UNEXPECTED_W05_ROUTE")) as replay:
                pending = watch(db, lambda: handoff.status(db, owner, **read_pin(staged)),
                                record=True, artifact=True)
                repeated = watch(db, lambda: handoff.continue_fixture(db, owner, **inputs),
                                 record=True, artifact=True)
                need(pending == repeated == {"status":"HOLD_NO_REPLAY","synthetic_only":True,"release":False}
                     and replay.call_count == 0 and db.revision(owner) == revision,
                     "AMBIGUOUS_CLAIM_REPLAYED_OR_MUTATED")
        paired_auth = state.FixtureAuthority()
        paired_auth.set_grant(owner, read=True, write=True)
        with closing(state.State(root / "commit-018.sqlite", paired_auth, create=True)) as db:
            stage = prepare(db)
            selector = workspace.SelectedHandoff(TASK, stage["stage_sha256"])
            # Confirm stage/claim can legitimately have unrelated commits between them.
            put(db, "fixture-revision-gap-018", b"public intervening artifact")
            approval = channels.RouteApproval("fixture:commit-018", stage["request"].binding(),
                                (dst.binding(),), 0, 1, 20, channels.SyntheticRoute.POLICY_REVISION)
            inputs = dict(**read_pin(stage), endpoint=endpoint, approval=approval, now=2)
            completed = handoff.continue_fixture(db, owner, **inputs)
            need(completed["status"] == "FIXTURE_CONTINUED", "PAIRED_FIXTURE_SETUP_NOT_COMMITTED")
            with patch.object(channels.SyntheticRoute, "evaluate", autospec=True,
                              side_effect=AssertionError("PAIRED_READ_W05")) as route, \
                 patch.object(channels.SyntheticEndpoint, "_evaluate", autospec=True,
                              side_effect=AssertionError("PAIRED_READ_ENDPOINT")) as evaluator:
                positives = watch(db, lambda: handoff.status(db, owner, **read_pin(stage)),
                                  record=True, artifact=True)
                need(positives == completed and watch(db, lambda:
                     handoff.continue_fixture(db, owner, **inputs), record=True, artifact=True)
                     == completed, "LEGITIMATE_REVISION_GAP_OR_REPLAY_REJECTED")
                row_key = (PROJECT, OWNER, record_keys()[-1])
                cmd = db._db.execute("SELECT request_hash,result FROM command "
                                     "WHERE project=? AND principal=? AND id=?", row_key).fetchone()
                need(cmd is not None, "PAIRED_AUDIT_SETUP_RESULT_COMMAND_MISSING")
                result_key = (PROJECT, record_keys()[-1])
                body = db._db.execute("SELECT body FROM record WHERE project=? AND category='history' AND id=?",
                                      result_key).fetchone()[0]
                before_corruption = db._water()
                deleted = db._db.execute("DELETE FROM command WHERE project=? AND principal=? AND id=?", row_key)
                need(deleted.rowcount == 1 and db._water() == before_corruption and
                     db._db.execute("SELECT body FROM record WHERE project=? AND category='history' AND id=?",
                                    result_key).fetchone() == (body,),
                     "PAIRED_CONTROL_DID_NOT_REMOVE_ONLY_OWNER_RESULT_COMMAND")
                frozen_missing = frozen(db)
                with patch.object(state.State, "_w09_history_records", new=old_commit_read):
                    historical_progress = handoff.status(db, owner, **read_pin(stage))
                    historical_workspace = workspace.read_workspace_summary(db, owner, selected_handoff=selector)
                need(historical_progress == completed and historical_workspace ==
                     {"schema_version":"1","handoff_progress":{
                       "status":"FIXTURE_CONTINUED","next_step":"NO_ACTION","synthetic_only":True}},
                     "BASELINE_DID_NOT_REPORT_FALSE_CONTINUED")
                need(frozen(db) == frozen_missing, "BASELINE_018_READ_CHANGED_FIXTURE")

                def refuse_inconsistent(stage_label):
                    expected = (state.StateError, "invalid_w09_history_record")
                    watch(db, lambda: handoff.status(db, owner, **read_pin(stage)), record=True,
                          error=expected)
                    watch(db, lambda: handoff.continue_fixture(db, owner, **inputs), record=True,
                          error=expected)
                    unavailable = watch(db, lambda: workspace.read_workspace_summary(db, owner,
                                             selected_handoff=selector), record=True)
                    need(unavailable == {"schema_version":"1","handoff_progress":{
                         "status":"UNAVAILABLE","next_step":"NONE","synthetic_only":True}},
                         "INCONSISTENCY_STILL_PROJECTED_AS_SUCCESS")
                    return stage_label

                inconsistent = [refuse_inconsistent("result_history_without_owner_command")]
                db._db.execute("INSERT INTO command(project,principal,id,request_hash,result) "
                               "VALUES(?,?,?,?,?)", (*row_key, *cmd))
                db._db.execute("DELETE FROM record WHERE project=? AND category='history' AND id=?", result_key)
                inconsistent.append(refuse_inconsistent("owner_command_without_result_history"))
                db._db.execute("INSERT INTO record(project,category,id,body) VALUES(?,'history',?,?)",
                               (*result_key, body))
                previous_key = (PROJECT, OWNER, record_keys()[1])
                prior_commit, = db._db.execute(
                    "SELECT result FROM command WHERE project=? AND principal=? AND id=?",
                    previous_key).fetchone()
                prior_rev = json.loads(prior_commit)["revision"]
                for invalid_revision in (prior_rev, prior_rev - 1):
                    wrong_receipt = dict(json.loads(cmd[1]), revision=invalid_revision)
                    request = {"kind": "put_record",
                               "payload": {"category": "history", "id": result_key[1], "body": json.loads(body)},
                               "expected_revision": str(invalid_revision - 1)}
                    db._db.execute("UPDATE command SET request_hash=?,result=? "
                                   "WHERE project=? AND principal=? AND id=?",
                                   (state.digest(state.canonical(request)), state.canonical(wrong_receipt), *row_key))
                    inconsistent.append(refuse_inconsistent(
                        "out_of_order_equal_revision" if invalid_revision == prior_rev else "out_of_order_decreasing_revision"))
                db._db.execute("UPDATE command SET request_hash=?,result=? "
                               "WHERE project=? AND principal=? AND id=?", (*cmd, *row_key))
                db._db.execute("UPDATE command SET request_hash=? WHERE project=? AND principal=? AND id=?",
                               ("0"*64, *row_key))
                inconsistent.append(refuse_inconsistent("wrong_owner_command_request_hash"))
                need(route.call_count == evaluator.call_count == 0, "COMMIT_REVIEW_DISPATCHED_W05")
    need(historical_state.read_bytes() == historical_bytes and baseline.read_bytes() == old and all(
         pin((installed / f"distillflow/{name}.py").read_bytes()) == checks[f"distillflow/{name}.py"]
         for name in names), "BOUND_HISTORICAL_OR_INSTALLED_SOURCE_CHANGED")
    return {"status":"INSTALLED_W09_PRECISE_HISTORY_PASS","candidate_commit":candidate,
            "bundle_sha256":bundle_hash, "historical_runtime_source": BASELINE_SHA,
            "historical_handoff_git_blob":old_blob, "historical_handoff_status":old_failure,
            "wide_audit_before_after":[full_audit_failure,full_after], "exact_status":good["status"],
            "claim_without_result":pending["status"], "named_source_corruption_denied":True,
            "wrong_project_or_stage_pin_denied":True,"revoked_denied":True,
            "history_queries_per_validated_read":1,"named_source_queries_per_validated_read":1,
            "no_observed_evaluator_calls":True,"no_observed_persistent_change":True,
            "paired_commit_consistency":{"historical_state_commit":COMMIT_CHECK_BASELINE,
                "historical_state_git_blob":COMMIT_CHECK_BLOB,
                "historical_scope":"exact_method_only_in_current_verified_install",
                "historical_status_on_missing_result_command":historical_progress["status"],
                "historical_workspace_on_missing_result_command":historical_workspace["handoff_progress"]["status"],
                "current_status_and_replay":"CONTROLLED_STATE_ERROR", "current_workspace":"UNAVAILABLE",
                "inconsistent_fixture_cases":inconsistent, "artifact_reads_on_refusal":0,
                "allowed_unrelated_revision_gap":True},
            "formal_acceptance":False,"real_model":False,"owner_machine":"not_run",
            "linux_nonroot":os.geteuid()!=0 if os.name!="nt" else None,
            "ordinary_windows_token_proof":"OUTER_INSTALL_HARNESS" if os.name=="nt" else None}


if __name__ == "__main__":
    _, installed, scratch, candidate, bundle_hash, baseline, historical_state = sys.argv
    print(json.dumps(main(Path(installed), Path(scratch), candidate, bundle_hash, Path(baseline), Path(historical_state)),
                     sort_keys=True))
