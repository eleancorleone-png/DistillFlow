"""Windows operator entry: review a pinned edit request, then optionally send once.

Only existing R31 deliveries in an independently pinned R32 catalog. No source
discovery, new FILE tasks, ledger initialization, patch application or execution.
"""
import argparse
from functools import partial
from hmac import compare_digest
from gettext import gettext
import json
import os
from pathlib import Path
import re
import sys

from ._ollama import _invalid, _unique, digest, require
from .code_edit import CodeEdit
from .context_evidence import reconcile_context
from .deepseek import Budget, DeepSeek, _UNSET_ATTEMPT_CAP, _validate_attempt_cap
from .edit_intent_preflight import (
    ClarificationRequired, EditIntentPinError, check_task, edit_intent_option_attempted,
    edit_intent_sha256, report_clarification, report_edit_intent_hold, valid_edit_intent_pin,
)
from .file_personal import FileInstallation, FileMode, FilePersonal, _engine
from .local_context import LocalContext, LocalEntry, LocalVersion, manifest_sha256
from .python_selection import _validate_plan


def _path(raw, suffix, *, new=False):
    # Reuse FILE's local disk, reserved name, reparse and long path rules.
    path = Path(raw)
    require(path.is_absolute() and path.suffix == suffix and
            str(path) == raw.replace("/", "\\") and ".." not in path.parts, "PATH")
    engine = _engine()
    path = engine.local_path(raw)
    engine.require_long_path(path.parent if new else path)
    if not new:
        engine.check_regular(path)
    return path


def _catalog_inputs(args, *, accept=None):
    path = _path(args.spec, ".json")
    with _engine().held(path):
        with path.open("rb") as f:
            raw = f.read(262145)
    require(len(raw) <= 262144, "SPEC_SIZE")
    spec = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique, parse_constant=_invalid)
    require(type(spec) is dict and set(spec) == {
        "installation", "files", "task", "target", "symbol", "required"
    } and type(spec["files"]) is dict and type(spec["required"]) is list, "SPEC_FIELDS")
    pin = FileInstallation(**spec["installation"])
    entries = tuple(LocalEntry(name, LocalVersion.from_delivery(receipt))
                    for name, receipt in spec["files"].items())
    # Verify separately retained scope BEFORE touching any database named in JSON.
    require(manifest_sha256(pin, entries) == args.manifest_sha256, "MANIFEST")
    if accept is not None:
        require(accept(spec, pin), "CATALOG_SCOPE")
    return spec, pin, entries


def _catalog(args, *, accept=None):
    spec, pin, entries = _catalog_inputs(args, accept=accept)
    files = FilePersonal(pin, principal_id=pin.principal_id, project_id=pin.project_id,
                         mode=FileMode.RECOVERY)
    return spec, pin, entries, files


def _require_new_intent_output(out):
    # No following or opening the output. Refuse any existing leaf and any
    # ambiguous error. The existing exclusive create remains the final guard.
    try:
        out.lstat()
    except FileNotFoundError as exc:
        if getattr(exc, "winerror", None) != 2:  # only Windows ERROR_FILE_NOT_FOUND
            raise EditIntentPinError() from None
    else:
        raise EditIntentPinError()


def _preview_accept(spec, installation, *, manifest_pin=None, expected_intent=None):
    # Reuse R36's static selection gate. Snapshot contents and actual
    # selected scope are still validated by the original downstream path.
    target, symbol = spec["target"], spec["symbol"]
    require(type(symbol) is str and symbol.isidentifier(), "EDIT_INPUT")
    _validate_plan(tuple(spec["files"]), ((target, symbol),), tuple(spec["required"]), spec["task"])
    if expected_intent is not None:
        if not valid_edit_intent_pin(expected_intent) or not compare_digest(
                edit_intent_sha256(spec, manifest_pin), expected_intent):
            raise EditIntentPinError()
    check_task(spec["task"])
    return True


def _record_bytes(record):
    return json.dumps(record, ensure_ascii=True, allow_nan=False, indent=2).encode("ascii")


def _save(file, record):
    data = _record_bytes(record)
    file.seek(0)
    file.write(data)
    file.truncate()
    file.flush()
    os.fsync(file.fileno())
    return digest(data)


def _preview_record(manifest_pin, plan, preview):
    return dict(manifest_sha256=manifest_pin, target=plan.target,
                symbol=plan.symbol, source_sha256=plan.source_sha256,
                context=plan.context, selection=plan.selection, reason=plan.reason,
                request_sha256=preview.request_sha256, settings_sha256=preview.settings_sha256)


