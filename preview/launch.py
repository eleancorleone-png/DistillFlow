"""DistillFlow offline preview, public trial, receipt review and installed source check."""

import argparse
import keyword
import json
import os
from pathlib import Path
import re
import subprocess
import sys


# Do not inherit interpreter search settings, provider keys, or other credentials.
_RUNTIME_ENV = frozenset({
    "SYSTEMROOT", "WINDIR", "SYSTEMDRIVE", "TEMP", "TMP", "USERPROFILE", "LOCALAPPDATA",
})
_BOOTSTRAP = r"""
from hashlib import sha1
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import stat
import sys

root = Path(sys.argv[1])
action = sys.argv[2]
launcher = "preview/launch.py"
package = "distillflow"
init = "distillflow/__init__.py"
preview = "distillflow/edit_cli.py"
prepare = "distillflow/personal_prepare_cli.py"
selection = "distillflow/selected_preview.py"
fixture = "distillflow/personal_fixture_cli.py"
handoff_review = "distillflow/handoff_review_cli.py"
task_result = "distillflow/task_result_handoff.py"
proposal_scope = "distillflow/proposal_scope_review.py"
proposal_copy = "distillflow/proposal_review_copy.py"
workspace = "distillflow/workspace_preview.py"
rt_review = "distillflow/personal_rt_coverage_cli.py"
rt_assessor = "distillflow/personal_rt_coverage.py"
fixture_actions = ("fixture-plan", "fixture-execute", "fixture-status", "fixture-recover", "fixture-resume-recovery")
oid = re.compile(r"[0-9a-f]{40}")
module_name = re.compile(r"distillflow/(?:[A-Za-z_][A-Za-z0-9_]*/)*[A-Za-z_][A-Za-z0-9_]*\.py")
max_total = 32 * 1024 * 1024

def plain(path, directory=False):
    meta = path.lstat()
    if getattr(meta, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError("unexpected reparse point")
    predicate = stat.S_ISDIR if directory else stat.S_ISREG
    if not predicate(meta.st_mode):
        raise ValueError("unexpected source file kind")
    return meta

def read(path, limit):
    meta = plain(path)
    if meta.st_size > limit:
        raise ValueError("source byte limit exceeded")
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) != meta.st_size:
        raise ValueError("source length changed")
    return data

def no_duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate source record key")
        result[key] = value
    return result

def verify_source():
    # The trusted archive SHA-256 is checked by the installer. These Git IDs
    # detect accidental drift in its materialized sources before package import.
    plain(root, directory=True)
    plain(root / "preview", directory=True)
    record = json.loads(read(root / "SOURCE-PROVENANCE.json", 256 * 1024),
                        object_pairs_hook=no_duplicates)
    if (not isinstance(record, dict)
            or record.get("schema") != "DF-PERSONAL-CLOUD-SOURCE/2"
            or not all(isinstance(record.get(key), str) and oid.fullmatch(record[key])
                       for key in ("product_base", "product_base_tree", "candidate_commit", "candidate_tree"))):
        raise ValueError("unknown source provenance")
    pins = record.get("blobs")
    docs = {launcher, "preview/QUICKSTART.md"}
    modules = {init, preview, prepare, selection, fixture, handoff_review, task_result, proposal_scope, proposal_copy, workspace, rt_review, rt_assessor,
               "distillflow/workspace_half.py", "distillflow/workspace_shadow.py", "distillflow/workspace_research.py", "distillflow/task_reuse.py",
               "distillflow/edit_intent_preflight.py", "distillflow/retained_followup.py", "distillflow/patch_transaction.py",
               "distillflow/patch_test_policy.py"}
    if (not isinstance(pins, dict) or not (docs | modules) <= pins.keys()
            or len(pins) > 1023
            or not all((name in docs or module_name.fullmatch(name))
                       and len(name) <= 200 and isinstance(pin, str) and oid.fullmatch(pin)
                       for name, pin in pins.items())):
        raise ValueError("invalid source allowlist")
    members = set(pins) - docs
    allowed_dirs = {path.as_posix() for name in members for path in Path(name).parents}
    actual = set()
    pending = [root / package]
    while pending:
        directory = pending.pop()
        plain(directory, directory=True)
        for leaf in directory.iterdir():
            name = leaf.relative_to(root).as_posix()
            if name in allowed_dirs:
                pending.append(leaf)
            elif name in members:
                actual.add(name)
            else:
                raise ValueError("unexpected packaged source path")
    if actual != members:
        raise ValueError("missing packaged source")
    remaining = max_total
    for name in sorted(actual | docs):
        data = read(root / name, min(remaining, 16 * 1024 * 1024))
        git_hash = sha1(f"blob {len(data)}\0".encode("ascii"), usedforsecurity=False)
        git_hash.update(data)
        if git_hash.hexdigest() != pins[name]:
            raise ValueError("source content changed")
        remaining -= len(data)

try:
    if action not in ("preview", "prepare", "select-preview", "rt-review", "doctor", "handoff-review", "task-result-review", "proposal-scope-review", "proposal-review-copy", "proposal-review-copy-verify", "workspace") + fixture_actions:
        raise ValueError("unknown offline action")
    verify_source()
except (OSError, ValueError, TypeError):
    if action == "doctor":
        print('{"status":"HOLD","error":"BUNDLE_SOURCE_INTEGRITY",'
              '"guidance":"REINSTALL_FROM_INDEPENDENTLY_SHA256_VERIFIED_ARCHIVE"}')
    elif action == "fixture-resume-recovery":
        print('{"status":"HOLD","reason":"RECOVERY_UNAVAILABLE","restored":false,"release":false}')
    elif action == "proposal-review-copy-verify":
        print('{"status":"HOLD","execution":"NOT_RUN","authorized_dispatch":false,"release":false}',
              file=sys.stderr)
    else:
        print('{"status":"HOLD","error":"BUNDLE_SOURCE_INTEGRITY"}', file=sys.stderr)
    raise SystemExit(2)

if action == "doctor":
    # Only installed consistency against this package's own source record.
    # Never import the application or dispatch a product action as a probe.
    print('{"status":"INSTALLED_SOURCE_CONSISTENT","scope":"INSTALLED_SOURCE_RECORD_ONLY"}')
    raise SystemExit(0)

# Only the verified package root is added as a package search location.
# Do not add the bundle's writable top-level directory to sys.path.
spec = spec_from_file_location(package, root / init,
                              submodule_search_locations=[str(root / package)])
if spec is None or spec.loader is None:
    raise SystemExit("Packaged DistillFlow module is unavailable")
loaded = module_from_spec(spec)
sys.modules[package] = loaded
spec.loader.exec_module(loaded)
if action == "preview":
    from distillflow import edit_cli as selected
    expected = preview
    args = ["preview", *sys.argv[3:]]
elif action == "select-preview":
    from distillflow import selected_preview as selected
    expected = selection
    args = sys.argv[3:]
elif action == "prepare":
    from distillflow import personal_prepare_cli as selected
    expected = prepare
    args = sys.argv[3:]
elif action == "rt-review":
    from distillflow import personal_rt_coverage_cli as selected
    expected = rt_review
    args = sys.argv[3:]
elif action == "task-result-review":
    from distillflow import task_result_handoff as selected
    expected = task_result
    args = sys.argv[3:]
elif action in ("proposal-review-copy", "proposal-review-copy-verify"):
    from distillflow import proposal_review_copy as selected
    expected = proposal_copy
    args = sys.argv[3:]
elif action == "proposal-scope-review":
    from distillflow import proposal_scope_review as selected
    expected = proposal_scope
    args = sys.argv[3:]
elif action == "workspace":
    from distillflow import workspace_preview as selected
    expected = workspace
    args = sys.argv[3:]
elif action == "handoff-review":
    from distillflow import handoff_review_cli as selected
    expected = handoff_review
    args = sys.argv[3:]
else:
    from distillflow import personal_fixture_cli as selected
    expected = fixture
    args = [action, *sys.argv[3:]]
if Path(selected.__file__).resolve() != root / expected:
    raise SystemExit("Unexpected packaged DistillFlow module location")
if action == "fixture-resume-recovery":
    raise SystemExit(selected.resume_main(args[1:], installed_root=root))
if action == "proposal-review-copy-verify":
    raise SystemExit(selected.verify_main(args, installed_root=root))
if action in ("rt-review", "handoff-review", "task-result-review", "proposal-scope-review", "proposal-review-copy", "workspace", "select-preview"):
    raise SystemExit(selected.main(args, installed_root=root))
# Explicit installed-workspace mode selection, with new confirmation pins.
# An existing directory never stands in for fresh execution.
if action in ("fixture-plan", "fixture-execute") and args[1:2] == ["--workspace-pinned-data"]:
    raise SystemExit(selected.main([action, *args[2:]], _pinned_data=True,
                                   _fresh_only=(action == "fixture-execute")))
if action == "fixture-execute" and args[1:2] == ["--workspace-fresh-only"]:
    raise SystemExit(selected.main([action, *args[2:]], _fresh_only=True))
raise SystemExit(selected.main(args))
"""


