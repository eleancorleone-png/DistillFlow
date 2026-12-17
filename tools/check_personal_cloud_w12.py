"""Installed W12 metadata smoke; verified ordinary identity supplied by CI.

Only synthetic fixture records are used. The SQLite authorizer/trace intercept
only this call on the harness-owned database. It is not product policy or a
claim about SQL, persistent permissions, or telemetry outside this fixture.
"""
from collections import Counter
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch


OWN = "fixture-own-meta-009"
FOREIGN = "fixture-foreign-meta-009"
INERT = "FIXTURE_PRIVATE_BODY_SENTINEL_009"
PROJECT = "fixture-workspace-009"


def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def files(path):
    out = {}
    for candidate in (path, Path(str(path) + "-wal")):
        if candidate.exists():
            out[candidate.name] = sha256(candidate.read_bytes()).hexdigest()
    require(path.name in out, "FIXTURE_DB_MISSING")
    return out


def watch(core, *, command, allowed, denied=False):
    """Check SQL privilege consumption without printing SQL or fixture IDs."""
    conn = core._db
    authz = []
    statements = []
    path = core.path
    before = (files(path), conn.total_changes, conn.in_transaction, core._water())
    require(before[2] is False, "FIXTURE_MUST_NOT_HAVE_ACTIVE_TRANSACTION")

    def authorize(action, table, column, source, trigger):
        authz.append((action, table, column, source, trigger))
        if action == sqlite3.SQLITE_SELECT:
            return sqlite3.SQLITE_OK
        if action == sqlite3.SQLITE_READ and (table, column) in allowed and source == "main" and not trigger:
            return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY

    conn.set_trace_callback(statements.append)
    conn.set_authorizer(authorize)
    rejected = False
    result = None
    try:
        try:
            result = command()
        except _StateError as failure:
            require(denied and str(failure) == "denied", "UNEXPECTED_WORKSPACE_DENY")
            rejected = True
        except sqlite3.DatabaseError:
            raise RuntimeError("PROJECTION_TOUCHED_FORBIDDEN_SQL_OR_BODY") from None
    finally:
        conn.set_authorizer(None)
        conn.set_trace_callback(None)
    require((files(path), conn.total_changes, conn.in_transaction, core._water()) == before,
            "METADATA_READ_CHANGED_PERSISTENT_STATE")
    if denied:
        require(rejected and not statements and not authz, "SCOPE_DENIAL_REACHED_SQL")
        return None
    require(not rejected and len(statements) == 1
            and statements[0].lstrip().upper().startswith("SELECT "),
            "PROJECTION_NOT_SINGLE_READ_QUERY")
    seen = {(table, col) for action, table, col, _, _ in authz if action == sqlite3.SQLITE_READ}
    require(seen == allowed, "SQL_READ_COLUMNS_NOT_EXACT")
    require(all(action in (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ)
                for action, *_ in authz), "SQL_CONTAINS_NONREAD")
    return result



