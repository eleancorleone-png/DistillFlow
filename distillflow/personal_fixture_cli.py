"""Offline trial of the one public half fixture from a verified Windows bundle.

Use operator-retained pins, then explicitly approve its two distinct actions.
No arbitrary source/proposal/test/command selection, credentials, or dispatch.
"""

import argparse
import json

from . import patch_transaction as txn
from ._ollama import digest, is_digest, require, wire
from .code_edit import CodeEdit, _display_diff
from .edit_cli import _catalog, _preview_record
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


def _inputs(args, fixture):
    f = fixture
    source_bytes = f["source_utf8"].encode()
    candidate = f["candidate_utf8"].encode()
    fixed_pin = digest(wire(f))
    require(args.fixture_sha256 == fixed_pin, "FIXTURE_PIN")

    preview_raw, record = _json(args.preview, 262144)
    require(digest(preview_raw) == args.preview_sha256, "PREVIEW_PIN")

    # Refuse a non-fixture project/target/task before opening its FILE store.
    def accepts(spec, installation):
        return (installation.principal_id == "operator"
                and installation.project_id == f["project_id"]
                and set(spec["files"]) == {f["target"]} and not spec["required"]
                and spec["target"] == f["target"] and spec["symbol"] == f["symbol"]
                and spec["task"] == f["task"])

    spec, installation, entries, files = _catalog(args, accept=accepts)
    with LocalContext.open(files, retained_installation=installation, entries=entries,
                           expected_manifest_sha256=args.manifest_sha256) as view:
        editor = CodeEdit(view)
        plan = editor.prepare(task=spec["task"], allowed=(f["target"],), target=f["target"],
                              symbol=f["symbol"], context="advised")
        require(plan.source_sha256 == digest(source_bytes)
                and view.read(f["target"], offset=0, length=len(source_bytes))["data"]
                == source_bytes, "FIXTURE_SNAPSHOT")
        preview = editor.preview(plan)

    expected = _preview_record(args.manifest_sha256, plan, preview)
    expected.update(status="PREVIEW", request_utf8=preview.payload.decode("utf-8"))
    require(wire(record) == wire(expected), "PREVIEW_SCOPE")
    scope = f["profile"] + ":" + digest(wire([f["profile"], args.manifest_sha256,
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