def _absolute_path(value):
    path = Path(value)
    if not path.is_absolute() or ".." in path.parts:
        raise argparse.ArgumentTypeError("expected an absolute path without '..'")
    # Preserve original spelling for the native FILE path checks.
    return value


def _json_path(value):
    _absolute_path(value)
    if Path(value).suffix != ".json":
        raise argparse.ArgumentTypeError("expected a .json path")
    return value


def _pin(value):
    if re.fullmatch(r"[0-9a-f]{64}", value) is None:
        raise argparse.ArgumentTypeError("expected 64 lowercase SHA-256 hex digits")
    return value


class _DuplicatePreviewInput(ValueError):
    pass


class _PreviewValueOnce(argparse.Action):
    def __call__(self, parser, namespace, values, option_string=None):
        if getattr(namespace, self.dest, None) is not None:
            raise _DuplicatePreviewInput()
        setattr(namespace, self.dest, values)


class _FixtureAdviceArguments(ValueError):
    pass


class _FixtureAdviceParser(argparse.ArgumentParser):
    def error(self, message):
        raise _FixtureAdviceArguments()


class _AdviceValueOnce(argparse.Action):
    def __call__(self, parser, namespace, values, option_string=None):
        if getattr(namespace, self.dest, None) is not None:
            raise _FixtureAdviceArguments()
        setattr(namespace, self.dest, values)


