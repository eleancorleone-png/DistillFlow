"""Offline trial of the two fixed public half profiles from a verified Windows bundle.

Use operator-retained pins, then explicitly approve its two distinct actions.
No arbitrary source/proposal/test/command selection, credentials, or dispatch.
"""

import argparse
import json

from . import patch_transaction as txn
from ._ollama import digest, is_digest, require, wire
from .code_edit import CodeEdit, _display_diff
from .edit_cli import _catalog, _preview_record, _record_bytes
from .local_context import LocalContext
from .patch_cli import _json
from .personal_prepare_cli import _absolute


class _Stop(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        # Avoid echoing supplied paths, pins or unexpected option values.
        raise _Stop()


class _Once(argparse.Action):
    def __call__(self, parser, namespace, values, option_string=None):
        if getattr(namespace, self.dest, None) is not None:
            raise _Stop()
        setattr(namespace, self.dest, values)


_DEPENDENCY_PROFILE = "DF.W07.PUBLIC-HALF-REQUIRED.FIXTURE/1"
_DEPENDENCY_FIXTURE_SHA256 = "8c380f59e141443652bd7a040eece19332337bb23b449e8c6e3b72639bda0483"


def _dependency_fixture(half_pin):
    return dict(profile=_DEPENDENCY_PROFILE, half_fixture_sha256=half_pin,
                required=[dict(label="half_context.py", utf8="# Public half fixture context only.\n",
                               length=36,
                               sha256="acd850809cc337e7c3654ea59f4fca85d2e4fc149faf903b28ff883c7385c309")])


def _exact_snapshot(view, label, content, expected_length, expected_sha256):
    observed = view.read(label, offset=0, length=expected_length)
    require(len(content) == expected_length and digest(content) == expected_sha256
            and observed["snapshot"]["snapshot_bytes"] == expected_length
            and observed["snapshot"]["sha256"] == expected_sha256
            and observed["data"] == content, "FIXTURE_SNAPSHOT")


def _inputs(args, fixture):
    f = fixture
    source_bytes = f["source_utf8"].encode()
    candidate = f["candidate_utf8"].encode()
    half_pin = digest(wire(f))
    dependency = None
    if args.fixture_sha256 == half_pin:
        profile, fixed_pin = f["profile"], half_pin
    else:
        descriptor = _dependency_fixture(half_pin)
        require(args.fixture_sha256 == _DEPENDENCY_FIXTURE_SHA256
                and digest(wire(descriptor)) == _DEPENDENCY_FIXTURE_SHA256, "FIXTURE_PIN")
        profile, fixed_pin = descriptor["profile"], _DEPENDENCY_FIXTURE_SHA256
        dependency = descriptor["required"][0]

    preview_raw, record = _json(args.preview, 262144)
    require(digest(preview_raw) == args.preview_sha256, "PREVIEW_PIN")
    required = () if dependency is None else (dependency["label"],)

    # Reuse _catalog's digest and envelope checks, reject unrelated or reordered
    # required context before the FILE recovery handle is opened.
    def accepts(spec, installation):
        if not (installation.principal_id == "operator"
                and installation.project_id == f["project_id"]
                and set(spec["files"]) == {f["target"], *required}
                and tuple(spec["required"]) == required
                and spec["target"] == f["target"] and spec["symbol"] == f["symbol"]
                and spec["task"] == f["task"]):
            return False
        if dependency is not None:
            expected = ((f["target"], len(source_bytes), digest(source_bytes)),
                        (dependency["label"], dependency["length"], dependency["sha256"]))
            return all(spec["files"][label]["expected_bytes"] == length
                       and spec["files"][label]["expected_sha256"] == sha
                       for label, length, sha in expected)
        return True

    spec, installation, entries, files = _catalog(args, accept=accepts)
    with LocalContext.open(files, retained_installation=installation, entries=entries,
                           expected_manifest_sha256=args.manifest_sha256) as view:
        editor = CodeEdit(view)
        if dependency is None:
            plan = editor.prepare(task=spec["task"], allowed=(f["target"],), target=f["target"],
                                  symbol=f["symbol"], context="advised")
            require(plan.source_sha256 == digest(source_bytes)
                    and view.read(f["target"], offset=0, length=len(source_bytes))["data"]
                    == source_bytes, "FIXTURE_SNAPSHOT")
        else:
            _exact_snapshot(view, f["target"], source_bytes, len(source_bytes), digest(source_bytes))
            _exact_snapshot(view, dependency["label"], dependency["utf8"].encode("utf-8"),
                            dependency["length"], dependency["sha256"])
            plan = editor.prepare(task=spec["task"], allowed=tuple(spec["files"]), target=f["target"],
                                  symbol=f["symbol"], required=required, context="advised")
            require(plan.source_sha256 == digest(source_bytes), "FIXTURE_SNAPSHOT")
        preview = editor.preview(plan)

    expected = _preview_record(args.manifest_sha256, plan, preview)
    expected.update(status="PREVIEW", request_utf8=preview.payload.decode("utf-8"))
    if dependency is None:
        require(wire(record) == wire(expected), "PREVIEW_SCOPE")
    else:
        require(preview_raw == _record_bytes(expected), "PREVIEW_SCOPE")
    # Keep the original inner half fixture gate and receipt schema. Only the
    # outer domain changes for the second profile, so approvals cannot cross.
    scope = f["profile"] + ":" + digest(wire([profile, args.manifest_sha256,
                                             preview.request_sha256, args.preview_sha256,
                                             fixed_pin]))
    workspace = _absolute(args.workspace)
    return dict(source_root=workspace, source=workspace / f["target"], source_sha256=plan.source_sha256,
                target=f["target"], symbol=f["symbol"], proposal=txn._half_proposal(),
                candidate=candidate, policy=f["policy"], scope=scope, fixture=True)


def _run(args):
    common = dict(root=_absolute(args.root), transaction_id=args.transaction_id)
    if args.action in ("fixture-status", "fixture-recover"):
        require(is_digest(args.intent_sha256), "INTENT_PIN")
        action = txn.status if args.action == "fixture-status" else txn.recover
        return action(**common, intent_sha256=args.intent_sha256, fixture_only=True)
    require(all(is_digest(v) for v in (args.manifest_sha256, args.preview_sha256,
                                       args.fixture_sha256)), "INPUT_PIN")
    if args.action == "fixture-execute":
        require(is_digest(args.approve_apply) and is_digest(args.approve_test), "APPROVAL")
    fixture = txn._half_fixture()
    inputs = _inputs(args, fixture)
    if args.action == "fixture-plan":
        reviewed = txn.preview(**common, **inputs)
        return dict(reviewed, status="FIXTURE_PLAN", release=False,
                    diff=_display_diff(fixture["source_utf8"].encode(), inputs["candidate"],
                                       inputs["target"]))
    return txn.execute(**common, **inputs, approve_apply=args.approve_apply,
                       approve_test=args.approve_test)


def main(argv=None):
    parser = _Parser(description=__doc__, allow_abbrev=False)
    actions = parser.add_subparsers(dest="action", required=True)
    for action in ("fixture-plan", "fixture-execute", "fixture-status", "fixture-recover"):
        command = actions.add_parser(action, allow_abbrev=False)
        options = ["root", "transaction-id"]
        if action in ("fixture-plan", "fixture-execute"):
            options += ["workspace", "spec", "manifest-sha256", "preview",
                        "preview-sha256", "fixture-sha256"]
            if action == "fixture-execute":
                options += ["approve-apply", "approve-test"]
        else:
            options += ["intent-sha256"]
        for option in options:
            command.add_argument("--" + option, required=True, action=_Once)
    try:
        result = _run(parser.parse_args(argv))
    except _Stop:
        result = dict(status="HOLD", reason="ARGUMENTS", release=False)
    except (Exception, KeyboardInterrupt):
        result = dict(status="HOLD", reason="CHECK_SCOPE_PINS_OR_STATE", release=False)
    print(json.dumps(result, ensure_ascii=True, allow_nan=False))
    return 0 if result["status"] in ("FIXTURE_PLAN", "VERIFIED") else 2


if __name__ == "__main__":
    raise SystemExit(main())
