"""External CI smoke for W09 using only the digest-checked installed modules."""
from contextlib import closing
from hashlib import sha256
import json
import re
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch


def need(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def main(installed, work, candidate, bundle_sha256):
    need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
         and (os.name == "nt" or os.geteuid() != 0), "ISOLATED_ORDINARY_REQUIRED")
    need(installed.is_absolute() and work.is_absolute() and installed.is_dir() and work.is_dir()
         and work != installed and installed not in work.parents, "INSTALL_SCOPE")
    need(re.fullmatch(r"[0-9a-f]{40}", candidate)
         and re.fullmatch(r"[0-9a-f]{64}", bundle_sha256), "PIN_FORMAT")
    record = json.loads((installed / "bundle-manifest.json").read_bytes())
    provenance = installed / "SOURCE-PROVENANCE.json"
    files = record["package"]["files"]
    need(record["sha256"] == bundle_sha256
         and sha256(provenance.read_bytes()).hexdigest() == files["SOURCE-PROVENANCE.json"]
         and json.loads(provenance.read_bytes())["candidate_commit"] == candidate, "UNVERIFIED_INSTALL")
    runtime = {name: pin for name, pin in files.items()
               if re.fullmatch(r"distillflow/[A-Za-z_0-9]+\.py", name)}
    needed = {"__init__", "fixture_handoff", "channels", "synthetic", "intent", "state", "contracts"}
    need({f"distillflow/{name}.py" for name in needed} <= runtime.keys(), "MISSING_RUNTIME")
    for name, pin in runtime.items():
        member = installed / name
        need(member.resolve().parent == installed.resolve() / "distillflow"
             and not member.is_symlink() and sha256(member.read_bytes()).hexdigest() == pin,
             "PACKAGE_SOURCE_MISMATCH")
    sys.path.insert(0, str(installed))
    from distillflow import fixture_handoff as handoff
    from distillflow.channels import AdapterCapability, Qualification, RouteApproval, SyntheticEndpoint, SyntheticRoute
    from distillflow.contracts import Command
    from distillflow.state import FixtureAuthority, Session, State, digest
    need(Path(handoff.__file__).resolve().parent == installed.resolve() / "distillflow", "NOT_INSTALLED")
    public = b"Goal: Continue the synthetic handoff.\n"
    task = "fixture-installed"
    actor = Session("fixture-owner", "fixture-w09")
    authority = FixtureAuthority()
    authority.set_grant(actor, read=True, write=True)
    def adapter(ch, model):
        return AdapterCapability(ch, model, "1", "1", "fixture-zero", 0, 8192,
                                 ("text_echo", "multiline_text"))
    source, dst = adapter("fixture-src", "fixture-alpha"), adapter("fixture-dst", "fixture-beta")
    endpoint = SyntheticEndpoint(dst, Qualification(dst.binding(), "supported_and_authorized",
                                                      "fixture:installed-test", 1, 20))
    with TemporaryDirectory(dir=work) as tmp:
        path = Path(tmp) / "fixture.sqlite"
        with closing(State(path, authority, create=True)) as db:
            db.create_project(actor)
            db.submit(actor, Command("1", "fixture-artifact", actor.principal_id, actor.project_id,
                                     str(db.revision(actor)), "put_artifact",
                                     dict(id="fixture-artifact", bytes_hex=public.hex(),
                                          content_type="text/plain", source="fixture-public",
                                          retention_class="synthetic_local_only")))
            staged = handoff.stage(db, actor, task_id=task, source_artifact="fixture-artifact",
                                   source_sha256=digest(public), source=source, destination=dst)
        pin = dict(task_id=task, expected_stage_sha256=staged["stage_sha256"])
        approve = RouteApproval("fixture:installed-approve", staged["request"].binding(),
                                (dst.binding(),), 0, 1, 20, SyntheticRoute.POLICY_REVISION)
        route = dict(endpoint=endpoint, approval=approve, now=2)
        calls = SyntheticEndpoint._evaluate
        with patch.object(SyntheticEndpoint, "_evaluate", autospec=True, side_effect=calls) as instrument:
            with closing(State(path, authority)) as resumed:
                need(handoff.status(resumed, actor, **pin)["status"] == "SUSPENDED", "NO_SUSPENDED_STATE")
                result = handoff.continue_fixture(resumed, actor, **pin, **route)
                rev = resumed.revision(actor)
            with closing(State(path, authority)) as reopened:
                observed = handoff.status(reopened, actor, **pin)
                repeated = handoff.continue_fixture(reopened, actor, **pin, **route)
                need(reopened.revision(actor) == rev and reopened.read_artifact(actor, "fixture-artifact") == public,
                     "REPLAY_CHANGED_STATE")
            need(instrument.call_count == 1, "FIXTURE_REEVALUATED")
        need(result == observed == repeated and result["status"] == "FIXTURE_CONTINUED"
             and result["source_model"] != result["destination_model"]
             and result["result_sha256"] == digest(staged["request"].fixture.text.encode())
             and result["synthetic_only"] is True and result["release"] is False, "CONTINUATION_INVALID")
    return {"status": "INSTALLED_W09_SYNTHETIC_HANDOFF_PASS", "distinct_models": True,
            "same_project": True, "reopened_state_connections": 2, "same_live_fixture_authority": True,
            "fixture_evaluations": 1, "source_sha256": digest(public), "stage_sha256": staged["stage_sha256"],
            "result_sha256": result["result_sha256"], "replay_mutated_state": False,
            "real_model": False, "formal_acceptance": False,
            "candidate_commit": candidate, "bundle_sha256": bundle_sha256}


if __name__ == "__main__":
    _, a, b, commit, pinned_bundle = sys.argv
    print(json.dumps(main(Path(a), Path(b), commit, pinned_bundle), sort_keys=True))