def _fixture_advice_argument_hold():
    print('{"status":"HOLD","reason":"ARGUMENTS","release":false}', file=sys.stderr)
    return 2


def _doctor_hold(error, guidance):
    print(json.dumps({"status": "HOLD", "error": error, "guidance": guidance},
                     separators=(",", ":")))
    return 2


def _task_result_hold():
    print('{"status":"HOLD","authorized_dispatch":false,"release":false}', file=sys.stderr)
    return 2


def _scope_review_hold():
    print('{"status":"HOLD","execution":"NOT_RUN","authorized_dispatch":false,"release":false}', file=sys.stderr)
    return 2


_SCOPE_FLAGS = ("--source", "--source-sha256", "--proposal", "--proposal-sha256", "--target", "--symbol")


_COPY_VERIFY_FLAGS = ("--copy", "--copy-sha256")


def _scope_review_ready(tokens, *, verify_copy=False):
    flags = (*_SCOPE_FLAGS, *_COPY_VERIFY_FLAGS) if verify_copy else _SCOPE_FLAGS
    if (len(tokens) != 2 * len(flags) or set(tokens[::2]) != set(flags)
            or any(not v or v.startswith("-") or "\0" in v for v in tokens[1::2])):
        return False
    picked = dict(zip(tokens[::2], tokens[1::2]))
    try:
        _absolute_path(picked["--source"])
        _absolute_path(picked["--proposal"])
        _pin(picked["--source-sha256"])
        _pin(picked["--proposal-sha256"])
        if verify_copy:
            _absolute_path(picked["--copy"])
            _pin(picked["--copy-sha256"])
    except (argparse.ArgumentTypeError, ValueError):
        return False
    return True


def _edit_intent_argument_hold():
    print('{"status":"HOLD","error":"EDIT_INTENT_PIN_UNAVAILABLE","authorized_dispatch":false}',
          file=sys.stderr)
    return 2


class _RetainEditIntentOnce(argparse.Action):
    def __call__(self, parser, namespace, values, option_string=None):
        if getattr(namespace, self.dest, False):
            raise _FixtureAdviceArguments()
        setattr(namespace, self.dest, True)


def _intent_option_attempted(argv):
    options = ("--retain-edit-intent-pin", "--expected-edit-intent-sha256")
    return any(spelling.startswith(("--retain-edit-intent", "--expected-edit-intent"))
               or (spelling.startswith("--") and len(spelling) > 2
                   and any(option.startswith(spelling) for option in options))
               for spelling in (token.partition("=")[0] for token in argv))


_SELECT_FLAGS = ("--source", "--sha256", "--length", "--project", "--symbol", "--task", "--work")


