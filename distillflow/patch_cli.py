"""Apply one reviewed R36 edit and its approved tests to a private copy.

Windows trusted local operator. Read-only FILE and budget reconciliation;
no request generation, provider credentials, shell command or source export.
"""
import argparse
import json
from pathlib import Path
import sys

from . import patch_transaction as txn
from ._ollama import _invalid, _unique, digest, require, wire
from .code_edit import CodeEdit
from .deepseek import Budget, DeepSeek
from .edit_cli import _catalog, _path
from .file_personal import _engine
from .local_context import LocalContext


def _json(name, limit):
    path = _path(name, ".json")
    with _engine().held(path):
        with path.open("rb") as f:
            raw = f.read(limit + 1)
    require(len(raw) <= limit, "INPUT_SIZE")
    data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique, parse_constant=_invalid)
    require(type(data) is dict, "OBJECT_REQUIRED")
    return raw, data


def _inputs(args):
    # The separately retained R36 artifact pin covers the actual proposal.
    # The ledger contains a digest of the raw answer, not its recoverable text.
    raw, record = _json(args.review, 1048576)
    require(digest(raw) == args.review_sha256 and record["status"] == "PROPOSAL_READY"
            and record["decision"] == "SEMANTIC_REVIEW_REQUIRED", "REVIEW")
    _, policy = _json(args.policy, 65536)
    spec, pin, entries, files = _catalog(args)
    require(policy["symbol"] == spec["symbol"], "TEST_TARGET")
    ledger = _path(args.ledger, ".sqlite3")
    _engine().check_sidecars(ledger, False)
    provider = DeepSeek(budget=Budget.open(ledger), installation=pin)
    row = provider.reconcile(record["attempt_id"], receipt=record["receipt"])
    require(row["status"] == "COMPLETE" and row["finish"] == "stop"
            and row["manifest_sha256"] == args.manifest_sha256, "ATTEMPT")
    with LocalContext.open(files, retained_installation=pin, entries=entries,
                           expected_manifest_sha256=args.manifest_sha256) as view:
        editor = CodeEdit(view)
        plan = editor.prepare(task=spec["task"], allowed=tuple(spec["files"]),
                              target=spec["target"], symbol=spec["symbol"],
                              required=tuple(spec["required"]), context=record["context"])
        preview = editor.preview(plan)
    require(row["request_sha256"] == preview.request_sha256
            and row["settings_sha256"] == preview.settings_sha256, "REQUEST")
    candidate = record["proposed_utf8"].encode("utf-8")
    expected = dict(manifest_sha256=args.manifest_sha256, target=plan.target, symbol=plan.symbol,
                    source_sha256=plan.source_sha256, selection=plan.selection,
                    context=plan.context, reason=plan.reason, request_sha256=preview.request_sha256,
                    settings_sha256=preview.settings_sha256, status="PROPOSAL_READY",
                    attempt_id=row["attempt_id"], decision="SEMANTIC_REVIEW_REQUIRED",
                    receipt=row, proposed_sha256=digest(candidate),
                    proposed_utf8=record["proposed_utf8"], diff=record["diff"])
    require(wire(record) == wire(expected), "REVIEW_SCOPE")
    # The transaction validates the live file, exact function boundary, diff,
    # candidate bytes and policy again, then binds their digests into the intent.
    return dict(source_root=Path(args.source_root), source=_path(args.source, ".py"),
                target=plan.target, symbol=plan.symbol,
                source_sha256=plan.source_sha256, proposal=raw, candidate=candidate,
                policy=policy, scope=digest(wire(["R37/CLI/1", args.manifest_sha256, str(ledger)])))


def _run(args):
    common = dict(root=Path(args.root), transaction_id=args.transaction_id)
    if args.action in ("status", "recover"):
        action = txn.status if args.action == "status" else txn.recover
        return action(**common, intent_sha256=args.intent_sha256)
    inputs = _inputs(args)
    if args.action == "preview":
        return dict(txn.preview(**common, **inputs), status="PREVIEW")
    return txn.execute(**common, **inputs, approve_apply=args.approve_apply,
                       approve_test=args.approve_test)


class _Once(argparse.Action):
    def __call__(self, parser, namespace, values, option_string=None):
        if getattr(namespace, self.dest, None) is not None:
            parser.error("duplicate option: " + option_string)
        setattr(namespace, self.dest, values)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    actions = parser.add_subparsers(dest="action", required=True)
    for action in ("preview", "execute", "status", "recover"):
        command = actions.add_parser(action, allow_abbrev=False)
        options = ["root", "transaction-id"]
        if action in ("status", "recover"):
            options += ["intent-sha256"]
        else:
            options += ["spec", "manifest-sha256", "ledger", "review", "review-sha256",
                        "source-root", "source", "policy"]
            if action == "execute":
                options += ["approve-apply", "approve-test"]
        for option in options:
            command.add_argument("--" + option, action=_Once, required=True,
                                 help=("trusted absolute original project root"
                                       if option == "source-root" else None))
    args = parser.parse_args(argv)
    try:
        result = _run(args)
        print(json.dumps(result, ensure_ascii=True, allow_nan=False))
        return 0 if result["status"] in ("PREVIEW", "VERIFIED") else 2
    except (Exception, KeyboardInterrupt) as exc:
        # Never log project text, provider messages or untrusted tracebacks.
        print(json.dumps(dict(status="HOLD", error=type(exc).__name__,
                              action="Check retained pins and transaction status; do not resend.")),
              file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
