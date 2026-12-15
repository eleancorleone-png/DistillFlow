"""Reconcile a pinned R36/R37 review against retained FILE/Q02 and DeepSeek receipts.

Read-only replay under the trusted Windows operator. The command never sends an API
request, reads credentials, applies a patch, or promotes a receipt to a bill.
"""
import argparse
import json
import os
import sys

from ._ollama import InferenceError, digest, require, wire
from .code_edit import CodeEdit
from .context_evidence import reconcile_context
from .current_source_evidence import compare_current_sources
from .deepseek import Budget, DeepSeek
from .edit_cli import _catalog, _path
from .file_personal import _engine
from .local_context import LocalContext
from .patch_cli import _json, _Once
from .usage_reconciliation import reconcile_usage


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        # argparse's default can echo unrecognized argument values verbatim.
        self.exit(2, '{"status":"HOLD","error":"INVALID_ARGUMENTS"}\n')


def _usage_evidence(provider, attempt, receipt):
    try:
        report = reconcile_usage(provider, attempt_ids=(attempt,))
    except InferenceError:
        return dict(status="HOLD", complete=False, reason="CAMPAIGN_UNREADABLE",
                    actual_bill_cny=None, authorized_dispatch=False), False
    # A second read transaction must independently name the same receipt, not a
    # different row that happens to carry the same counters. No role is claimed
    # to be a second independent attestation: both reads use the current DB.
    entry, = report["attempts"]
    keys = ("attempt_id", "project_sha256", "task_sha256", "manifest_sha256",
            "selection_sha256", "settings_sha256", "prompt_sha256", "request_sha256",
            "provider_id_sha256", "response_sha256", "result_sha256", "model", "finish", "usage")
    bound = (report["complete"] is True and report["status"] == "COMPLETE"
             and entry["status"] == "COMPLETE"
             and all(k in entry and k in receipt for k in keys)
             and wire({k: entry[k] for k in keys}) == wire({k: receipt[k] for k in keys}))
    return report, bound


def _run(args):
    raw, review = _json(args.review, 1048576)
    require(digest(raw) == args.review_sha256 and type(review.get("receipt")) is dict
            and review.get("status") in ("PROPOSAL_READY", "REJECTED", "HOLD")
            and review.get("manifest_sha256") == args.manifest_sha256, "RETAINED_REVIEW")
    spec, pin, entries, files = _catalog(args)
    ledger = _path(args.ledger, ".sqlite3")
    _engine().check_sidecars(ledger, False)
    provider = DeepSeek(budget=Budget.open(ledger), installation=pin)
    out = _path(args.out, ".json", new=True)

    with LocalContext.open(files, retained_installation=pin, entries=entries,
                           expected_manifest_sha256=args.manifest_sha256) as view:
        editor = CodeEdit(view)
        plan = editor.prepare(task=spec["task"], allowed=tuple(spec["files"]),
                              target=spec["target"], symbol=spec["symbol"],
                              required=tuple(spec["required"]), context=review["context"])
        preview = editor.preview(plan)
        expected = dict(target=plan.target, symbol=plan.symbol, source_sha256=plan.source_sha256,
                        context=plan.context, selection=plan.selection, reason=plan.reason,
                        request_sha256=preview.request_sha256,
                        settings_sha256=preview.settings_sha256)
        require(wire(expected) == wire({key: review[key] for key in expected}), "REVIEW_SCOPE")
        result = reconcile_context(provider, view, attempt_id=review["attempt_id"],
                                   task=plan.task, selection=plan.selection,
                                   expected_receipt=review["receipt"])
        current = {"status": "UNCHECKED_NOT_REQUESTED", "authorized_dispatch": False}
        if args.source_root is not None and result["complete"] is True:
            checked = compare_current_sources(view, source_root=args.source_root,
                                              selection=plan.selection)
            # Reports preserve comparisons, not literal paths or labels.
            current = dict(checked, sources=[
                dict(label_sha256=digest(item["label"].encode()), status=item["status"])
                for item in checked["sources"]],
                historical_only=[digest(s.encode()) for s in checked["historical_only"]])
        elif args.source_root is not None:
            current = {"status": "UNCHECKED_HISTORICAL_INCOMPLETE", "authorized_dispatch": False}
    # This report links the immutable input artifact without publishing its text.
    usage, bound = _usage_evidence(provider, review["attempt_id"], review["receipt"])
    complete = result["complete"] is True and bound
    status = ("HOLD_USAGE_RECONCILIATION" if result["complete"] is True and not bound
              else result["status"])
    if complete and args.source_root is not None and current["status"] != "MATCHED_CURRENT_SELECTION":
        status, complete = "HOLD_CURRENT_SOURCE_UNCONFIRMED", False
    record = dict(result, status=status, complete=complete, review_sha256=args.review_sha256,
                  current_source_evidence=current,
                  context_evidence_status=result["status"],
                  context_evidence_complete=result["complete"],
                  usage_evidence=usage, usage_receipt_binding=bound)
    data = json.dumps(record, ensure_ascii=True, allow_nan=False, indent=2).encode("ascii")
    with out.open("xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    print(json.dumps(dict(status=status, complete=complete,
                          artifact_sha256=digest(data))))
    return 0 if complete else 2


def main(argv=None):
    parser = _Parser(description=__doc__, allow_abbrev=False)
    for flag, help_text in (
        ("spec", "absolute path to retained R36 operator spec"),
        ("manifest-sha256", "separately retained FILE/Q02 manifest pin"),
        ("ledger", "absolute path to existing R34 campaign .sqlite3"),
        ("review", "absolute path to retained R36/R37 review JSON"),
        ("review-sha256", "separately retained SHA-256 of that review"),
        ("out", "new absolute local JSON report (not overwritten)"),
    ):
        parser.add_argument("--" + flag, required=True, action=_Once, help=help_text)
    parser.add_argument("--source-root", action=_Once,
                        help="optional explicit authorization to compare selected current files under this root")
    try:
        return _run(parser.parse_args(argv))
    except (Exception, KeyboardInterrupt):
        print(json.dumps(dict(status="HOLD", error="RECONCILIATION_UNAVAILABLE",
                              action="Check retained inputs. Do not resend.")), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