def _selection_ready(tokens):
    # Shape, not permission. The verified module must separately preflight
    # actual FILE metadata and the unchanged task before prompting.
    if (len(tokens) != 2 * len(_SELECT_FLAGS) or set(tokens[::2]) != set(_SELECT_FLAGS)
            or any(not v or v.startswith("-") for v in tokens[1::2])):
        return False
    picked = dict(zip(tokens[::2], tokens[1::2]))
    try:
        source, work = (Path(_absolute_path(picked[k])) for k in ("--source", "--work"))
        for path, key in ((source, "--source"), (work, "--work")):
            if (not re.fullmatch("[a-zA-Z]:", path.drive) or path == path.parent
                    or str(path) != picked[key].replace("/", "\\")):
                return False
        symbol, task, count = (picked[k] for k in ("--symbol", "--task", "--length"))
        symbol.encode("utf-8")
        _pin(picked["--sha256"])
        return bool(source.suffix.lower() == ".py" and not source.is_relative_to(work)
                    and re.fullmatch("[1-9][0-9]{0,3}", count) and int(count) <= 8192
                    and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", picked["--project"])
                    and len(symbol) <= 256 and symbol.isidentifier() and not keyword.iskeyword(symbol)
                    and task.strip() and len(task.encode("utf-8")) <= 8192)
    except (argparse.ArgumentTypeError, ValueError):
        return False


def _resume_hold():
    print('{"status":"HOLD","reason":"RECOVERY_UNAVAILABLE","restored":false,"release":false}', flush=True)
    return 2


def _resume_ready(tokens):
    names = {"--root", "--transaction-id", "--intent-sha256"}
    if (len(tokens) != 6 or set(tokens[::2]) != names
            or any(not v or len(v) > 4096 or v.startswith("-") or "\0" in v for v in tokens[1::2])):
        return False
    values = dict(zip(tokens[::2], tokens[1::2]))
    try:
        return (re.match(r"^[A-Za-z]:[\\/]", _absolute_path(values["--root"])) is not None
                and re.fullmatch(r"[0-9a-f]{32}", values["--transaction-id"]) is not None
                and _pin(values["--intent-sha256"]) == values["--intent-sha256"])
    except (argparse.ArgumentTypeError, ValueError):
        return False