def _run(args):
    sending = args.action == "send"
    cap = getattr(args, "attempt_cap_nano", _UNSET_ATTEMPT_CAP)
    require(sending or cap is _UNSET_ATTEMPT_CAP, "ATTEMPT_CAP_SEND_ONLY")
    if sending:
        require(args.ledger and args.attempt_key and args.approve_public_request, "SEND_OPTIONS")
    elif args.action == "reconcile":
        require(args.ledger and args.attempt_key and not args.out and
                not args.approve_public_request, "RECONCILE_OPTIONS")
    else:
        require(not any((args.ledger, args.attempt_key, args.approve_public_request)), "PREVIEW")
    if args.action == "preview":
        # Validate the output pathname without creating or opening it. The
        # catalog verifies its own pinned scope before inspecting the task.
        out = _path(args.out, ".json", new=True)
        expected_intent = getattr(args, "expected_edit_intent_sha256", None)
        if expected_intent is not None:
            _require_new_intent_output(out)
        accept = _preview_accept if expected_intent is None else partial(
            _preview_accept, manifest_pin=args.manifest_sha256, expected_intent=expected_intent)
        spec, pin, entries, files = _catalog(args, accept=accept)
    else:
        spec, pin, entries, files = _catalog(args)
        if args.action != "reconcile":
            out = _path(args.out, ".json", new=True)
    with LocalContext.open(files, retained_installation=pin, entries=entries,
                           expected_manifest_sha256=args.manifest_sha256) as view:
        provider = None
        if sending or args.action == "reconcile":
            ledger = _path(args.ledger, ".sqlite3")
            _engine().check_sidecars(ledger, False)
            provider = DeepSeek(budget=Budget.open(ledger), installation=pin)
        editor = CodeEdit(view, provider=provider)
        plan = editor.prepare(task=spec["task"], allowed=tuple(spec["files"]),
                              target=spec["target"], symbol=spec["symbol"],
                              required=tuple(spec["required"]), context=args.context)
        preview = editor.preview(plan)
        record = _preview_record(args.manifest_sha256, plan, preview)
        if args.action == "reconcile":
            attempt = provider.attempt_id(args.attempt_key)
            evidence = reconcile_context(provider, view, attempt_id=attempt,
                                         task=plan.task, selection=plan.selection,
                                         with_usage=True)
            require(evidence["binding"]["request_sha256"] == preview.request_sha256,
                    "SCOPE")
            bound = evidence["usage_receipt_binding"]
            usage = priced = None
            if bound is True:
                report = evidence["usage_evidence"]
                usage = report["attempts"][0]["usage"]
                priced = dict(report["tariff_cny"], actual=None)
            print(json.dumps(dict(status="HOLD", reason="PROPOSAL_UNAVAILABLE",
                                  ledger_status=evidence["state"], attempt_id=attempt,
                                  request_sha256=preview.request_sha256,
                                  reconciliation_status=evidence["status"],
                                  context_binding_sha256=evidence["coordinate_sha256"],
                                  usage_receipt_binding=bound,
                                  usage=usage, priced_cny=priced,
                                  authorized_dispatch=False)))
            return 2
        limits = {}
        if sending:
            require(args.approve_public_request == preview.request_sha256, "REQUEST_CHANGED")
            if cap is not _UNSET_ATTEMPT_CAP:
                editor.check_budget_admission(plan, expected_request_sha256=preview.request_sha256,
                                              attempt_cap_nano=cap)
                limits["attempt_cap_nano"] = cap
        # Never start a paid operation on an occupied output path. A missing,
        # empty or damaged artifact is NOT authority to retry: reconcile the ledger.
        with out.open("xb") as file:
            if not sending:
                record.update(status="PREVIEW", request_utf8=preview.payload.decode("utf-8"))
            else:
                record.update(status="HOLD", attempt_id=provider.attempt_id(args.attempt_key))
                _save(file, record)
                approval = editor.approve_new(plan, attempt_key=args.attempt_key,
                                              public_data=True,
                                              expected_request_sha256=args.approve_public_request,
                                              **limits)
                print(json.dumps({"attempt_id": approval.attempt_id}), flush=True)
                result = editor.generate(approval)
                record.update(status=result.status, decision=result.reason, receipt=result.receipt,
                              proposed_sha256=result.proposed_sha256, diff=result.diff,
                              proposed_utf8=(None if result.proposed_bytes is None
                                             else result.proposed_bytes.decode("utf-8")))
            artifact = _save(file, record)
    print(json.dumps(dict(status=record["status"], request_sha256=preview.request_sha256,
                          artifact_sha256=artifact)))
    return 0 if record["status"] in ("PREVIEW", "PROPOSAL_READY") else 2


