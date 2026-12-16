"""CI-only installed W08 smoke; run with approved public fixture bytes.

The caller's ordinary-user install harness already validates the archive and
installed file-hashes. This script checks explicit import origin and behavior;
it does not give a user access to any publication interface.
"""
from contextlib import closing
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory


def need(condition):
    if not condition:
        raise RuntimeError("FIXTURE_W08_CHECK_FAILED")


def denied(operation, denial):
    try:
        operation()
    except denial:
        return True
    raise RuntimeError("FIXTURE_W08_EXPECTED_DENIAL")


def main(installed, scratch):
    need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode)
    installed = installed.resolve(strict=True)
    scratch = scratch.resolve(strict=True)
    need(installed.is_dir() and scratch.is_dir() and installed != scratch
         and installed not in scratch.parents)
    sys.path.insert(0, str(installed))
    from distillflow import fixture_shared_memory as shared
    from distillflow.contracts import Command
    from distillflow.state import FixtureAuthority, Session, State, digest
    need(Path(shared.__file__).resolve(strict=True)
         == installed / "distillflow" / "fixture_shared_memory.py")
    p = Session("fixture-publisher", "fixture-project-a")
    q = Session("fixture-recipient", "fixture-project-b")
    outsider = Session("fixture-outsider", "fixture-project-b")
    a = FixtureAuthority()
    a.set_grant(p, read=True, write=True, export=True)
    a.set_grant(q, read=True)
    a.set_grant(outsider, read=True)
    body = b"DistillFlow public synthetic W08 memory.\n"
    pin = digest(body)
    deny = shared.PublicationDenied
    with TemporaryDirectory(prefix="installed-w08-", dir=scratch) as t:
        with closing(State(Path(t)/"fixture.db", a, create=True)) as state:
            state.create_project(p)
            state.submit(p, Command("1", "fixture-insert", p.principal_id,
                                    p.project_id, "0", "put_artifact",
                                    {"id":"fixture-memory", "bytes_hex":body.hex(),
                                     "content_type":"text/plain", "source":"fixture-w08",
                                     "retention_class":"synthetic_exportable"}))
            m = shared.FixtureSharedMemory(state, publisher=p)
            need(denied(lambda: m.derive(q, None, purpose="fixture-review", route="ref"), deny))
            rec = m.publish(p, artifact_id="fixture-memory", source_sha256=pin,
                            recipient=q, purpose="fixture-review", expected_epoch=0)
            need(rec.epoch == 1)
            refs = {kind:m.derive(q, rec, purpose="fixture-review", route=kind)
                    for kind in shared.ROUTES}
            need(set(refs) == {"ref","cache","index","restore"})
            for kind, ref in refs.items():
                need(m.consume(q, ref, purpose="fixture-review", route=kind) == body)
                need(denied(lambda: m.consume(outsider, ref, purpose="fixture-review",
                                              route=kind), deny))
                need(denied(lambda: m.consume(q, ref, purpose="fixture-mismatch", route=kind),
                            deny))
            need(m.revoke(p, artifact_id="fixture-memory", expected_epoch=1) == 2)
            for kind, ref in refs.items():
                need(denied(lambda: m.consume(q, ref, purpose="fixture-review", route=kind),
                            deny))
            need(state.read_artifact(p, "fixture-memory") == body)
    print(json.dumps(dict(status="W08_INSTALLED_SYNTHETIC_PUBLICATION_PASS",
                          source_sha256=pin, original_unchanged=True,
                          routes=["ref","cache","index","restore"], epoch_after_revoke=2,
                          read_default_denial=True, wrong_recipient_and_purpose_denied=True,
                          all_old_routes_denied=True, actual_cross_project_authorized=False,
                          persistent_publication_or_revoke_proven=False,
                          formal_acceptance=False), sort_keys=True))


if __name__ == "__main__":
    try:
        _, installed, scratch = sys.argv
        main(Path(installed), Path(scratch))
    except (OSError, ValueError, RuntimeError) as exc:
        print(json.dumps({"status":"W08_INSTALLED_SYNTHETIC_PUBLICATION_HOLD",
                          "error_kind":type(exc).__name__}))
        raise SystemExit(2)