def main(argv=None):
    raw = list(sys.argv[1:] if argv is None else argv)
    resume_recovery = raw[:1] == ["fixture-resume-recovery"]
    if resume_recovery and not (os.name == "nt" and sys.version_info >= (3, 11)
            and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
            and _resume_ready(raw[1:])):
        return _resume_hold()
    is_selected = raw[:1] == ["select-preview"]
    if is_selected:
        reason = None
        if os.name != "nt":
            reason = "WINDOWS_REQUIRED"
        elif (sys.version_info < (3, 11) or not (sys.flags.isolated and sys.flags.no_site
                                               and sys.dont_write_bytecode) or not _selection_ready(raw[1:])):
            reason = "ARGUMENTS_OR_RUNTIME"
        if reason:
            print(json.dumps(dict(status="REJECTED", prepared=False, site_state="NOT_STARTED",
                                  reason=reason, authorized_dispatch=False)), file=sys.stderr)
            return 2
    if raw[:1] == ["workspace"]:
        if os.name != "nt":
            print("WORKSPACE_WINDOWS_ONLY", file=sys.stderr)
            return 2
        review_args = (len(raw) == 6 and raw[1:3] == ["--review-result", "--file"]
                       and not raw[3].startswith("-") and raw[4] == "--sha256"
                       and re.fullmatch("[0-9a-f]{64}", raw[5]) is not None)
        if (not review_args and raw not in (["workspace"], ["workspace", "--half"], ["workspace", "--half", "--keep-result"], ["workspace", "--half", "--shadow"],
                       ["workspace", "--half", "--pinned-data"], ["workspace", "--research"])) or sys.version_info < (3, 11) or not (
                sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode):
            print("WORKSPACE_ARGUMENTS_OR_RUNTIME", file=sys.stderr)
            return 2
    copy_review = raw[:1] == ["proposal-review-copy"]
    if copy_review:
        tokens = raw[1:]
        if (os.name != "nt" or sys.version_info < (3, 11)
                or not (sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode)
                or len(tokens) != 14 or tokens[::2].count("--output") != 1):
            return _scope_review_hold()
        i = tokens[::2].index("--output") * 2
        try:
            output = Path(_absolute_path(tokens[i + 1]))
            if (tokens[i + 1].startswith("-") or not re.fullmatch("[a-zA-Z]:", output.drive)
                    or output == output.parent or str(output) != tokens[i + 1].replace("/", "\\")):
                return _scope_review_hold()
        except (argparse.ArgumentTypeError, ValueError):
            return _scope_review_hold()
        if not _scope_review_ready(tokens[:i] + tokens[i + 2:]):
            return _scope_review_hold()
    copy_verify = raw[:1] == ["proposal-review-copy-verify"]
    if copy_verify and not (_scope_review_ready(raw[1:], verify_copy=True)
            and sys.version_info >= (3, 11) and (os.name == "nt" or sys.platform.startswith("linux"))
            and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode):
        return _scope_review_hold()
    scope_review = raw[:1] == ["proposal-scope-review"]
    if scope_review and not (_scope_review_ready(raw[1:]) and sys.version_info >= (3, 11)
            and (os.name == "nt" or sys.platform.startswith("linux"))
            and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode):
        return _scope_review_hold()
    result_review = raw[:1] == ["task-result-review"]
    if result_review and not (
            len(raw) in (3, 5) and raw[1] == "--file" and not raw[2].startswith("-")
            and (len(raw) == 3 or (raw[3] == "--sha256" and re.fullmatch("[a-f0-9]{64}", raw[4])))
            and sys.version_info >= (3, 11) and (os.name == "nt" or sys.platform.startswith("linux"))
            and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode):
        return _task_result_hold()
    followup_option = "--retained-followup-task"
    followup_input = any(flag.startswith("--retained-followup") or
                         (flag.startswith("--") and len(flag) > 2 and followup_option.startswith(flag))
                         for flag in (arg.partition("=")[0] for arg in raw))
    if followup_input and raw[:1] != ["preview"]:
        return _edit_intent_argument_hold()
    edit_intent_input = followup_input or _intent_option_attempted(raw)
    if edit_intent_input and (raw[0] not in ("prepare", "preview")
                              or any(token in ("-h", "--help") for token in raw[1:])):
        return _edit_intent_argument_hold()
    if raw and raw[0] == "doctor" and raw != ["doctor"]:
        # argparse otherwise echoes unexpected values; doctor has no input.
        return _doctor_hold("DOCTOR_TAKES_NO_ARGUMENTS", "RUN_DOCTOR_WITH_NO_ARGUMENTS")
    review_input = result_review or scope_review or copy_verify or bool(raw and raw[0] == "handoff-review")
    redact_advice = bool(raw and (raw[0] == "fixture-plan" or
                         any(token.startswith("--prior-") for token in raw)))
    factory = _FixtureAdviceParser if redact_advice or review_input or edit_intent_input else argparse.ArgumentParser
    parser = factory(description=__doc__, allow_abbrev=False)
    verbs = parser.add_subparsers(dest="action", required=True)
    pane = verbs.add_parser("workspace", allow_abbrev=False, help="pair an offline public sample pane")
    pane.add_argument("--half", action="store_true", help="review the fixed public half trial")
    pane.add_argument("--review-result", action="store_true", help="read a pinned public half result in the Windows workspace")
    pane.add_argument("--file", help="absolute local result file for --review-result")
    pane.add_argument("--sha256", help="independently obtained result digest for --review-result")
    pane.add_argument("--shadow", action="store_true", help="compare an observation-only shadow plan")
    pane.add_argument("--pinned-data", action="store_true", help="check the fixed half expressions without running their source")
    pane.add_argument("--keep-result", action="store_true", help="retain only the verified public half result")
    result = verbs.add_parser("task-result-review", allow_abbrev=False, help="read one public half result offline")
    result.add_argument("--file", required=True, action=_AdviceValueOnce, type=_absolute_path)
    result.add_argument("--sha256", action=_AdviceValueOnce, type=_pin)
    copy = verbs.add_parser("proposal-review-copy", allow_abbrev=False,
                            help="confirm a private non-executable review copy on Windows")
    for flag in (*_SCOPE_FLAGS, "--output"):
        copy.add_argument(flag, required=True, action=_AdviceValueOnce)
    copy_receiver = verbs.add_parser("proposal-review-copy-verify", allow_abbrev=False,
                                     help="read only and verify one local proposal review copy")
    for flag in (*_SCOPE_FLAGS, *_COPY_VERIFY_FLAGS):
        copy_receiver.add_argument(flag, required=True, action=_AdviceValueOnce)
    scope = verbs.add_parser("proposal-scope-review", allow_abbrev=False, help="review one local Python proposal without execution")
    for flag in _SCOPE_FLAGS:
        scope.add_argument(flag, required=True, action=_AdviceValueOnce)
    pane.add_argument("--research", action="store_true", help="check one local public reference separately")
    verbs.add_parser("doctor", allow_abbrev=False, help="check installed source consistency")
    review = verbs.add_parser("handoff-review", allow_abbrev=False)
    review.add_argument("--work", required=True, action=_AdviceValueOnce)
    review.add_argument("--fallback", action="store_true", help="Review one fixed synthetic alternate separately")
    preview = verbs.add_parser("preview", allow_abbrev=False)
    preview.add_argument("--spec", required=True, action=_PreviewValueOnce)
    preview.add_argument("--manifest-sha256", required=True, action=_PreviewValueOnce)
    preview.add_argument("--out", required=True, action=_PreviewValueOnce)
    preview.add_argument("--expected-edit-intent-sha256", action=_PreviewValueOnce, type=_pin)
    preview.add_argument(followup_option, action=_PreviewValueOnce,
                         help="one new public fixture task; requires both retained pins and fresh confirmation")
    pick = verbs.add_parser("select-preview", allow_abbrev=False,
                            help="confirm one versioned local Python file for a private offline preview")
    for flag in _SELECT_FLAGS:
        pick.add_argument(flag, required=True)
    prepare = verbs.add_parser("prepare", allow_abbrev=False)
    prepare.add_argument("--source", required=True, type=_absolute_path)
    prepare.add_argument("--sha256", required=True, type=_pin)
    prepare.add_argument("--length", required=True, type=int)
    prepare.add_argument("--project", required=True)
    prepare.add_argument("--symbol", required=True)
    prepare.add_argument("--task", required=True)
    prepare.add_argument("--work", required=True, type=_absolute_path)
    prepare.add_argument("--approve-local-snapshot", action="store_true", required=True)
    # The child receives the exact raw switches and enforces one occurrence
    # plus the complete separately approved dependency group before FILE.
    prepare.add_argument("--dependency")
    prepare.add_argument("--dependency-sha256")
    prepare.add_argument("--dependency-length")
    prepare.add_argument("--approve-local-dependency", action="store_true")
    prepare.add_argument("--retain-edit-intent-pin", action=_RetainEditIntentOnce, nargs=0, default=False)
    rt = verbs.add_parser("rt-review", allow_abbrev=False)
    rt.add_argument("--bundle-dir", required=True)
    rt.add_argument("--pins", required=True)
    for verb in ("fixture-plan", "fixture-execute", "fixture-status", "fixture-recover", "fixture-resume-recovery"):
        fixture = verbs.add_parser(verb, allow_abbrev=False)
        fixture.add_argument("--root", required=True, type=_absolute_path)
        fixture.add_argument("--transaction-id", required=True)
        if verb in ("fixture-plan", "fixture-execute"):
            fixture.add_argument("--workspace", required=True, type=_absolute_path)
            fixture.add_argument("--spec", required=True, type=_json_path)
            fixture.add_argument("--manifest-sha256", required=True, type=_pin)
            fixture.add_argument("--preview", required=True, type=_json_path)
            fixture.add_argument("--preview-sha256", required=True, type=_pin)
            fixture.add_argument("--fixture-sha256", required=True, type=_pin)
            if verb == "fixture-plan":
                fixture.add_argument("--prior-transaction-id", action=_AdviceValueOnce)
                fixture.add_argument("--prior-intent-sha256", action=_AdviceValueOnce, type=_pin)
            if verb == "fixture-execute":
                fixture.add_argument("--approve-apply", required=True, type=_pin)
                fixture.add_argument("--approve-test", required=True, type=_pin)
        else:
            fixture.add_argument("--intent-sha256", required=True, type=_pin)
    try:
        args = parser.parse_args(raw)
        if args.action == "fixture-plan" and ((args.prior_transaction_id is None) != (args.prior_intent_sha256 is None)):
            raise _FixtureAdviceArguments()
    except _FixtureAdviceArguments:
        if scope_review or copy_verify:
            return _scope_review_hold()
        if result_review:
            return _task_result_hold()
        if edit_intent_input:
            return _edit_intent_argument_hold()
        return _fixture_advice_argument_hold()
    except _DuplicatePreviewInput:
        if edit_intent_input:
            return _edit_intent_argument_hold()
        print('{"status":"HOLD","error":"DUPLICATE_PREVIEW_INPUT"}', file=sys.stderr)
        return 2
    followup = args.action == "preview" and args.retained_followup_task is not None
    if followup_input and (not followup or args.expected_edit_intent_sha256 is None
                           or not args.retained_followup_task):
        return _edit_intent_argument_hold()
    if args.action == "preview":
        # Parse occurrences first; only genuine option tokens count. Validation
        # uses the same path/pin contract after no last-value choice is possible.
        for flag, validate, value in (
                ("--spec", _json_path, args.spec),
                ("--manifest-sha256", _pin, args.manifest_sha256),
                ("--out", _json_path, args.out)):
            try:
                validate(value)
            except argparse.ArgumentTypeError as exc:
                if edit_intent_input:
                    return _edit_intent_argument_hold()
                if redact_advice:
                    return _fixture_advice_argument_hold()
                preview.error(f"argument {flag}: {exc}")
    if args.action == "doctor" and (
            sys.version_info < (3, 11)
            or not (os.name == "nt" or sys.platform.startswith("linux"))
            or not (sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode)):
        return _doctor_hold("DOCTOR_RUNTIME_REQUIREMENTS",
                            "USE_WINDOWS_OR_LINUX_WITH_PYTHON_311_AND_I_B_S")
    if sys.version_info < (3, 11):
        if edit_intent_input:
            return _edit_intent_argument_hold()
        if redact_advice or review_input:
            return _fixture_advice_argument_hold()
        parser.error("offline commands require Python 3.11 or newer")
    if os.name != "nt" and not (args.action in ("rt-review", "doctor", "handoff-review", "task-result-review", "proposal-scope-review", "proposal-review-copy-verify") and sys.platform.startswith("linux")):
        if edit_intent_input:
            return _edit_intent_argument_hold()
        if redact_advice:
            return _fixture_advice_argument_hold()
        parser.error("offline FILE and trial commands require Windows; rt-review and doctor also support Linux")
    if not (sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode):
        if edit_intent_input:
            return _edit_intent_argument_hold()
        if redact_advice:
            return _fixture_advice_argument_hold()
        parser.error("start this launcher with Python -I -B -S")

    if followup:
        # Preserve the exact flag values, spelling and order. Only the fully
        # parsed new preview mode (two independent pins) can wait for stdin.
        forwarded = raw[1:]
    elif args.action == "preview":
        forwarded = ["--spec", args.spec, "--manifest-sha256", args.manifest_sha256,
                     "--out", args.out]
        if args.expected_edit_intent_sha256 is not None:
            forwarded.extend(("--expected-edit-intent-sha256", args.expected_edit_intent_sha256))
    else:
        # Intake and trial parsers reject duplicate fields, as does RT review.
        # Preserve raw spelling instead of collapsing repeated values.
        forwarded = raw[1:]
    if args.action == "doctor":
        # Spawn by absolute interpreter; only Windows needs its OS bootstrap
        # variable. Do not enumerate or forward the caller's environment.
        child_env = {}
        if os.name == "nt":
            system_root = os.getenv("SYSTEMROOT")
            if system_root:
                child_env["SYSTEMROOT"] = system_root
    else:
        child_env = {key: value for key, value in os.environ.items() if key.upper() in _RUNTIME_ENV}
    root = Path(__file__).resolve().parent.parent
    try:
        return subprocess.run(
            [sys.executable, "-I", "-B", "-S", "-c", _BOOTSTRAP, str(root), args.action,
             *forwarded],
            cwd=None if args.action == "workspace" else root,
            stdin=None if args.action == "handoff-review" or followup or is_selected or copy_review or resume_recovery else subprocess.DEVNULL,
            env=child_env,
            check=False,
        ).returncode
    except (OSError, ValueError):
        if resume_recovery:
            return _resume_hold()
        if args.action == "doctor":
            return _doctor_hold("OFFLINE_LAUNCH_FAILED", "CHECK_SUPPORTED_PYTHON_AND_VERIFIED_INSTALL")
        if scope_review or copy_review or copy_verify:
            return _scope_review_hold()
        print(json.dumps({"status": "HOLD", "error": "OFFLINE_LAUNCH_FAILED"}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