def selected_progress(installed, scratch, contracts, recovery, state, workspace):
    """Positive and opaque negatives through the actual installed SDK view."""
    from distillflow import channels, fixture_handoff
    for module in (channels, fixture_handoff):
        require(Path(module.__file__).resolve(strict=True) == installed / "distillflow" /
                (module.__name__.rsplit(".", 1)[1] + ".py"), "HANDOFF_IMPORT_NOT_INSTALLED")
    select = workspace.SelectedHandoff
    view = workspace.read_workspace_summary
    stage_labels = {"SUSPENDED":"VIEW_ONLY", "HOLD_NO_REPLAY":"CHECK_MANUALLY",
                    "FIXTURE_CONTINUED":"NO_ACTION", "UNAVAILABLE":"NONE"}
    all_record = {("record", k) for k in ("project", "category", "id", "body")}
    command_columns = {("command", k) for k in ("project", "principal", "id", "request_hash", "result")}
    all_source = {("artifact", k) for k in ("project", "id", "digest", "bytes")}
    sample = b"Goal: Continue the synthetic handoff.\n"
    title = "fixture-private-source-015"
    p = state.Session("fixture-owner-015", "fixture-project-015")
    q = state.Session("fixture-different-owner-015", p.project_id)
    outside = state.Session(p.principal_id, "fixture-elsewhere-015")
    imported = state.Session(p.principal_id, "fixture-view-import-015")
    auth = state.FixtureAuthority()
    auth.set_grant(p, read=True, write=True, export=True)
    auth.set_grant(q, read=True, write=True)
    auth.set_grant(outside, read=True, write=True)
    auth.set_grant(imported, read=True, write=True)

    def adapter(channel, model):
        return channels.AdapterCapability(channel, model, "1", "1", "fixture-zero", 0, 8192,
                                          ("text_echo", "multiline_text"))
    source, dest = adapter("fixture-src-015", "fixture-alpha-015"), adapter("fixture-dst-015", "fixture-beta-015")
    endpoint = channels.SyntheticEndpoint(dest, channels.Qualification(dest.binding(),
                                         "supported_and_authorized", "fixture:read-view-015", 1, 20))

    def summary(label):
        return {"schema_version":"1","handoff_progress":{
                "status":label,"next_step":stage_labels[label],"synthetic_only":True}}

    def freeze(core):
        return (files(core.path), core._db.total_changes, core._db.in_transaction, core._water())

    def observe(core, actor, selector, label, *, task=None, with_source=False, both=False):
        con = core._db
        before = freeze(core)
        queried, sql = [], []
        allow = (all_record | command_columns if task is not None else set()) | (all_source if with_source else set())

        def authorize(op, table, column, source, trigger):
            if op == sqlite3.SQLITE_SELECT:
                return sqlite3.SQLITE_OK
            if op == sqlite3.SQLITE_FUNCTION and task is not None and column in ("length", "typeof") and not trigger:
                return sqlite3.SQLITE_OK
            if op == sqlite3.SQLITE_READ and (table, column) in allow and source == "main" and not trigger:
                queried.append((table, column))
                return sqlite3.SQLITE_OK
            return sqlite3.SQLITE_DENY

        con.set_trace_callback(sql.append)
        con.set_authorizer(authorize)
        options = {"selected_handoff":selector}
        if both:
            options["selected_command"] = "fixture-command-must-not-be-queried"
        try:
            out = view(core, actor, **options)
        finally:
            con.set_authorizer(None)
            con.set_trace_callback(None)
        require(out == summary(label) and set(out) == {"schema_version", "handoff_progress"}
                and set(out["handoff_progress"]) == {"status", "next_step", "synthetic_only"}
                and out["handoff_progress"]["synthetic_only"] is True, "HANDOFF_PROJECTION_NOT_OPAQUE")
        require(freeze(core) == before, "HANDOFF_VIEW_MUTATED_DURABLE_STORE")
        require(len(sql) == int(task is not None) + int(with_source)
                and set(queried) == allow, "HANDOFF_VIEW_READ_UNEXPECTED_COLUMNS")
        for statement in sql:
            low = " ".join(statement.lower().split())
            require(low.startswith(("select ", "with wanted")), "HANDOFF_VIEW_SWEPT_UNSCOPED_SOURCE")
            values = Counter(re.findall(r"'([^']*)'", statement))
            if low.startswith("with wanted"):
                require(task is not None and values == Counter([actor.project_id, actor.project_id,
                    actor.principal_id, "history", "blob", "blob", "text",
                    *(f"w09-fixture:{task}:{phase}" for phase in ("stage", "claim", "result"))])
                    and " left join record " in low and " left join command " in low
                    and "c.principal='" + actor.principal_id + "'" in low
                    and "case when c.id is not null" in low
                    and "r.id=wanted.id" in low and "c.id=wanted.id" in low,
                    "HANDOFF_VIEW_UNBOUND_RECORD_OR_COMMAND_KEYS")
            elif " from artifact " in low:
                require(with_source and values == Counter([actor.project_id, title]) and " where " in low, "HANDOFF_VIEW_UNBOUND_SOURCE")
            else:
                raise RuntimeError("HANDOFF_VIEW_READ_UNEXPECTED_TABLE")
        return out

    def staged(core, task):
        out = fixture_handoff.stage(core, p, task_id=task, source_artifact=title,
               source_sha256=sha256(sample).hexdigest(), source=source, destination=dest)
        return out, select(task, out["stage_sha256"])

    def continuation(core, task, out):
        approval = channels.RouteApproval("fixture:view-015", out["request"].binding(),
                   (dest.binding(),), 0, 1, 20, channels.SyntheticRoute.POLICY_REVISION)
        return fixture_handoff.continue_fixture(core, p, task_id=task,
                  expected_stage_sha256=out["stage_sha256"], endpoint=endpoint, approval=approval, now=2)

    paused_task, pending_task, recorded_task, corrupt_task = (
        "fixture-paused-015", "fixture-pending-015", "fixture-recorded-015", "fixture-corrupt-015")
    with TemporaryDirectory(prefix="installed-handoff-view-015-", dir=scratch) as tmp:
        root = Path(tmp)
        core = state.State(root / "main.sqlite", auth, create=True)
        with closing(core):
            core.create_project(p)
            core.create_project(outside)
            core.submit(p, contracts.Command("1", "fixture-add-source-015", p.principal_id, p.project_id,
                  str(core.revision(p)), "put_artifact",
                  {"id":title,"bytes_hex":sample.hex(),"content_type":"text/plain","source":"fixture-public",
                   "retention_class":"synthetic_local_only"}))
            _, paused = staged(core, paused_task)
            pending_record, pending = staged(core, pending_task)
            recorded_record, recorded = staged(core, recorded_task)
            _, corrupt = staged(core, corrupt_task)
            # Test fixture setup only: real W02 claim, deliberately stop before
            # caller receives any W05 outcome. Positive recorded source uses W05's
            # concrete zero-cost synthetic evaluator only in setup.
            with patch.object(channels.SyntheticRoute, "evaluate", side_effect=RuntimeError("FIXTURE_AFTER_CLAIM")) as stop:
                try:
                    continuation(core, pending_task, pending_record)
                except RuntimeError as exc:
                    require(str(exc) == "FIXTURE_AFTER_CLAIM", "CLAIM_FAULT_NOT_EXERCISED")
                else:
                    raise RuntimeError("CLAIM_FAULT_DID_NOT_INTERRUPT")
                require(stop.call_count == 1, "CLAIM_PRODUCER_BOUNDARY_COUNT")
            result = continuation(core, recorded_task, recorded_record)
            require(result["status"] == "FIXTURE_CONTINUED" and type(result["route_receipt"]) is str
                    and result["synthetic_only"] is True and result["release"] is False,
                    "REAL_SYNTHETIC_RESULT_NOT_PRODUCED_IN_SETUP")
            package = core.export_project(p)
            blob = state.digest(state.canonical(package))
            core._db.execute("UPDATE record SET body=? WHERE project=? AND category='history' AND id=?",
                    (b"{", p.project_id, f"w09-fixture:{corrupt_task}:stage"))
            case = {}
            with patch.object(channels.SyntheticRoute, "evaluate", side_effect=RuntimeError("VIEW_ROUTE_FORBIDDEN")) as route, \
                 patch.object(channels.SyntheticEndpoint, "_evaluate", side_effect=RuntimeError("VIEW_ENDPOINT_FORBIDDEN")) as end:
                for k, task, selector, status in (
                      ("paused", paused_task, paused, "SUSPENDED"),
                      ("claim_without_result", pending_task, pending, "HOLD_NO_REPLAY"),
                      ("recorded_synthetic", recorded_task, recorded, "FIXTURE_CONTINUED")):
                    one = observe(core, p, selector, status, task=task, with_source=True)
                    two = observe(core, p, selector, status, task=task, with_source=True)
                    require(one == two, "REVIEW_NOT_STABLE")
                    case[k] = one["handoff_progress"]["status"]
                bad = summary("UNAVAILABLE")
                for k, actor, selector, task in (
                    ("wrong_pin", p, select(paused_task, "0"*64), paused_task),
                    ("missing", p, select("fixture-absent-015", "1"*64), "fixture-absent-015"),
                    ("foreign_actor", q, paused, paused_task),
                    ("foreign_project", outside, paused, paused_task),
                    ("corrupted_stage", p, corrupt, corrupt_task),
                    ("untyped_selection", p, {"task_id":paused_task}, None)):
                    require(observe(core, actor, selector, "UNAVAILABLE", task=task) == bad,
                            "HANDOFF_FAILURE_SURFACE_DIFFERS")
                    case[k] = "UNAVAILABLE"
                require(observe(core, p, paused, "UNAVAILABLE", both=True) == bad,
                        "MIXED_WORKSPACE_SELECTORS_NOT_REFUSED")
                case["mixed_selectors"] = "UNAVAILABLE"

                restricted = root / "restricted.sqlite"
                recovery.import_project(package, auth, imported, restricted, expected_digest=blob)
                with closing(state.State(restricted, auth, restricted=True)) as target_db:
                    require(observe(target_db, imported, paused, "UNAVAILABLE") == bad, "RESTRICTED_VIEW_DIFFERS")
                case["restricted"] = "UNAVAILABLE"

                result_key = f"w09-fixture:{recorded_task}:result"
                update_result = "UPDATE record SET body=? WHERE project=? AND category='history' AND id=?"
                command_key = (p.project_id, p.principal_id, result_key)
                got = core._db.execute("SELECT request_hash,result FROM command "
                                       "WHERE project=? AND principal=? AND id=?", command_key).fetchone()
                require(got is not None, "HANDOFF_COMMAND_FIXTURE_MISSING")
                valid_hash, command_result = got
                committed_revision = json.loads(command_result)["revision"]
                require(type(committed_revision) is int and committed_revision > 0, "HANDOFF_COMMAND_FIXTURE_REVISION")

                def reset_result(data):
                    # Test-only coherent two-table rewrite to challenge original
                    # semantic guards, rather than only rediscovering the new
                    # request-hash gate. No producer/authority is conferred.
                    payload = dict(kind="put_record", payload={"category":"history","id":result_key,
                                                               "body":data},
                                   expected_revision=str(committed_revision - 1))
                    rebound = state.digest(state.canonical(payload))
                    core._db.execute(update_result, (state.canonical(data), p.project_id, result_key))
                    core._db.execute("UPDATE command SET request_hash=? WHERE project=? AND principal=? AND id=?",
                                     (rebound, *command_key))
                    return rebound

                reset_result(dict(result, stage_sha256="0"*64))
                require(observe(core, p, recorded, "UNAVAILABLE", task=recorded_task, with_source=True) == bad,
                        "RESULT_WITH_WRONG_BOUND_STAGE_WAS_PROJECTED")
                case["misbound_result_stage"] = "UNAVAILABLE"
                shortened = {k: v for k, v in result.items() if k != "route_receipt"}
                reset_result(shortened)
                require(observe(core, p, recorded, "UNAVAILABLE", task=recorded_task, with_source=True) == bad,
                        "INCOMPLETE_RECORDED_RESULT_WAS_PROJECTED")
                case["truncated_result"] = "UNAVAILABLE"
                require(reset_result(result) == valid_hash, "HANDOFF_CONTROL_DID_NOT_RESTORE_HASH")
                core._db.execute("DELETE FROM command WHERE project=? AND principal=? AND id=?", command_key)
                require(observe(core, p, recorded, "UNAVAILABLE", task=recorded_task) == bad,
                        "RESULT_WITHOUT_OWNER_COMMAND_WAS_PROJECTED")
                case["result_without_owner_commit"] = "UNAVAILABLE_NO_NAMED_SOURCE"
                core._db.execute("INSERT INTO command(project,principal,id,request_hash,result) VALUES(?,?,?,?,?)",
                                 (*command_key, valid_hash, command_result))
                core._db.execute("DELETE FROM record WHERE project=? AND category='history' AND id=?",
                                 (p.project_id, f"w09-fixture:{recorded_task}:claim"))
                require(observe(core, p, recorded, "UNAVAILABLE", task=recorded_task) == bad,
                        "ORPHANED_RESULT_WAS_PROJECTED")
                case["orphaned_result"] = "UNAVAILABLE"
                read_before = freeze(core)
                with patch.object(state.State, "_w09_history_records",
                                  side_effect=RuntimeError("SYNTHETIC_ENGINEERING_FAULT")):
                    try:
                        view(core, p, selected_handoff=paused)
                    except RuntimeError as exc:
                        require(str(exc) == "SYNTHETIC_ENGINEERING_FAULT",
                                "UNEXPECTED_ENGINEERING_FAULT_DISTORTED")
                    else:
                        raise RuntimeError("ENGINEERING_FAILURE_SWALLOWED")
                require(freeze(core) == read_before, "ENGINEERING_FAULT_MUTATED_STATE")
                case["unexpected_engineering_fault"] = "DISTINCT_EXCEPTION"
                auth.set_grant(p, read=False, write=False, export=False)
                require(observe(core, p, paused, "UNAVAILABLE") == bad, "REVOKED_VIEW_DIFFERS")
                case["revoked"] = "UNAVAILABLE"
                auth.set_grant(p, read=True, write=True, export=True)
                require(route.call_count == end.call_count == 0, "VIEW_RAN_W05")
            # Legacy no-selection SQL is exercised by the enclosing original W12 harness.
        closed_bytes = files(core.path)
        require(view(core, p, selected_handoff=paused) == summary("UNAVAILABLE") and
                files(core.path) == closed_bytes, "CLOSED_VIEW_DIFFERS_OR_CHANGED")
        case["closed"] = "UNAVAILABLE"

    return {"cases":case,"repeated_observations_per_live_state":2,
            "allowlisted_output":True,"opaque_unavailability":True,
            "selected_scope_reads_anchored_w09_body":True,
            "exact_owner_command_reconciliation":True,
            "missing_owner_commit_stops_before_source":True,
            "legacy_metadata_only":True,"no_durable_view_writes":True,
            "no_evaluator_or_route_calls_during_view":True,
            "not_bound_to_revision":True,"formal_acceptance":False}