class _TrackPreviewValue(argparse.Action):
    def __call__(self, parser, namespace, values, option_string=None):
        if getattr(namespace, self.dest, None) is not None:
            namespace._preview_input_repeated = True
        setattr(namespace, self.dest, values)


class _SetAttemptCap(argparse.Action):
    def __call__(self, parser, namespace, values, option_string=None):
        # No floats, rounding, alternate spellings or ambiguous repeats.
        if hasattr(namespace, self.dest) or not re.fullmatch(
                r"(?:0|[1-9][0-9]{0,2})(?:\.[0-9]{0,8}[1-9])?", values):
            raise argparse.ArgumentError(self, "expected one canonical CNY amount")
        whole, _, fraction = values.partition(".")
        nano = int(whole) * 1_000_000_000 + int(fraction.ljust(9, "0"))
        try:
            _validate_attempt_cap(nano)
        except ValueError:
            raise argparse.ArgumentError(self, "CNY amount out of range") from None
        setattr(namespace, self.dest, nano)


class _IntentArgParser(argparse.ArgumentParser):
    def error(self, message):
        raise EditIntentPinError()


def main(argv=None):
    raw = list(sys.argv[1:] if argv is None else argv)
    followup = "--retained-followup-task"
    retained = any(k.startswith("--retained-followup") or
                   (k.startswith("--") and len(k) > 2 and followup.startswith(k))
                   for k in (token.partition("=")[0] for token in raw))
    pin_attempted = retained or edit_intent_option_attempted(raw)
    if retained and (raw[:1] != ["preview"] or any(
            token.partition("=")[0] not in ("--spec", "--out", "--manifest-sha256",
                                           "--expected-edit-intent-sha256", followup)
            for token in raw[1:] if token.startswith("--"))):
        return report_edit_intent_hold()
    if pin_attempted and any(token in ("-h", "--help") for token in raw):
        return report_edit_intent_hold()
    factory = _IntentArgParser if pin_attempted else argparse.ArgumentParser
    parser = factory(description=__doc__, allow_abbrev=False)
    parser.add_argument("action", choices=("preview", "send", "reconcile"))
    parser.add_argument("--spec", required=True, action=_TrackPreviewValue,
                        help="absolute path to trusted JSON specification")
    parser.add_argument("--manifest-sha256", required=True, action=_TrackPreviewValue,
                        help="separately retained catalog pin")
    parser.add_argument("--out", action=_TrackPreviewValue, help="new local JSON review artifact (sensitive)")
    parser.add_argument("--context", choices=("advised", "original", "candidate"), default="advised")
    parser.add_argument("--ledger", help="existing current R34 campaign .sqlite3")
    parser.add_argument("--attempt-key", help="stable operator key (NEW for send), never a secret")
    parser.add_argument("--approve-public-request", help="send only: exact reviewed public request SHA-256")
    parser.add_argument("--attempt-cap-cny", dest="attempt_cap_nano", default=argparse.SUPPRESS,
                        action=_SetAttemptCap, help="send only: maximum conservative per-attempt CNY")
    parser.add_argument("--expected-edit-intent-sha256", action=_TrackPreviewValue,
                        help="preview only: separately retained edit-intent SHA-256")
    if retained:
        parser.add_argument(followup, required=True, action=_TrackPreviewValue,
                            help="separately consent to one fixed retained sample preview")
    try:
        args, extras = parser.parse_known_args(raw)
    except EditIntentPinError:
        return report_edit_intent_hold()
    repeated = vars(args).pop("_preview_input_repeated", False)
    if pin_attempted and (args.action != "preview" or extras or repeated
                          or not valid_edit_intent_pin(args.expected_edit_intent_sha256)):
        return report_edit_intent_hold()
    if args.action == "preview" and repeated:
        # Refuse ambiguous preview first: the default unrecognized-argument
        # diagnostic would echo any unrelated value left by the parser.
        print('{"status":"HOLD","error":"DUPLICATE_PREVIEW_INPUT"}', file=sys.stderr)
        return 2
    if extras:
        # Equivalent to ArgumentParser.parse_args for other invocations.
        parser.error(gettext("unrecognized arguments: %s") % " ".join(extras))
    try:
        if retained:
            from .retained_followup import run
            return run(args)
        return _run(args)
    except KeyboardInterrupt:
        if retained:
            return report_edit_intent_hold()
        raise
    except ClarificationRequired as exc:
        return report_clarification(exc)
    except EditIntentPinError:
        return report_edit_intent_hold()
    except Exception as exc:
        if pin_attempted:
            return report_edit_intent_hold()
        # Never dump exception text, source, task or provider output into logs.
        print(json.dumps(dict(status="HOLD", error=type(exc).__name__,
                              action="Check inputs and reconcile any attempt; do not resend.")),
              file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
