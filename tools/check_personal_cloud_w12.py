"""Installed W12 metadata smoke; verified ordinary identity supplied by CI.

Only synthetic fixture records are used. The SQLite authorizer/trace intercept
only this call on the harness-owned database. It is not product policy or a
claim about SQL, persistent permissions, or telemetry outside this fixture.
"""
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory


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

    print(json.dumps({"status": "INSTALLED_W12_METADATA_PROJECTION_PASS",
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
