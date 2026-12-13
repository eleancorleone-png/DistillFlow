"""Offline personal migration drill. Only W06 R1 synthetic, ordinary import."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile

BASE = "963685eecf5599109d6c8837c550fdc153bff5fc"
PINS = {
    "__init__.py": "a47dd706721148c78b49fc1a645b834f9af17f98adf2d1e06fca71875166d62c",
    "state.py": "77954b4d593e5c4abb96e1a3210dd741630c26408076aab029033b2ffe37be09",
    "recovery.py": "8a8047c86b9e6bed72890335f8c785387b293502f2f3c29b6ca9b514dea170de",
    "contracts.py": "42f1d56ec7436effc4f62052362b2889389b5e240617273ab3b4306e09257153",
}
LIMIT = 8 * 1024 * 1024
MISSING = ["real_current_ACL", "real_contracts", "production_credentials",
           "local_only_artifacts_omitted"]
PREVIEW_ONLY = {"memory", "configuration"}


class Reject(Exception):
    pass


def check(ok, why):
    if not ok:
        raise Reject(why)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def load(root):
    # Copy only verified source to an empty import path (never load adjacent .pyc).
    check(not any(n == "distillflow" or n.startswith("distillflow.") for n in sys.modules),
          "module_collision")
    with tempfile.TemporaryDirectory() as d:
        dst = Path(d) / "distillflow"
        dst.mkdir()
        for name, pin in PINS.items():
            raw = (root / "distillflow" / name).read_bytes()
            check(sha(raw) == pin, "baseline_mismatch")
            (dst / name).write_bytes(raw)
        sys.path.insert(0, d)
        try:
            from distillflow import contracts, state, recovery
        finally:
            sys.path.pop(0)
    return contracts, state, recovery


def publish(raw, output):
    check(len(raw) <= LIMIT, "too_large")
    with tempfile.TemporaryDirectory(dir=output.parent) as d:
        tmp = Path(d) / "transfer"
        tmp.write_bytes(raw)
        check(tmp.read_bytes() == raw, "export_readback_failed")
        os.link(tmp, output)  # existing paths, including symlinks, are rejected
    return sha(raw)


def export_live_fixture(db, session, output, state):
    """Only from a live State that already has read/export grants; not a .db opener."""
    package = db.export_project(session)
    raw = state.canonical(package)
    return {"source_pin": publish(raw, output), "package_bytes": len(raw),
            "category_counts": {k: len(v) for k, v in package["categories"].items()}}


def seed(modules, output, source):
    contracts, state, _ = modules
    auth = state.FixtureAuthority()
    s = state.Session("fixture", source)
    auth.set_grant(s, read=True, write=True, export=True)
    with tempfile.TemporaryDirectory() as d:
        db = state.State(Path(d) / "original.db", auth, create=True)
        try:
            db.create_project(s)

            def put(kind, **payload):
                rev = str(db.revision(s))
                db.submit(s, contracts.Command("1", "cmd-" + rev, s.principal_id,
                                               s.project_id, rev, kind, payload))

            original = b"\x00\xff\r\n" + "个人版".encode()
            for aid, content, retention in [("doc", original, "synthetic_exportable"),
                                            ("local", b"local", "synthetic_local_only")]:
                put("put_artifact", id=aid, bytes_hex=content.hex(),
                    source="fixture", content_type="application/octet-stream",
                    retention_class=retention)
            for cat in state.CATEGORIES:
                put("put_record", category=cat, id="note", body={"label": cat})
            for kind, event in [("operation", "unknown_effect"),
                                ("cost", "unknown_cost"), ("acceptance", "not_run")]:
                put("append_observation", ledger=kind, event=event,
                    correlation_id="offline", body={})
            check(db.read_artifact(s, "doc") == original, "source_mismatch")
            return dict(export_live_fixture(db, s, output, state),
                        source_artifact_sha256=sha(original))
        finally:
            db.close()


def migrate(modules, bundle, expected, source, dest, target=None):
    _, state, recovery = modules
    check(bundle.is_file() and not bundle.is_symlink(), "not_file")
    with bundle.open("rb") as stream:
        raw = stream.read(LIMIT + 1)
    check(len(raw) <= LIMIT and sha(raw) == expected, "pin_mismatch_or_size")
    package = json.loads(raw.decode("utf-8"))
    check(state.canonical(package) == raw, "noncanonical")
    # Fixture identities and permissions come from the caller, never from the package.
    check(source != dest, "same_project")
    auth = state.FixtureAuthority()
    src, dst = (state.Session("fixture", project) for project in (source, dest))
    auth.set_grant(src, read=True, export=True)
    auth.set_grant(dst, read=True, write=target is not None)
    view = recovery.preview_import(package, auth, dst, expected_digest=expected)
    m = package["manifest"]
    check(m["project_id"] == source and m["missing_dependencies"] == MISSING,
          "scope_or_dependency_mismatch")
    preview = {k: view.preview(dst, k) for k in state.CATEGORIES}
    result = {"source_pin": expected, "state": view.decision.state,
              "preview_only": sorted(PREVIEW_ONLY),
              "preview_counts": {k: len(v) for k, v in preview.items()},
              "missing_dependencies": MISSING}
    if target is None:
        return result
    # Atomic reservation. A failed run may leave an empty/quarantined directory;
    # no existing target is opened or removed. Trusted parent on local filesystem.
    target.mkdir(mode=0o700)
    with tempfile.TemporaryDirectory(dir=target) as d:
        path = Path(d) / "staged.db"
        decision = recovery.import_project(package, auth, dst, path, expected_digest=expected)
        check(decision.state == "isolated_materialized" and not decision.productive_write
              and not decision.dispatch and not decision.unknown_replay
              and decision.new_generation is None, "unsafe_decision")
        auth.set_grant(dst, read=True)
        db = state.State(path, auth, restricted=True)
        try:
            check(db.generation == 0 and db.revision(dst) == m["project_revision"]
                  and db.read_command_history(dst) == [], "unexpected_state")
            actual = {k: db.read_category(dst, k) for k in state.CATEGORIES}
            projection = {k: [] if k in PREVIEW_ONLY else v for k, v in preview.items()}
            check(state.canonical(actual) == state.canonical(projection), "readback_failed")
            blobs = []
            for row in actual["user_data"]:
                if row["type"] == "artifact":
                    blob = db.read_artifact(dst, row["id"])
                    check(blob == bytes.fromhex(row["bytes_hex"]), "blob_mismatch")
                    blobs.append(sha(blob))
        finally:
            db.close()
        # The target is an inert snapshot. Even a new fixture with fresh grants
        # must not acquire a writer or reopen via inherited registration.
        fresh = state.FixtureAuthority()
        fresh.set_grant(dst, read=True, write=True)
        for restricted, error in [(False, "writer_fenced_or_restricted"),
                                  (True, "restricted_binding_mismatch")]:
            try:
                reopened = state.State(path, fresh, restricted=restricted)
            except state.StateError as exc:
                check(str(exc) == error, "unexpected_denial")
            else:
                reopened.close()
                raise Reject("authority_reused")
        output = target / "restricted.db"
        file_hash = auth.restricted_entry(path)["file_hash"]
        os.link(path, output)
        check(sha(output.read_bytes()) == file_hash, "published_bytes_mismatch")
    return dict(result, state=decision.state, database_sha256=file_hash,
                artifact_sha256=blobs, copied_counts={k: len(v) for k, v in actual.items()},
                write_enabled=False, dispatch=False, unknown_replay=False,
                fresh_authority_reopen="denied", active_authority_transferred=False)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("baseline", type=Path)
    p.add_argument("operation", choices=["seed", "preview", "import"])
    p.add_argument("bundle", type=Path)
    p.add_argument("--source", required=True)
    p.add_argument("--dest")
    p.add_argument("--pin")
    p.add_argument("--target", type=Path)
    a = p.parse_args()
    try:
        modules = load(a.baseline)
        if a.operation == "seed":
            check(a.dest is None and a.pin is None and a.target is None, "invalid_arguments")
            out = seed(modules, a.bundle, a.source)
        else:
            check(a.dest and a.pin and (a.target is not None) == (a.operation == "import"),
                  "invalid_arguments")
            out = migrate(modules, a.bundle, a.pin, a.source, a.dest, a.target)
        out.update(status="ok", baseline=BASE, evidence="offline_synthetic_only")
    except Reject as exc:
        out = {"status": "rejected", "reason": str(exc)}
    except (OSError, ValueError, TypeError, KeyError, RecursionError, OverflowError,
            AttributeError, sqlite3.Error) as exc:
        out = {"status": "rejected", "reason": type(exc).__name__}
    except Exception as exc:
        if type(exc).__module__ != "distillflow.state":
            raise
        out = {"status": "rejected", "reason": "fixture_validation_failed"}
    print(json.dumps(out, sort_keys=True))
    return 0 if out["status"] == "ok" else 2


if __name__ == "__main__":
    sys.exit(main())