def main(installed, scratch):
    require(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,
            "ISOLATED_PYTHON_REQUIRED")
    require(os.name == "nt" or (sys.platform.startswith("linux") and os.geteuid() != 0),
            "WINDOWS_OR_NONROOT_LINUX_REQUIRED")
    installed = installed.resolve(strict=True)
    scratch = scratch.resolve(strict=True)
    require(installed.is_dir() and scratch.is_dir() and installed != scratch
            and installed not in scratch.parents, "SEPARATE_HARNESS_SCRATCH_REQUIRED")
    sys.path.insert(0, str(installed))
    from distillflow import contracts, recovery, state, workspace
    global _StateError
    _StateError = state.StateError
    for module in (contracts, recovery, state, workspace):
        target = installed / "distillflow" / (module.__name__.rsplit(".", 1)[1] + ".py")
        require(Path(module.__file__).resolve(strict=True) == target, "UNVERIFIED_IMPORT_ORIGIN")

    p = state.Session("fixture-current-principal-009", PROJECT)
    q = state.Session("fixture-other-principal-009", PROJECT)
    foreign_project = state.Session(p.principal_id, "fixture-other-project-009")
    target = state.Session(p.principal_id, "fixture-import-project-009")
    target_outsider = state.Session(q.principal_id, target.project_id)
    auth = state.FixtureAuthority()
    auth.set_grant(p, read=True, write=True, export=True)
    auth.set_grant(q, read=True, write=True)
    auth.set_grant(target, read=True, write=True)
    auth.set_grant(target_outsider, read=True)

    command = contracts.Command
    read = workspace.read_workspace_summary
    revision_fields = {("project", "id"), ("project", "revision")}
    keyed_fields = revision_fields | {("command", "project"), ("command", "principal"), ("command", "id")}
    with TemporaryDirectory(prefix="installed-w12-", dir=scratch) as tmp:
        with closing(state.State(Path(tmp) / "fixture.db", auth, create=True)) as core:
            core.create_project(p)
            before = watch(core, command=lambda: read(core, p), allowed=revision_fields)
            require(before == {"schema_version": "1", "revision": 0}, "INITIAL_PROJECTION_INVALID")
            core.submit(p, command("1", OWN, p.principal_id, PROJECT, "0", "put_artifact",
                                   {"id": "fixture-private-artifact-009", "bytes_hex": INERT.encode().hex(),
                                    "content_type": "text/plain", "source": "fixture-w12",
                                    "retention_class": "synthetic_local_only"}))
            core.submit(q, command("1", FOREIGN, q.principal_id, PROJECT, "1", "put_record",
                                   {"category": "user_data", "id": "fixture-private-record-009",
                                    "body": {"text": INERT}}))
            current = watch(core, command=lambda: read(core, p), allowed=revision_fields)
            require(current == {"schema_version": "1", "revision": 2}, "CAS_REVISION_NOT_UPDATED")
            tests = (
                ("own_exact", p, OWN, True),
                ("foreign_principal_same_id", p, FOREIGN, False),
                ("foreign_owner_positive_control", q, FOREIGN, True),
                ("missing", p, "fixture-not-recorded-009", False),
                ("prefix_not_exact", p, "fixture-own", False),
                ("percent_not_wildcard", p, "fixture-%", False),
                ("quote_is_literal_not_sql", p, "fixture-' OR 1=1 --", False),
            )
            cases = {}
            for label, actor, selector, expected in tests:
                out = watch(core, command=lambda: read(core, actor, selector), allowed=keyed_fields)
                require(set(out) == {"schema_version", "revision", "command_recorded"}
                        and out["schema_version"] == "1" and type(out["revision"]) is int
                        and out["revision"] == 2 and out["command_recorded"] is expected,
                        "UNTRUSTED_OR_OUT_OF_SCOPE_PROJECTION")
                published = json.dumps(out)
                require(all(value not in published for value in
                            (selector, actor.principal_id, INERT, "fixture-private-artifact", "evidence_ref")),
                        "PRIVATE_CONTENT_OR_IDENTIFIER_ECHOED")
                cases[label] = out["command_recorded"]
            require(cases["foreign_principal_same_id"] is cases["missing"],
                    "FOREIGN_KNOWLEDGE_DIFFERENT_FROM_ABSENCE")

            audit = len(auth.fixture_audit())
            watch(core, command=lambda: read(core, foreign_project, OWN), allowed=set(), denied=True)
            require(len(auth.fixture_audit()) == audit + 1
                    and auth.fixture_audit()[-1]["outcome"] == "denied", "CROSS_PROJECT_AUDIT_MISSING")

            # Legitimate ordinary restricted import, then challenge the
            # projection for both its assigned session and a separate principal.
            package = core.export_project(p)
            package_digest = state.digest(state.canonical(package))
            restricted = Path(tmp) / "import.db"
            recovery.import_project(package, auth, target, restricted, expected_digest=package_digest)
            with closing(state.State(restricted, auth, restricted=True)) as view:
                audit = len(auth.fixture_audit())
                watch(view, command=lambda: read(view, target, OWN), allowed=set(), denied=True)
                watch(view, command=lambda: read(view, target_outsider, OWN), allowed=set(), denied=True)
                tail = auth.fixture_audit()[audit:]
                require(len(tail) == 2 and all(row["outcome"] == "denied" for row in tail),
                        "RESTRICTED_DENIAL_AUDIT_MISSING")
            auth.set_grant(p, read=False, write=False, export=False)
            audit = len(auth.fixture_audit())
            watch(core, command=lambda: read(core, p, OWN), allowed=set(), denied=True)
            require(len(auth.fixture_audit()) == audit + 1
                    and auth.fixture_audit()[-1]["outcome"] == "denied", "REVOKED_AUDIT_MISSING")

    handoff_witness = selected_progress(installed, scratch, contracts, recovery, state, workspace)
    print(json.dumps({"status": "INSTALLED_W12_METADATA_PROJECTION_PASS",
                      "selected_handoff_progress": handoff_witness,
                      "revision_before": before["revision"], "revision_after": current["revision"],
                      "command_cases": cases, "cross_project_denied": True,
                      "restricted_denied": True, "revoked_denied": True,
                      "metadata_only_sql": True, "no_persistent_change_during_review": True,
                      "observed_data": "PUBLIC_SYNTHETIC_FIXTURE_ONLY",
                      "owner_machine": "not_run", "formal_acceptance": False,
                      "linux_nonroot": os.geteuid() != 0 if os.name != "nt" else None,
                      "ordinary_windows_token_proof": "OUTER_INSTALL_HARNESS" if os.name == "nt" else None},
                     sort_keys=True))


if __name__ == "__main__":
    _, folder, scratch = sys.argv
    main(Path(folder), Path(scratch))
