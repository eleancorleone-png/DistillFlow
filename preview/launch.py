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
bound_integer = action == "integer-data-review" and sys.argv[3:4] in (
    ["--binding-preview"], ["--bound-evaluate"])
mismatch_verdict = (action == "task-intent-prepare" and len(sys.argv[3:]) == 8
                    and sys.argv[3::2] == [
                        "--file", "--sha256", "--mismatch-verdict", "--mismatch-verdict-sha256"])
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
    if action == "task-intent-prepare" and sys.argv[3:] == ["--stdin"]:
        modules.update(("distillflow/selected_task_intent.py", "distillflow/intent.py",
                        "distillflow/state.py"))
    if mismatch_verdict:
        modules.update(("distillflow/selected_task_intent.py", "distillflow/selected_integer_review.py",
                        "distillflow/pure_integer_data.py", task_result,
                        "distillflow/intent.py", "distillflow/state.py"))
    if action == "task-bound-verdict-readback":
        modules.update(("distillflow/selected_integer_review.py", "distillflow/selected_task_intent.py",
                        "distillflow/pure_integer_data.py", task_result))
    if action == "synthetic-project-verdict-readback":
        modules.add("distillflow/synthetic_project_verdict_client.py")
    if action == "local-verify-result":
        modules.add("distillflow/local_verify_result.py")
    if action in ("current-offline-draft-verify", "local-verify-result"):
        modules.update(("distillflow/current_offline_draft_verify.py", "distillflow/one_local_reviewed_revision.py",
                        "distillflow/personal_draft_workspace.py", "distillflow/local_draft_revision_review.py",
                        "distillflow/task_intent_review.py", "distillflow/selected_task_intent.py",
                        "distillflow/selected_integer_review.py", "distillflow/pure_integer_data.py",
                        "distillflow/handoff_review_cli.py", "distillflow/intent.py",
                        "distillflow/task_result_handoff.py", "distillflow/state.py"))
    if action == "guided-first-offline-draft":
        modules.update(("distillflow/guided_first_offline_draft.py", "distillflow/one_local_reviewed_revision.py",
                        "distillflow/personal_draft_workspace.py", "distillflow/local_draft_revision_review.py",
                        "distillflow/task_intent_review.py", "distillflow/selected_task_intent.py",
                        "distillflow/handoff_review_cli.py", "distillflow/intent.py",
                        "distillflow/task_result_handoff.py", "distillflow/state.py"))
    if action == "local-draft-revision-v2":
        modules.update(("distillflow/one_local_reviewed_revision.py", "distillflow/personal_draft_workspace.py",
                        "distillflow/local_draft_revision_review.py", "distillflow/task_intent_review.py",
                        "distillflow/selected_task_intent.py", "distillflow/handoff_review_cli.py",
                        "distillflow/task_result_handoff.py", "distillflow/state.py"))
    if action == "local-draft-revision-review":
        modules.update(("distillflow/local_draft_revision_review.py", "distillflow/personal_draft_workspace.py",
                        "distillflow/task_intent_review.py", "distillflow/selected_task_intent.py",
                        "distillflow/task_result_handoff.py", "distillflow/state.py"))
    if action == "personal-draft":
        modules.update(("distillflow/personal_draft_workspace.py", "distillflow/selected_task_intent.py",
                        "distillflow/task_result_handoff.py", "distillflow/state.py"))
    if action == "local-project":
        modules.update(("distillflow/local_project.py", "distillflow/_local_project_win.py",
                        "distillflow/protected_project_reopen.py", "distillflow/state.py"))
    if action == "fixture-occurrence-review":
        modules.add("distillflow/fixture_occurrence_review.py")
    if action == "workspace" and sys.argv[3:4] in (["--preview-task"], ["--review-draft"]):
        modules.add("distillflow/selected_task_intent.py")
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
    return record["candidate_commit"]

try:
    if action not in ("preview", "prepare", "select-preview", "rt-review", "doctor", "handoff-review", "task-result-review", "proposal-scope-review", "proposal-review-copy", "proposal-review-copy-verify", "workspace", "first-task", "handoff-restore-preview", "handoff-restage", "task-reference-prepare", "handoff-continue-prepare", "task-intent-prepare", "task-intent-review", "integer-data-review", "fixture-occurrence-review", "task-bound-verdict-readback", "synthetic-project-verdict-readback", "local-project", "personal-draft", "local-draft-revision-review", "local-draft-revision-v2", "guided-first-offline-draft", "current-offline-draft-verify", "local-verify-result") + fixture_actions:
        raise ValueError("unknown offline action")
    verified_candidate_commit = verify_source()
    if bound_integer or mismatch_verdict or action == "task-bound-verdict-readback":
        import os
        if os.name == "nt":
            helper_spec = spec_from_file_location("_df_task_bound_integer_verified", root / launcher)
            if helper_spec is None or helper_spec.loader is None:
                raise ValueError("launcher location")
            helper = module_from_spec(helper_spec)
            helper_spec.loader.exec_module(helper)
            if not helper._ordinary_windows_token():
                raise ValueError("ordinary Windows token required")
        elif not sys.platform.startswith("linux") or os.geteuid() == 0:
            raise ValueError("non-root Linux runtime required")
    if action == "synthetic-project-verdict-readback":
        helper_spec = spec_from_file_location("_df_synthetic_project_read_verified", root / launcher)
        if helper_spec is None or helper_spec.loader is None:
            raise ValueError("launcher location")
        helper = module_from_spec(helper_spec)
        helper_spec.loader.exec_module(helper)
        if not helper._ordinary_windows_token():
            raise ValueError("ordinary Windows token required")
    if action == "workspace" and sys.argv[3:4] in (["--preview-task"], ["--review-draft"], ["--review-task-bound-integer-proposal"]):
        helper_spec = spec_from_file_location("_df_workspace_token_verified", root / launcher)
        if helper_spec is None or helper_spec.loader is None:
            raise ValueError("launcher location")
        helper = module_from_spec(helper_spec)
        helper_spec.loader.exec_module(helper)
        if not helper._ordinary_windows_token():
            raise ValueError("ordinary Windows token required")
except (OSError, ValueError, TypeError, AttributeError):
    if action == "doctor":
        print('{"status":"HOLD","error":"BUNDLE_SOURCE_INTEGRITY",'
              '"guidance":"REINSTALL_FROM_INDEPENDENTLY_SHA256_VERIFIED_ARCHIVE"}')
    elif action == "fixture-resume-recovery":
        print('{"status":"HOLD","reason":"RECOVERY_UNAVAILABLE","restored":false,"release":false}')
    elif action == "first-task":
        print("FIRST_TASK_WORKDIR_HOLD", file=sys.stderr)
    elif action == "handoff-continue-prepare":
        print('{"status":"HOLD","reason":"CONTINUATION_UNAVAILABLE","dispatch":false,"release":false,"execution_eligible":false,"formal_acceptance":false}')
    elif action == "task-intent-prepare":
        print('{"status":"HOLD","reason":"TASK_INTENT_UNAVAILABLE","dispatch":false,"release":false,"execution_eligible":false,"formal_acceptance":false}')
    elif action == "task-intent-review":
        print('{"status":"HOLD","reason":"TASK_INTENT_REVIEW_UNAVAILABLE","dispatch":false,"release":false,"execution_eligible":false,"formal_acceptance":false}')
    elif action == "fixture-occurrence-review":
        print('{"status":"HOLD","origin":"UNVERIFIED","pin_provenance":"NOT_VERIFIED",'
              '"physical_tokens":null,"authority_proven":false,"execution_authorized":false,'
              '"retry_authorized":false,"release_authorized":false,"formal_acceptance":false}', file=sys.stderr)
    elif action == "local-verify-result":
        print("LOCAL_VERIFY_RESULT_HOLD", file=sys.stderr)
    elif action == "current-offline-draft-verify":
        print("CURRENT_OFFLINE_DRAFT_VERIFY_HOLD", file=sys.stderr)
    elif action == "guided-first-offline-draft":
        print("GUIDED_FIRST_OFFLINE_DRAFT_HOLD", file=sys.stderr)
    elif action == "local-draft-revision-v2":
        print("LOCAL_DRAFT_REVISION_HOLD", file=sys.stderr)
    elif action == "local-draft-revision-review":
        print("LOCAL_DRAFT_INTENT_REVIEW_HOLD", file=sys.stderr)
    elif action == "personal-draft":
        print("PERSONAL_DRAFT_WORKSPACE_HOLD", file=sys.stderr)
    elif action == "local-project":
        print("LOCAL_PROJECT_UNAVAILABLE", file=sys.stderr)
    elif action == "synthetic-project-verdict-readback":
        print("SYNTHETIC_PROJECT_VERDICT_READBACK_UNAVAILABLE", file=sys.stderr)
    elif action == "task-bound-verdict-readback":
        print("TASK_BOUND_VERDICT_READBACK_UNAVAILABLE", file=sys.stderr)
    elif action == "integer-data-review":
        reason = ("TASK_BOUND_INTEGER_REVIEW_UNAVAILABLE" if bound_integer
                  else "INTEGER_DATA_REVIEW_UNAVAILABLE")
        print('{"status":"HOLD","reason":"' + reason
              + '","dispatch":false,"release":false,"execution_eligible":false,"formal_acceptance":false}')
    elif action == "workspace" and sys.argv[3:4] in (["--review-integer-proposal"], ["--review-task-bound-integer-proposal"]):
        print("WORKSPACE_INTEGER_REVIEW_HOLD", file=sys.stderr)
    elif action == "workspace" and sys.argv[3:4] == ["--review-draft"]:
        print("WORKSPACE_DRAFT_REVIEW_HOLD", file=sys.stderr)
    elif action == "workspace" and sys.argv[3:4] == ["--preview-task"]:
        print("WORKSPACE_TASK_PREVIEW_HOLD", file=sys.stderr)
    elif action == "handoff-restage":
        print('{"status":"HOLD","reason":"RESTAGE_UNAVAILABLE","synthetic_only":true,"dispatch":false,"release":false,"execution_eligible":false}')
    elif action == "handoff-restore-preview":
        print('{"status":"HOLD","reason":"RECOVERY_UNAVAILABLE","dispatch":false,"release":false,"execution_eligible":false}')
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
elif action == "fixture-occurrence-review":
    from distillflow import fixture_occurrence_review as selected
    expected = "distillflow/fixture_occurrence_review.py"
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
elif action == "handoff-continue-prepare":
    from distillflow import paused_continuation as selected
    expected = "distillflow/paused_continuation.py"
    args = sys.argv[3:]
elif action == "task-intent-prepare":
    from distillflow import selected_task_intent as selected
    expected = "distillflow/selected_task_intent.py"
    args = sys.argv[3:]
elif action == "task-intent-review":
    from distillflow import task_intent_review as selected
    expected = "distillflow/task_intent_review.py"
    args = sys.argv[3:]
elif action in ("integer-data-review", "task-bound-verdict-readback"):
    from distillflow import selected_integer_review as selected
    expected = "distillflow/selected_integer_review.py"
    args = sys.argv[3:]
elif action == "local-verify-result":
    from distillflow import local_verify_result as selected
    expected = "distillflow/local_verify_result.py"
    args = sys.argv[3:]
elif action == "current-offline-draft-verify":
    from distillflow import current_offline_draft_verify as selected
    expected = "distillflow/current_offline_draft_verify.py"
    args = sys.argv[3:]
elif action == "guided-first-offline-draft":
    from distillflow import guided_first_offline_draft as selected
    expected = "distillflow/guided_first_offline_draft.py"
    args = sys.argv[3:]
elif action == "local-draft-revision-v2":
    from distillflow import one_local_reviewed_revision as selected
    expected = "distillflow/one_local_reviewed_revision.py"
    args = sys.argv[3:]
elif action == "local-draft-revision-review":
    from distillflow import local_draft_revision_review as selected
    expected = "distillflow/local_draft_revision_review.py"
    args = sys.argv[3:]
elif action == "personal-draft":
    from distillflow import personal_draft_workspace as selected
    expected = "distillflow/personal_draft_workspace.py"
    args = sys.argv[3:]
elif action == "local-project":
    from distillflow import local_project as selected
    expected = "distillflow/local_project.py"
    args = sys.argv[3:]
elif action == "synthetic-project-verdict-readback":
    from distillflow import synthetic_project_verdict_client as selected
    expected = "distillflow/synthetic_project_verdict_client.py"
    args = sys.argv[3:]
elif action == "task-reference-prepare":
    from distillflow import workspace_research as selected
    expected = "distillflow/workspace_research.py"
    args = sys.argv[3:]
elif action in ("workspace", "first-task"):
    from distillflow import workspace_preview as selected
    expected = workspace
    args = sys.argv[3:]
elif action in ("handoff-review", "handoff-restore-preview", "handoff-restage"):
    from distillflow import handoff_review_cli as selected
    expected = handoff_review
    args = sys.argv[3:]
else:
    from distillflow import personal_fixture_cli as selected
    expected = fixture
    args = [action, *sys.argv[3:]]
if Path(selected.__file__).resolve() != root / expected:
    raise SystemExit("Unexpected packaged DistillFlow module location")
if action == "first-task":
    try:
        if (len(args) != 2 or not re.fullmatch("[0-9a-f]{64}", args[1])
                or str(Path.cwd()) != args[0]):
            raise ValueError("workspace selection")
        helper_spec = spec_from_file_location("_df_first_task_verified", root / launcher)
        if helper_spec is None or helper_spec.loader is None:
            raise ValueError("launcher location")
        helper = module_from_spec(helper_spec)
        helper_spec.loader.exec_module(helper)
        with helper._first_directory(args[0], root) as live:
            if live != args[1] or str(Path.cwd()) != args[0]:
                raise ValueError("workspace identity")
            raise SystemExit(selected.main(["--half", "--pinned-data"], installed_root=root,
                                           first_task=(args[0], args[1])))
    except (OSError, ValueError, TypeError, AttributeError):
        print("FIRST_TASK_WORKDIR_HOLD", file=sys.stderr)
        raise SystemExit(2)
if action == "handoff-restore-preview":
    try:
        if len(args) != 2 or not re.fullmatch("[0-9a-f]{64}", args[1]):
            raise ValueError("recovery scope")
        helper_spec = spec_from_file_location("_df_restore_verified", root / launcher)
        if helper_spec is None or helper_spec.loader is None:
            raise ValueError("launcher location")
        helper = module_from_spec(helper_spec)
        helper_spec.loader.exec_module(helper)
        with helper._recovery_directory(args[0], root) as live:
            if live != args[1] or str(Path.cwd()) != args[0]:
                raise ValueError("recovery scope")
            def recheck_recovery_scope():
                with helper._recovery_directory(args[0], root, expected_entries=("fixture.sqlite",)) as current:
                    return current == live and str(Path.cwd()) == args[0]
            raise SystemExit(selected.restore_main(args[0], installed_root=root,
                                                  recheck=recheck_recovery_scope))
    except (OSError, ValueError, TypeError, AttributeError):
        print('{"status":"HOLD","reason":"TARGET_DIRECTORY_RECHECK","dispatch":false,"release":false,"execution_eligible":false}')
        raise SystemExit(2)
if action == "task-reference-prepare":
    try:
        if (len(args) not in (3, 4) or (len(args) == 4 and args[3] != "--unsent-request")
                or (args[0] == "--pair" and len(args) != 3)
                or str(Path.cwd()) != args[1]):
            raise ValueError("reference scope")
        helper_spec = spec_from_file_location("_df_reference_verified", root / launcher)
        if helper_spec is None or helper_spec.loader is None:
            raise ValueError("launcher location")
        helper = module_from_spec(helper_spec)
        helper_spec.loader.exec_module(helper)
        with helper._recovery_directory(args[1], root) as live:
            if live != args[2]:
                raise ValueError("reference directory identity")
            def recheck_reference(entries):
                with helper._recovery_directory(args[1], root, expected_entries=entries) as current:
                    return current == live and str(Path.cwd()) == args[1]
            pair = args[0] == "--pair"
            raise SystemExit(selected.machine_main(None if pair else args[0], args[1],
                                                   recheck=recheck_reference,
                                                   unsent=len(args) == 4, pair=pair))
    except (OSError, ValueError, TypeError, AttributeError):
        print('{"status":"HOLD","reason":"REFERENCE_UNAVAILABLE","read_observation":"NO_READ_REQUESTED","formal_acceptance":false}')
        raise SystemExit(2)
if action == "handoff-restage":
    try:
        if (len(args) != 4 or str(Path.cwd()) != args[2]
                or not re.fullmatch("[0-9a-f]{64}", args[1])
                or not re.fullmatch("[0-9a-f]{64}", args[3])):
            raise ValueError("restage scope")
        helper_spec = spec_from_file_location("_df_restage_verified", root / launcher)
        if helper_spec is None or helper_spec.loader is None:
            raise ValueError("launcher location")
        helper = module_from_spec(helper_spec)
        helper_spec.loader.exec_module(helper)
        with helper._recovery_directory(args[2], root) as live:
            if live != args[3]:
                raise ValueError("restage directory identity")
            def recheck_restage_scope():
                with helper._recovery_directory(args[2], root) as current:
                    return current == live and str(Path.cwd()) == args[2]
            raise SystemExit(selected.restage_main(args[0], args[1], args[2],
                                                  installed_root=root, directory_pin=live,
                                                  recheck=recheck_restage_scope))
    except (OSError, ValueError, TypeError, AttributeError):
        print('{"status":"HOLD","reason":"RESTAGE_UNAVAILABLE","synthetic_only":true,"dispatch":false,"release":false,"execution_eligible":false}')
        raise SystemExit(2)
if action == "fixture-resume-recovery":
    raise SystemExit(selected.resume_main(args[1:], installed_root=root))
if action == "task-bound-verdict-readback":
    raise SystemExit(selected.main_readback(args, installed_root=root))
if action in ("personal-draft", "local-draft-revision-review", "local-draft-revision-v2", "guided-first-offline-draft", "current-offline-draft-verify", "local-verify-result"):
    hold = {"personal-draft":"PERSONAL_DRAFT_WORKSPACE_HOLD",
            "local-draft-revision-review":"LOCAL_DRAFT_INTENT_REVIEW_HOLD",
            "local-verify-result":"LOCAL_VERIFY_RESULT_HOLD",
            "current-offline-draft-verify":"CURRENT_OFFLINE_DRAFT_VERIFY_HOLD",
            "guided-first-offline-draft":"GUIDED_FIRST_OFFLINE_DRAFT_HOLD",
            "local-draft-revision-v2":"LOCAL_DRAFT_REVISION_HOLD"}[action]
    try:
        helper_spec = spec_from_file_location("_df_personal_draft_verified", root / launcher)
        if helper_spec is None or helper_spec.loader is None:
            raise ValueError("launcher location")
        helper = module_from_spec(helper_spec)
        helper_spec.loader.exec_module(helper)
        if not helper._ordinary_windows_token():
            raise ValueError("ordinary Windows token required")
    except (OSError, ValueError, TypeError, AttributeError):
        print(hold, file=sys.stderr)
        raise SystemExit(2)
    raise SystemExit(selected.main(args, installed_root=root, guard=helper._first_directory))
if action == "local-project":
    raise SystemExit(selected.main(args))
if action == "synthetic-project-verdict-readback":
    raise SystemExit(selected.main(args, candidate_commit=verified_candidate_commit))
if action == "proposal-review-copy-verify":
    raise SystemExit(selected.verify_main(args, installed_root=root))
if action == "task-intent-prepare" and args == ["--stdin"]:
    raise SystemExit(selected.pipe_main())
if action in ("rt-review", "handoff-review", "task-result-review", "proposal-scope-review", "proposal-review-copy", "workspace", "select-preview", "handoff-continue-prepare", "task-intent-prepare", "task-intent-review", "integer-data-review", "fixture-occurrence-review"):
    raise SystemExit(selected.main(args, installed_root=root))
# Explicit installed-workspace mode selection, with new confirmation pins.
# An existing directory never stands in for fresh execution.
if action in ("fixture-plan", "fixture-execute", "fixture-status", "fixture-recover") and args[1:2] == ["--workspace-integer-pilot-074"]:
    raise SystemExit(selected.main([action, *args[2:]], _pilot=True,
                                   _pinned_data=action in ("fixture-plan", "fixture-execute"),
                                   _fresh_only=(action == "fixture-execute")))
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


def _first_hold():
    print("FIRST_TASK_WORKDIR_HOLD", file=sys.stderr)
    return 2


def _first_directory(raw, root, *, expected_entries=(), personal_draft=False, expected_entry_sets=None):
    """Hold and fingerprint the explicit directory; never repair its security."""
    import ctypes as c
    from ctypes import wintypes as w
    from contextlib import contextmanager
    from hashlib import sha256
    import stat

    def need(ok):
        if not ok:
            raise ValueError("FIRST_TASK_WORKDIR_HOLD")

    @contextmanager
    def held():
        need(os.name == "nt" and type(raw) is str and 3 < len(raw) <= 4096 and
             re.fullmatch(r"[A-Za-z]:\\[^<>:\"|?*\x00-\x1f/]+", raw))
        path = Path(raw)
        parts = raw[3:].split("\\")
        need(all(v and v not in (".", "..") and not v.endswith((" ", "."))
                 and not Path(v).is_reserved() for v in parts) and str(path) == raw)
        need(not path.is_relative_to(root) and not root.is_relative_to(path))
        kernel = c.WinDLL("kernel32", winmode=0x800)
        adv = c.WinDLL("advapi32", winmode=0x800)
        shell = c.WinDLL("shell32", winmode=0x800)
        userenv = c.WinDLL("userenv", winmode=0x800)

        def bind(dll, name, signature, result):
            fn = getattr(dll, name)
            fn.argtypes, fn.restype = signature, result
            return fn

        d, h, p = w.DWORD, w.HANDLE, w.LPVOID
        pd, pp = c.POINTER(d), c.POINTER(p)
        close = bind(kernel, "CloseHandle", [h], w.BOOL)
        free = bind(kernel, "LocalFree", [p], p)
        drive_type = bind(kernel, "GetDriveTypeW", [w.LPCWSTR], w.UINT)
        long_name = bind(kernel, "GetLongPathNameW", [w.LPCWSTR, w.LPWSTR, d], d)
        need(drive_type(path.anchor) == 3)
        name = c.create_unicode_buffer(32768)
        need(0 < long_name(raw, name, len(name)) < len(name) and name.value == raw)
        for ancestor in (path, *path.parents):
            item = ancestor.lstat()
            need(stat.S_ISDIR(item.st_mode) and not item.st_file_attributes & 0x400)
            markers = (".git", ".distillflow")
            if personal_draft:
                markers += (".handoff", ".df-workspace-bundles-v1", "protected-head.json",
                            "protected-transition.lock", "protected-writer.lock", "project.sqlite3")
                if ancestor != path:
                    markers += (".df-personal-offline-project.json", ".df-personal-offline-draft.json")
            for marker in markers:
                try:
                    (ancestor / marker).lstat()
                except FileNotFoundError:
                    continue
                raise ValueError("FIRST_TASK_WORKDIR_HOLD")

        process = bind(kernel, "GetCurrentProcess", [], h)
        admin = bind(shell, "IsUserAnAdmin", [], w.BOOL)
        open_token = bind(adv, "OpenProcessToken", [h, d, c.POINTER(h)], w.BOOL)
        get_token = bind(adv, "GetTokenInformation", [h, d, p, d, pd], w.BOOL)
        get_profile = bind(userenv, "GetUserProfileDirectoryW", [h, w.LPWSTR, pd], w.BOOL)
        valid_sid = bind(adv, "IsValidSid", [p], w.BOOL)
        sid_len = bind(adv, "GetLengthSid", [p], d)
        sid_string = bind(adv, "ConvertSidToStringSidW", [p, c.POINTER(w.LPWSTR)], w.BOOL)

        def sid_text(ptr, limit=68):
            need(ptr and limit >= 8)
            size = 8 + 4 * c.c_ubyte.from_address(ptr + 1).value
            need(size <= limit and size <= 68 and valid_sid(ptr) and sid_len(ptr) == size)
            value = w.LPWSTR()
            need(sid_string(ptr, c.byref(value)))
            try:
                return value.value
            finally:
                free(c.cast(value, p))

        token = h()
        need(not admin() and open_token(process(), 0x0008, c.byref(token)))
        try:
            elevation, length = d(), d()
            need(get_token(token, 20, c.byref(elevation), c.sizeof(elevation), c.byref(length))
                 and not elevation.value)
            user = c.create_string_buffer(256)
            need(get_token(token, 1, user, len(user), c.byref(length)))
            own_sid = sid_text(c.cast(user, pp)[0])
            profile_size = d(len(name))
            need(get_profile(token, name, c.byref(profile_size)) and path != Path(name.value))
        finally:
            close(token)

        create = bind(kernel, "CreateFileW", [w.LPCWSTR, d, d, p, d, d, h], h)
        final_name = bind(kernel, "GetFinalPathNameByHandleW", [h, w.LPWSTR, d, d], d)

        class Info(c.Structure):
            _fields_ = [("attrs", d), ("created", w.FILETIME), ("accessed", w.FILETIME),
                        ("written", w.FILETIME), ("volume", d), ("size_hi", d), ("size_lo", d),
                        ("links", d), ("index_hi", d), ("index_lo", d)]

        info = bind(kernel, "GetFileInformationByHandle", [h, c.POINTER(Info)], w.BOOL)
        security = bind(adv, "GetSecurityInfo", [h, d, d, pp, pp, pp, pp, pp], d)
        valid_acl = bind(adv, "IsValidAcl", [p], w.BOOL)
        get_ace = bind(adv, "GetAce", [p, d, pp], w.BOOL)
        def checked_private_acl(subject):
            owner, acl, sd = p(), p(), p()
            result = security(subject, 1, 5, c.byref(owner), None, c.byref(acl), None, c.byref(sd))
            try:
                need(result == 0 and sd.value and acl.value and owner.value
                     and sid_text(owner.value) == own_sid and valid_acl(acl))
                acl_size = c.c_ushort.from_address(acl.value + 2).value
                count = c.c_ushort.from_address(acl.value + 4).value
                need(8 <= acl_size <= 4096 and 1 <= count <= 32)
                own_full = False
                for ix in range(count):
                    ace = p()
                    need(get_ace(acl, ix, c.byref(ace)) and ace.value and
                         acl.value + 8 <= ace.value <= acl.value + acl_size - 16)
                    flags = (c.c_ubyte * 2).from_address(ace.value)
                    size = c.c_ushort.from_address(ace.value + 2).value
                    need(flags[0] == 0 and 16 <= size <= acl.value + acl_size - ace.value)
                    who = sid_text(ace.value + 8, size - 8)
                    need(who in (own_sid, "S-1-5-18", "S-1-5-32-544"))
                    mask = d.from_address(ace.value + 4).value
                    own_full |= who == own_sid and not flags[1] & 8 and (
                        mask & 0x001f01ff == 0x001f01ff or bool(mask & 0x10000000))
                need(own_full)
                acl_hash = sha256(c.string_at(acl.value, acl_size)).hexdigest()
            finally:
                if sd.value:
                    free(sd)
            return acl_hash

        # 106 additionally pins every ancestor against path replacement; the
        # original 047 route keeps its existing exact open style.
        ancestors = []
        leaves = []
        handle = None
        try:
            if personal_draft:
                for parent in reversed(path.parents):
                    anchor = create(str(parent), 0x81, 3, None, 3, 0x02200000, None)
                    need(anchor not in (None, h(-1).value))
                    ancestors.append(anchor)
                    facts = Info()
                    need(info(anchor, c.byref(facts)) and facts.attrs & 16
                         and not facts.attrs & 0x400)
            handle = create(raw, 0x00020081 if personal_draft else 0x00020080,
                            3, None, 3, 0x02200000, None)
            need(handle not in (None, h(-1).value))
            before = Info()
            need(info(handle, c.byref(before)) and before.attrs & 16
                 and not before.attrs & 0x400 and before.volume and (before.index_hi or before.index_lo))
            need(0 < final_name(handle, name, len(name), 0) < len(name)
                 and name.value == "\\\\?\\" + raw)
            acl_hash = checked_private_acl(handle)
            with os.scandir(path) as entries:
                if expected_entry_sets is None:
                    chosen = frozenset(expected_entries)
                    need({entry.name for entry in entries} == chosen)
                else:
                    need(personal_draft and len(expected_entry_sets) == 2)
                    actual = set()
                    for entry in entries:
                        actual.add(entry.name)
                        need(any(actual <= allowed for allowed in expected_entry_sets))
                    chosen = frozenset(actual)
                    need(chosen in expected_entry_sets)
            if personal_draft:
                # Hold each selected product control leaf without delete or
                # write sharing while its private owner/DACL is verified and
                # it is read. No ACL is granted, replaced or repaired.
                for leaf in sorted(chosen):
                    child = path / leaf
                    file_handle = create(str(child), 0x00020081, 1, None, 3, 0x00200000, None)
                    need(file_handle not in (None,h(-1).value))
                    leaves.append(file_handle)
                    facts = Info()
                    need(info(file_handle,c.byref(facts)) and not facts.attrs & (16 | 0x400)
                         and facts.links == 1 and facts.volume == before.volume
                         and (facts.index_hi or facts.index_lo))
                    need(0 < final_name(file_handle,name,len(name),0) < len(name)
                         and name.value == "\\\\?\\" + str(child))
                    checked_private_acl(file_handle)
            after = Info()
            need(info(handle, c.byref(after)) and
                 (before.volume, before.index_hi, before.index_lo, before.attrs) ==
                 (after.volume, after.index_hi, after.index_lo, after.attrs))
            root_binding = sha256(json.dumps([raw, own_sid, after.volume, after.index_hi, after.index_lo,
                                             after.created.dwHighDateTime, after.created.dwLowDateTime,
                                             acl_hash], ensure_ascii=True).encode("ascii")).hexdigest()
            yield root_binding if expected_entry_sets is None else (root_binding, chosen)
        finally:
            for file_handle in reversed(leaves):
                close(file_handle)
            if handle not in (None, h(-1).value):
                close(handle)
            for anchor in reversed(ancestors):
                close(anchor)

    return held()


def _recovery_directory(raw, root, *, expected_entries=()):
    if os.name == "nt":
        return _first_directory(raw, root, expected_entries=expected_entries)
    from contextlib import contextmanager
    from hashlib import sha256
    import stat

    @contextmanager
    def held():
        path = Path(raw)
        if (not sys.platform.startswith("linux") or os.geteuid() == 0
                or not path.is_absolute() or path.anchor != "/" or str(path) != raw
                or ".." in path.parts or path in (Path("/"), Path.home())
                or path.is_relative_to(root) or root.is_relative_to(path)):
            raise ValueError("recovery workspace")
        for ancestor in (path, *path.parents):
            if not stat.S_ISDIR(ancestor.lstat().st_mode):
                raise ValueError("recovery workspace")
            for marker in (".git", ".distillflow"):
                if os.path.lexists(ancestor / marker):
                    raise ValueError("recovery workspace")
        fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            st = os.fstat(fd)
            if (st.st_uid != os.geteuid() or stat.S_IMODE(st.st_mode) != 0o700
                    or not os.path.samestat(st, path.lstat())
                    or set(os.listdir(fd)) != set(expected_entries)):
                raise ValueError("recovery workspace")
            yield sha256(json.dumps([raw, st.st_dev, st.st_ino, st.st_uid,
                                     stat.S_IMODE(st.st_mode)]).encode()).hexdigest()
        finally:
            os.close(fd)
    return held()


def _recovery_launch(raw):
    try:
        if (len(raw) != 3 or raw[1] != "--workdir" or sys.version_info < (3, 11)
                or not (sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode)):
            raise ValueError("recovery arguments")
        root = Path(__file__).resolve().parent.parent
        env = {key: value for key, value in os.environ.items() if key.upper() in _RUNTIME_ENV}
        with _recovery_directory(raw[2], root) as pin:
            return subprocess.run(
                [sys.executable, "-I", "-B", "-S", "-c", _BOOTSTRAP, str(root),
                 "handoff-restore-preview", raw[2], pin], cwd=raw[2],
                stdin=None, env=env, check=False).returncode
    except (OSError, ValueError, TypeError, AttributeError):
        print('{"status":"HOLD","reason":"TARGET_DIRECTORY_SELECTION","dispatch":false,"release":false,"execution_eligible":false}')
        return 2


def _reference_launch(raw):
    try:
        pair = len(raw) == 4 and raw[1:3] == ["--pair", "--workdir"]
        single = (len(raw) in (5, 6) and raw[1:5:2] == ["--case", "--workdir"]
                  and (len(raw) != 6 or raw[5] == "--unsent-request")
                  and raw[2] in ("no-backups", "no-save", "no-backups-variant", "unmatched",
                                 "unknown-constraint"))
        if (not (pair or single)
                or not (sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode)
                or sys.version_info < (3, 11)):
            raise ValueError("reference arguments")
        case, work, extra = ("--pair", raw[3], []) if pair else (raw[2], raw[4], raw[5:])
        root = Path(__file__).resolve().parent.parent
        env = {key: value for key, value in os.environ.items() if key.upper() in _RUNTIME_ENV}
        with _recovery_directory(work, root) as pin:
            return subprocess.run(
                [sys.executable, "-I", "-B", "-S", "-c", _BOOTSTRAP, str(root),
                 "task-reference-prepare", case, work, pin, *extra],
                cwd=work, stdin=None, env=env, check=False).returncode
    except (OSError, ValueError, TypeError, AttributeError):
        print('{"status":"HOLD","reason":"REFERENCE_UNAVAILABLE","read_observation":"NO_READ_REQUESTED","formal_acceptance":false}')
        return 2


_PIPE_LIMIT = 96 * 1024
_PIPE_INPUT_LIMIT = 8192
_PIPE_DEADLINE = 5.0
_PIPE_SAFETY = dict(dispatch=False, release=False, execution_eligible=False,
                    formal_acceptance=False)


def _pipe_ranges(value):
    return (type(value) is list and bool(value)
            and all(type(pair) is list and len(pair) == 2
                    and all(type(n) is int for n in pair)
                    and 0 <= pair[0] < pair[1] <= _PIPE_INPUT_LIMIT for pair in value))


def _pipe_wire(wire, returncode):
    import base64
    from hashlib import sha256

    def parse(data):
        value = json.loads(data.decode("utf-8"))
        if (type(value) is not dict or data != json.dumps(
                value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                allow_nan=False).encode("utf-8")):
            raise ValueError("invalid worker JSON")
        return value

    def b64(s):
        if type(s) is not str:
            raise ValueError("invalid worker binary field")
        data = base64.b64decode(s, validate=True)
        if base64.b64encode(data).decode("ascii") != s:
            raise ValueError("noncanonical worker binary field")
        return data

    def sha(s):
        return type(s) is str and re.fullmatch("[0-9a-f]{64}", s) is not None

    if not 0 < len(wire) <= _PIPE_LIMIT or not wire.endswith(b"\n"):
        raise ValueError("invalid worker framing")
    packet = parse(wire[:-1])
    fixed = dict(_PIPE_SAFETY, schema="DF.W06.TASK.INTENT.PIPE/1",
                 source_kind="EXPLICIT_STDIN_PIPE", independent_pin="NOT_PROVIDED")
    common = set(fixed) | {"observed_sha256", "status"}
    observed = packet.get("observed_sha256")
    if not sha(observed) or any(packet.get(k) is not v if type(v) is bool
                                else packet.get(k) != v for k, v in fixed.items()):
        raise ValueError("invalid worker source contract")
    if returncode == 2 and packet.get("status") == "CLARIFY":
        if (set(packet) != common | {"reason", "clarification_ranges"}
                or packet["reason"] != "CONFLICTING_OR_UNSPECIFIED_INTENT"
                or not _pipe_ranges(packet["clarification_ranges"])):
            raise ValueError("invalid worker clarification")
        return
    if (returncode != 0 or packet.get("status") != "UNSENT"
            or set(packet) != common | {"origin", "representation", "instruction_request"}
            or packet["origin"] != "UNVERIFIED"
            or packet["representation"] not in ("structured", "verbatim")):
        raise ValueError("invalid worker status")
    request = packet["instruction_request"]
    if (type(request) is not dict or set(request) != {"original_b64", "sha256", "source_sha256"}
            or not sha(request["sha256"]) or request["source_sha256"] != observed):
        raise ValueError("invalid worker request")
    payload = b64(request["original_b64"])
    if not 0 < len(payload) <= 65536 or sha256(payload).hexdigest() != request["sha256"]:
        raise ValueError("invalid worker request bytes")
    native = parse(payload)
    if (set(native) != {"schema_version", "task_id", "source_sha256", "records",
                        "protected_spans", "ambiguities"}
            or native["schema_version"] != "1" or native["task_id"] != "selected-local-task"
            or native["source_sha256"] != observed or native["ambiguities"] != []
            or type(native["records"]) is not list or not native["records"]
            or type(native["protected_spans"]) is not list):
        raise ValueError("invalid worker native shape")
    roles = ("goal", "confirmed", "inferred", "suggested")
    verbatim = packet["representation"] == "verbatim"
    for record in native["records"]:
        if (type(record) is not dict or set(record) != {"role", "text", "ranges"}
                or record["role"] not in (("verbatim",) if verbatim else roles)
                or type(record["text"]) is not str or not record["text"]
                or not _pipe_ranges(record["ranges"])
                or any(len(record["text"].encode("utf-8")) != end - start
                       for start, end in record["ranges"])):
            raise ValueError("invalid worker native record")
    if (verbatim and (len(native["records"]) != 1
                      or native["records"][0]["ranges"] != [
                          [0, len(native["records"][0]["text"].encode("utf-8"))]]
                      or sha256(native["records"][0]["text"].encode("utf-8")).hexdigest() != observed)
            or not verbatim and (native["records"][0]["role"] != "goal"
                                 or any(r["role"] == "goal" for r in native["records"][1:]))):
        raise ValueError("invalid worker representation")
    for span in native["protected_spans"]:
        if (type(span) is not dict or set(span) != {"kind", "start", "end", "sha256", "bytes_b64"}
                or span["kind"] not in roles + ("verbatim", "code", "path", "formula", "number")
                or not _pipe_ranges([[span["start"], span["end"]]]) or not sha(span["sha256"])):
            raise ValueError("invalid worker span")
        fragment = b64(span["bytes_b64"])
        if len(fragment) != span["end"] - span["start"] or sha256(fragment).hexdigest() != span["sha256"]:
            raise ValueError("invalid worker span bytes")


def _task_pipe_launch(raw):
    import queue
    import threading
    import time

    deadline = time.monotonic() + _PIPE_DEADLINE
    child = reader = None

    def remaining():
        budget = deadline - time.monotonic()
        if budget <= 0:
            raise ValueError("task pipe deadline")
        return budget

    try:
        if (raw != ["task-intent-prepare", "--stdin"] or sys.version_info < (3, 11)
                or not (os.name == "nt" or sys.platform.startswith("linux"))
                or not (sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode)):
            raise ValueError("task pipe arguments")
        root = Path(__file__).resolve().parent.parent
        env = {key: value for key, value in os.environ.items() if key.upper() in _RUNTIME_ENV}
        result = queue.Queue(maxsize=1)
        remaining()
        child = subprocess.Popen(
            [sys.executable, "-I", "-B", "-S", "-c", _BOOTSTRAP, str(root), *raw],
            cwd=root, stdin=None, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env)

        def read_response():
            try:
                result.put(child.stdout.read(_PIPE_LIMIT + 1))
            except (OSError, ValueError):
                result.put(None)

        reader = threading.Thread(target=read_response, daemon=True)
        reader.start()
        wire = result.get(timeout=remaining())
        if wire is None or len(wire) > _PIPE_LIMIT:
            raise ValueError("task pipe output")
        status = child.wait(timeout=remaining())
        _pipe_wire(wire, status)
        remaining()
    except (OSError, ValueError, TypeError, RecursionError, RuntimeError,
            subprocess.TimeoutExpired, queue.Empty, KeyboardInterrupt):
        wire = None
        status = 2
    finally:
        if child is not None:
            if child.poll() is None:
                child.kill()
            child.wait()
            if reader is not None and reader.ident is not None:
                reader.join()
            child.stdout.close()
    if wire is None:
        print(json.dumps(dict(_PIPE_SAFETY, status="HOLD", reason="TASK_INTENT_UNAVAILABLE")))
    else:
        sys.stdout.buffer.write(wire)
    return status


def _selected_input_launch(raw):
    try:
        intent = raw[0] == "task-intent-prepare"
        emit_reference = intent and len(raw) == 10 and raw[-1] == "--emit-reference-draft-capsule"
        reference = ((len(raw) == 9 or emit_reference) and intent
                     and raw[5:9:2] == ["--reference-file", "--reference-sha256"]
                     and bool(raw[6]) and "\0" not in raw[6]
                     and Path(raw[6]).is_absolute() and re.fullmatch("[0-9a-f]{64}", raw[8]))
        receive_reference = (len(raw) == 9 and intent and raw[1::2] == [
            "--reference-draft-capsule", "--capsule-sha256", "--task-sha256", "--reference-sha256"]
            and bool(raw[2]) and "\0" not in raw[2] and Path(raw[2]).is_absolute()
            and all(re.fullmatch("[0-9a-f]{64}", pin) for pin in raw[4::2]))
        receive_draft = (intent and len(raw) == 5 and raw[1::2] == [
            "--draft-capsule", "--draft-capsule-sha256"]
            and bool(raw[2]) and "\0" not in raw[2] and Path(raw[2]).is_absolute()
            and re.fullmatch("[0-9a-f]{64}", raw[4]))
        mismatch_verdict = (intent and len(raw) == 9 and raw[1::2] == [
            "--file", "--sha256", "--mismatch-verdict", "--mismatch-verdict-sha256"]
            and bool(raw[6]) and "\0" not in raw[6] and Path(raw[6]).is_absolute()
            and re.fullmatch("[0-9a-f]{64}", raw[8]))
        valid_count = len(raw) == 5 or reference or mismatch_verdict or (
            len(raw) == 6 and intent and raw[5] == "--retain-draft")
        local_input = (valid_count and raw[1:5:2] == ["--file", "--sha256"]
                       and bool(raw[2]) and "\0" not in raw[2] and Path(raw[2]).is_absolute()
                       and re.fullmatch("[0-9a-f]{64}", raw[4]))
        if (not (local_input or receive_reference or receive_draft)
                or sys.version_info < (3, 11)
                or not (os.name == "nt" or sys.platform.startswith("linux"))
                or not (sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode)):
            raise ValueError("selected input arguments")
        root = Path(__file__).resolve().parent.parent
        env = {key: value for key, value in os.environ.items() if key.upper() in _RUNTIME_ENV}
        return subprocess.run(
            [sys.executable, "-I", "-B", "-S", "-c", _BOOTSTRAP, str(root), *raw],
            cwd=root, stdin=subprocess.DEVNULL, env=env, check=False).returncode
    except (OSError, ValueError, TypeError, KeyboardInterrupt):
        reason = "CONTINUATION_UNAVAILABLE" if raw[0] == "handoff-continue-prepare" else "TASK_INTENT_UNAVAILABLE"
        print(json.dumps(dict(status="HOLD", reason=reason, dispatch=False,
                              release=False, execution_eligible=False, formal_acceptance=False)))
        return 2


def _task_intent_review_launch(raw):
    integer = raw[0] == "integer-data-review"
    bound = integer and raw[1:2] in (["--binding-preview"], ["--bound-evaluate"])
    try:
        if bound:
            lengths = (12,) if raw[1] == "--binding-preview" else (20,)
        else:
            lengths = (13,) if integer else (9, 11, 13, 15)
        if (len(raw) not in lengths or sys.version_info < (3, 11)
                or not (os.name == "nt" or sys.platform.startswith("linux"))
                or not (sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode)):
            raise ValueError("task intent review arguments")
        root = Path(__file__).resolve().parent.parent
        env = {key: value for key, value in os.environ.items() if key.upper() in _RUNTIME_ENV}
        return subprocess.run(
            [sys.executable, "-I", "-B", "-S", "-c", _BOOTSTRAP, str(root), *raw],
            cwd=root, stdin=subprocess.DEVNULL, env=env, check=False).returncode
    except (OSError, ValueError, TypeError, KeyboardInterrupt):
        reason = ("TASK_BOUND_INTEGER_REVIEW_UNAVAILABLE" if bound
                  else "INTEGER_DATA_REVIEW_UNAVAILABLE" if integer
                  else "TASK_INTENT_REVIEW_UNAVAILABLE")
        print('{"status":"HOLD","reason":"' + reason
              + '","dispatch":false,"release":false,"execution_eligible":false,"formal_acceptance":false}')
        return 2


def _task_bound_verdict_readback_launch(raw):
    try:
        if (len(raw) != 5 or set(raw[1::2]) != {"--file", "--expected-sha256"}
                or sys.version_info < (3, 11)
                or not (os.name == "nt" or sys.platform.startswith("linux"))
                or not (sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode)):
            raise ValueError("verdict readback arguments")
        args = dict(zip(raw[1::2], raw[2::2]))
        value = args["--file"]
        if (not value or "\0" in value or not Path(value).is_absolute()
                or not re.fullmatch("[0-9a-f]{64}", args["--expected-sha256"])):
            raise ValueError("verdict path or pin")
        root = Path(__file__).resolve().parent.parent
        env = {key: value for key, value in os.environ.items() if key.upper() in _RUNTIME_ENV}
        return subprocess.run(
            [sys.executable, "-I", "-B", "-S", "-c", _BOOTSTRAP, str(root), *raw],
            cwd=root, stdin=subprocess.DEVNULL, env=env, check=False).returncode
    except (OSError, ValueError, TypeError, KeyboardInterrupt):
        print("TASK_BOUND_VERDICT_READBACK_UNAVAILABLE", file=sys.stderr)
        return 2


def _synthetic_project_verdict_readback_launch(raw):
    try:
        if (len(raw) != 8 or raw[1::2] != ["--project-id", "--occurrence-id",
                                           "--expected-envelope-sha256", "--stdin"]
                or raw[2] != "synthetic-project"
                or not all(re.fullmatch("[0-9a-f]{64}", v) for v in (raw[4], raw[6]))
                or os.name != "nt" or sys.version_info < (3, 11)
                or not (sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode)):
            raise ValueError("synthetic project controlled read arguments")
        root = Path(__file__).resolve().parent.parent
        env = {key: value for key, value in os.environ.items() if key.upper() in _RUNTIME_ENV}
        return subprocess.run(
            [sys.executable, "-I", "-B", "-S", "-c", _BOOTSTRAP, str(root), *raw],
            cwd=root, stdin=None, stdout=None, env=env, check=False, timeout=30).returncode
    except (OSError, ValueError, TypeError, subprocess.TimeoutExpired, KeyboardInterrupt):
        print("SYNTHETIC_PROJECT_VERDICT_READBACK_UNAVAILABLE", file=sys.stderr)
        return 2


def _fixture_occurrence_launch(raw):
    try:
        if (len(raw) != 5 or set(raw[1::2]) != {"--bundle-dir", "--pins"}
                or any(not p or "\0" in p or not Path(p).is_absolute() for p in raw[2::2])
                or sys.version_info < (3, 11)
                or not (os.name == "nt" or sys.platform.startswith("linux"))
                or not (sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode)):
            raise ValueError("fixture occurrence arguments")
        root = Path(__file__).resolve().parent.parent
        env = {key: value for key, value in os.environ.items() if key.upper() in _RUNTIME_ENV}
        return subprocess.run(
            [sys.executable, "-I", "-B", "-S", "-c", _BOOTSTRAP, str(root), *raw],
            cwd=root, stdin=subprocess.DEVNULL, env=env, check=False).returncode
    except (OSError, ValueError, TypeError, KeyboardInterrupt):
        print('{"status":"HOLD","origin":"UNVERIFIED","pin_provenance":"NOT_VERIFIED",'
              '"physical_tokens":null,"authority_proven":false,"execution_authorized":false,'
              '"retry_authorized":false,"release_authorized":false,"formal_acceptance":false}', file=sys.stderr)
        return 2


def _restage_launch(raw):
    try:
        if (len(raw) != 7 or raw[1::2] != ["--snapshot", "--sha256", "--workdir"]
                or not sys.flags.isolated or not sys.flags.no_site or not sys.dont_write_bytecode
                or sys.version_info < (3, 11) or not Path(raw[2]).is_absolute()
                or not re.fullmatch("[0-9a-f]{64}", raw[4])):
            raise ValueError("restage arguments")
        root = Path(__file__).resolve().parent.parent
        env = {key: value for key, value in os.environ.items() if key.upper() in _RUNTIME_ENV}
        with _recovery_directory(raw[6], root) as pin:
            return subprocess.run(
                [sys.executable, "-I", "-B", "-S", "-c", _BOOTSTRAP, str(root),
                 "handoff-restage", raw[2], raw[4], raw[6], pin],
                cwd=raw[6], stdin=None, env=env, check=False).returncode
    except (OSError, ValueError, TypeError, AttributeError):
        print('{"status":"HOLD","reason":"RESTAGE_UNAVAILABLE","synthetic_only":true,"dispatch":false,"release":false,"execution_eligible":false}')
        return 2


def _first_launch(raw):
    if (not _first_arguments(raw) or os.name != "nt" or sys.version_info < (3, 11)
            or not (sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode)):
        return _first_hold()
    root = Path(__file__).resolve().parent.parent
    child_env = {key: value for key, value in os.environ.items() if key.upper() in _RUNTIME_ENV}
    try:
        with _first_directory(raw[2], root) as pin:
            return subprocess.run(
                [sys.executable, "-I", "-B", "-S", "-c", _BOOTSTRAP, str(root),
                 "first-task", raw[2], pin], cwd=raw[2], stdin=subprocess.DEVNULL,
                env=child_env, check=False).returncode
    except (OSError, ValueError, TypeError, AttributeError):
        return _first_hold()


def _first_arguments(raw):
    return (len(raw) == 3 and raw[:2] == ["first-task", "--workdir"]
            and bool(raw[2]) and not raw[2].startswith("-"))


def _ordinary_windows_token():
    """Reject elevated/administrator tokens and fail closed if not observable."""
    if os.name != "nt":
        return False
    import ctypes as c
    from ctypes import wintypes as w

    def bind(dll, name, signature, result):
        fn = getattr(dll, name)
        fn.argtypes, fn.restype = signature, result
        return fn

    kernel = c.WinDLL("kernel32", winmode=0x800)
    adv = c.WinDLL("advapi32", winmode=0x800)
    shell = c.WinDLL("shell32", winmode=0x800)
    process = bind(kernel, "GetCurrentProcess", [], w.HANDLE)
    close = bind(kernel, "CloseHandle", [w.HANDLE], w.BOOL)
    admin = bind(shell, "IsUserAnAdmin", [], w.BOOL)
    open_token = bind(adv, "OpenProcessToken", [w.HANDLE, w.DWORD, c.POINTER(w.HANDLE)], w.BOOL)
    get_token = bind(adv, "GetTokenInformation",
                     [w.HANDLE, w.DWORD, w.LPVOID, w.DWORD, c.POINTER(w.DWORD)], w.BOOL)
    token = w.HANDLE()
    if admin() or not open_token(process(), 0x0008, c.byref(token)):
        return False
    try:
        elevation, length = w.DWORD(), w.DWORD()
        return bool(get_token(token, 20, c.byref(elevation), c.sizeof(elevation), c.byref(length))
                    and length.value == c.sizeof(elevation) and not elevation.value)
    finally:
        close(token)


def _task_preview_launch(raw, *, draft=False):
    option = "--review-draft" if draft else "--preview-task"
    hold = "WORKSPACE_DRAFT_REVIEW_HOLD" if draft else "WORKSPACE_TASK_PREVIEW_HOLD"
    flags = (["--draft-capsule", "--draft-capsule-sha256"] if draft else
             ["--file", "--sha256", "--reference-file", "--reference-sha256"])
    try:
        if (os.name != "nt" or sys.version_info < (3, 11)
                or not (sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode)
                or len(raw) != 2 + 2 * len(flags) or raw[1:2] != [option]
                or raw[2::2] != flags
                or not all(re.fullmatch(r"[0-9a-f]{64}", pin) for pin in raw[5::4])
                or not _ordinary_windows_token()):
            raise ValueError("selected workspace arguments")
        for value in raw[3::4]:
            if "\0" in value or not _absolute_path(value):
                raise ValueError("selected workspace path")
        root = Path(__file__).resolve().parent.parent
        env = {key: value for key, value in os.environ.items() if key.upper() in _RUNTIME_ENV}
        return subprocess.run(
            [sys.executable, "-I", "-B", "-S", "-c", _BOOTSTRAP, str(root), *raw],
            stdin=subprocess.DEVNULL, env=env, check=False).returncode
    except (OSError, ValueError, TypeError, AttributeError, argparse.ArgumentTypeError, KeyboardInterrupt):
        print(hold, file=sys.stderr)
        return 2


_TASK_BOUND_INTEGER_WORKSPACE = "--review-task-bound-integer-proposal"


def _integer_workspace_launch(raw):
    tokens = raw[2:]
    roles = ("baseline", "proposal", "policy")
    flags = {"--" + name for role in roles for name in (role, role + "-sha256")}
    bound = raw[1:2] == [_TASK_BOUND_INTEGER_WORKSPACE]
    if bound:
        flags |= {"--task-file", "--task-sha256", "--expected-binding-sha256"}
    try:
        if ((not bound and raw[1:2] != ["--review-integer-proposal"]) or os.name != "nt"
                or sys.version_info < (3, 11)
                or not (sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode)
                or len(tokens) != 2 * len(flags) or set(tokens[::2]) != flags):
            raise ValueError()
        if bound:
            # Do not inspect role path values, even for absolute path shape.
            # The verified child delegates them verbatim to the retained binding.
            if not _ordinary_windows_token():
                raise ValueError()
        else:
            options = dict(zip(tokens[::2], tokens[1::2]))
            for role in roles:
                path = options["--" + role]
                if (not path or path.startswith("-") or "\0" in path or not Path(path).is_absolute()
                        or re.fullmatch("[0-9a-f]{64}", options["--" + role + "-sha256"]) is None):
                    raise ValueError()
        root = Path(__file__).resolve().parent.parent
        env = {k: v for k, v in os.environ.items() if k.upper() in _RUNTIME_ENV}
        return subprocess.run(
            [sys.executable, "-I", "-B", "-S", "-c", _BOOTSTRAP, str(root), *raw],
            stdin=subprocess.DEVNULL, env=env, check=False).returncode
    except (OSError, ValueError, TypeError, KeyboardInterrupt):
        print("WORKSPACE_INTEGER_REVIEW_HOLD", file=sys.stderr)
        return 2


def main(argv=None):
    raw = list(sys.argv[1:] if argv is None else argv)
    if raw[:1] == ["workspace"] and any(v.partition("=")[0] in
                                         ("--review-draft", "--draft-capsule", "--draft-capsule-sha256")
                                         for v in raw[1:]):
        return _task_preview_launch(raw, draft=True)
    if raw[:1] == ["workspace"] and (
        raw[1:2] == [_TASK_BOUND_INTEGER_WORKSPACE]
        or any(v.partition("=")[0] == _TASK_BOUND_INTEGER_WORKSPACE for v in raw[1:])
    ):
        return _integer_workspace_launch(raw)
    if raw[:1] == ["workspace"] and any(v.partition("=")[0] == "--preview-task" for v in raw[1:]):
        return _task_preview_launch(raw)
    if raw[:1] == ["workspace"] and "--review-integer-proposal" in raw[1:]:
        return _integer_workspace_launch(raw)
    if raw[:1] == ["handoff-restore-preview"]:
        return _recovery_launch(raw)
    if raw[:1] == ["task-reference-prepare"]:
        return _reference_launch(raw)
    if raw == ["task-intent-prepare", "--stdin"]:
        return _task_pipe_launch(raw)
    if (raw and raw[0] in ("handoff-continue-prepare", "task-intent-prepare")
            and raw != ["task-intent-prepare", "--help"]):
        return _selected_input_launch(raw)
    if raw and raw[0] in ("task-intent-review", "integer-data-review") and raw[1:] != ["--help"]:
        return _task_intent_review_launch(raw)
    if raw[:1] == ["task-bound-verdict-readback"] and raw[1:] != ["--help"]:
        return _task_bound_verdict_readback_launch(raw)
    if raw[:1] == ["synthetic-project-verdict-readback"] and raw[1:] != ["--help"]:
        return _synthetic_project_verdict_readback_launch(raw)
    if raw[:1] in (["personal-draft"],["local-draft-revision-review"],["local-draft-revision-v2"],["guided-first-offline-draft"],["current-offline-draft-verify"],["local-verify-result"]):
        hold = {"personal-draft":"PERSONAL_DRAFT_WORKSPACE_HOLD",
                "local-draft-revision-review":"LOCAL_DRAFT_INTENT_REVIEW_HOLD",
                "local-verify-result":"LOCAL_VERIFY_RESULT_HOLD",
            "current-offline-draft-verify":"CURRENT_OFFLINE_DRAFT_VERIFY_HOLD",
            "guided-first-offline-draft":"GUIDED_FIRST_OFFLINE_DRAFT_HOLD",
            "local-draft-revision-v2":"LOCAL_DRAFT_REVISION_HOLD"}[raw[0]]
        try:
            if (os.name != "nt" or sys.version_info < (3, 11)
                    or not (sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode)):
                raise ValueError("isolated ordinary Windows process required")
            root = Path(__file__).resolve().parent.parent
            previous = sys.argv
            try:
                sys.argv = [str(root / "preview" / "launch.py"), str(root), *raw]
                exec(compile(_BOOTSTRAP, "<installed ordinary draft source check>", "exec"), {})
            finally:
                sys.argv = previous
        except (OSError, ValueError, KeyboardInterrupt):
            print(hold, file=sys.stderr)
            return 2
        return 2
    if raw[:1] == ["local-project"]:
        if raw == ["local-project", "--help"]:
            print("local-project {create,close,reopen}: use only with a trusted Windows coordinator")
            return 0
        try:
            if (os.name != "nt" or sys.version_info < (3, 11)
                    or not (sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode)):
                raise ValueError("isolated Windows process required")
            root = Path(__file__).resolve().parent.parent
            previous = sys.argv
            try:
                # Keep the exact installed client process ID pinned by the
                # trusted launcher; a subprocess would change the peer.
                sys.argv = [str(root / "preview" / "launch.py"), str(root), *raw]
                exec(compile(_BOOTSTRAP, "<installed local-project source check>", "exec"), {})
            finally:
                sys.argv = previous
        except (OSError, ValueError, KeyboardInterrupt):
            print("LOCAL_PROJECT_UNAVAILABLE", file=sys.stderr)
            return 2
        return 2
    if raw[:1] == ["fixture-occurrence-review"]:
        return _fixture_occurrence_launch(raw)
    if raw[:1] == ["handoff-restage"]:
        return _restage_launch(raw)
    if raw[:1] == ["first-task"]:
        return _first_launch(raw)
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
                       ["workspace", "--half", "--pinned-data"], ["workspace", "--research"],
                       ["workspace", "--integer-pilot-074"])) or sys.version_info < (3, 11) or not (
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
    restore = verbs.add_parser("handoff-restore-preview", allow_abbrev=False,
                               help="recover a restricted copy of one fixed paused sample")
    restore.add_argument("--workdir", required=True)
    reference = verbs.add_parser("task-reference-prepare", allow_abbrev=False,
                                 help="prepare local synthetic references after confirmation")
    reference_mode = reference.add_mutually_exclusive_group(required=True)
    reference_mode.add_argument("--case")
    reference_mode.add_argument("--pair", action="store_true")
    reference.add_argument("--unsent-request", action="store_true")
    reference.add_argument("--workdir", required=True)
    restage = verbs.add_parser("handoff-restage", allow_abbrev=False,
                               help="prepare new fixed paused work from one pinned 048 success line")
    restage.add_argument("--snapshot", required=True)
    restage.add_argument("--sha256", required=True)
    restage.add_argument("--workdir", required=True)
    first = verbs.add_parser("first-task", allow_abbrev=False,
                             help="start the fixed task in an explicitly chosen private directory")
    first.add_argument("--workdir", required=True)
    pane = verbs.add_parser("workspace", allow_abbrev=False, help="pair an offline public sample pane")
    pane.add_argument("--integer-pilot-074", action="store_true", help="review the one fixed public integer pilot")
    pane.add_argument("--half", action="store_true", help="review the fixed public half trial")
    pane.add_argument("--review-result", action="store_true", help="read a pinned public half result in the Windows workspace")
    pane.add_argument("--review-integer-proposal", action="store_true",
                      help="read a selected integer proposal in the Windows workspace")
    pane.add_argument(_TASK_BOUND_INTEGER_WORKSPACE, action="store_true",
                      help="read a task-bound integer proposal in the Windows workspace")
    pane.add_argument("--task-file", help="absolute local task selection for the bound review")
    pane.add_argument("--task-sha256", help="independently obtained task digest")
    pane.add_argument("--expected-binding-sha256", help="complete retained task binding digest")
    for field in ("baseline", "proposal", "policy"):
        pane.add_argument("--" + field, help="absolute local selection for --review-integer-proposal")
        pane.add_argument("--" + field + "-sha256", help="independent selection digest")
    pane.add_argument("--review-draft", action="store_true", help="review one retained task-only draft in Windows")
    pane.add_argument("--draft-capsule", help="absolute local capsule for --review-draft")
    pane.add_argument("--draft-capsule-sha256", help="independently retained full capsule SHA-256")
    pane.add_argument("--preview-task", action="store_true", help="read one pinned task and reference in the Windows workspace")
    pane.add_argument("--file", help="absolute local selection for --review-result or --preview-task")
    pane.add_argument("--sha256", help="independently obtained digest for --file")
    pane.add_argument("--reference-file", help="absolute local reference selection for --preview-task")
    pane.add_argument("--reference-sha256", help="independently obtained digest for --reference-file")
    pane.add_argument("--shadow", action="store_true", help="compare an observation-only shadow plan")
    pane.add_argument("--pinned-data", action="store_true", help="check the fixed half expressions without running their source")
    pane.add_argument("--keep-result", action="store_true", help="retain only the verified public half result")
    result = verbs.add_parser("task-result-review", allow_abbrev=False, help="read one public half result offline")
    result.add_argument("--file", required=True, action=_AdviceValueOnce, type=_absolute_path)
    result.add_argument("--sha256", action=_AdviceValueOnce, type=_pin)
    verdict = verbs.add_parser("task-bound-verdict-readback", allow_abbrev=False,
                              help="read one independently pinned retained 078 verdict offline")
    verdict.add_argument("--file", required=True, type=_absolute_path)
    verdict.add_argument("--expected-sha256", required=True, type=_pin)
    associated = verbs.add_parser("synthetic-project-verdict-readback", allow_abbrev=False,
                                  help="read one pinned synthetic project association via controlled pipes")
    associated.add_argument("--project-id", required=True, choices=("synthetic-project",))
    associated.add_argument("--occurrence-id", required=True, type=_pin)
    associated.add_argument("--expected-envelope-sha256", required=True, type=_pin)
    associated.add_argument("--stdin", action="store_true", required=True)
    verbs.add_parser("local-verify-result", allow_abbrev=False,
                     help="explicitly keep one local integer verdict, or open it read-only")
    verbs.add_parser("current-offline-draft-verify", allow_abbrev=False,
                     help="evaluate selected integer data against a bound current offline draft")
    verbs.add_parser("guided-first-offline-draft", allow_abbrev=False,
                     help="guide creation and explicit offline retention of one first draft")
    verbs.add_parser("local-draft-revision-v2", allow_abbrev=False,
                     help="explicitly retain one reviewed offline revision, or reopen read-only")
    verbs.add_parser("local-draft-revision-review", allow_abbrev=False,
                     help="compare one pinned revision against a selected personal draft, read-only")
    verbs.add_parser("personal-draft", allow_abbrev=False,
                     help="create, retain once and reopen one ordinary personal offline draft")
    verbs.add_parser("local-project", allow_abbrev=False,
                     help="metadata-only Windows project lifecycle via an approved local coordinator")
    verbs.add_parser("fixture-occurrence-review", allow_abbrev=False,
                     help="review one specified public fixture occurrence bundle offline")
    continuation = verbs.add_parser("handoff-continue-prepare", allow_abbrev=False,
                                    help="compile one pinned public paused receipt without sending")
    continuation.add_argument("--file", required=True, type=_absolute_path)
    continuation.add_argument("--sha256", required=True, type=_pin)
    intent = verbs.add_parser("task-intent-prepare", allow_abbrev=False,
                              help="compile one pinned local UTF-8 task without sending")
    intent.add_argument("--file", required=True, type=_absolute_path)
    intent.add_argument("--sha256", required=True, type=_pin)
    intent.add_argument("--reference-file", type=_absolute_path,
                        help="optionally include one separately pinned inert local reference in stdout")
    intent.add_argument("--reference-sha256", type=_pin,
                        help="required with --reference-file; Base64 is not encryption")
    intent.add_argument("--mismatch-verdict", type=_absolute_path,
                        help="optionally include one pinned mismatch bound to this exact task "
                             "and W06 request as inert reference_only")
    intent.add_argument("--mismatch-verdict-sha256", type=_pin,
                        help="required with --mismatch-verdict; use this exact option order: "
                             "--file ABS --sha256 PIN --mismatch-verdict ABS "
                             "--mismatch-verdict-sha256 PIN")
    intent.add_argument("--retain-draft", action="store_true",
                        help="opt in to stdout with full original text; Base64 is not encryption. "
                             "Capture raw bytes only in a trusted separate local location, never logs, "
                             "a public repository or shared storage. Shell redirection is caller-controlled.")
    intent_review = verbs.add_parser(
        "task-intent-review", allow_abbrev=False,
        help="compare a saved unsent task with a separately selected revision offline",
        epilog="Select either a saved baseline packet and its original, or an explicit retained "
               "draft capsule, plus a revised source. For a selected reference draft, use "
               "--reference-draft-capsule, --capsule-sha256, --task-sha256, and --reference-sha256. "
               "Save raw task-intent-prepare stdout (LF or CRLF); "
               "avoid text redirection that re-encodes bytes. A capsule contains the full original. "
               "With a capsule only, --use-reviewed-sha256 explicitly selects the SHA-256 of the "
               "entire raw prior review output, including its single LF. Save those bytes locally "
               "without re-encoding. This prepares the same revision offline; it is not approval.")
    for field in ("baseline-packet", "baseline-source", "draft-capsule", "revised-source"):
        intent_review.add_argument("--" + field, required=field == "revised-source", type=_absolute_path)
        intent_review.add_argument("--" + field + "-sha256", required=field == "revised-source", type=_pin)
    intent_review.add_argument("--reference-draft-capsule", type=_absolute_path)
    for field in ("capsule-sha256", "task-sha256", "reference-sha256"):
        intent_review.add_argument("--" + field, type=_pin)
    intent_review.add_argument("--use-reviewed-sha256", type=_pin)
    integer_review = verbs.add_parser(
        "integer-data-review", allow_abbrev=False,
        help="compare a selected candidate or single-expression proposal as integer data",
        epilog="Select three distinct local files and independent SHA-256 values. "
               "Use either --candidate with --candidate-sha256 or --proposal with "
               "--proposal-sha256, not both. Proposal JSON: before and after only. "
               "Policy schema: DF-INTEGER-REVIEW/1. Exit 0: all candidate cases match; "
               "3: completed comparison with candidate mismatch; 2: unavailable. "
               "No source execution, application, authorization or formal qualification.")
    for field in ("baseline", "candidate", "proposal", "policy"):
        integer_review.add_argument("--" + field, required=field in ("baseline", "policy"),
                                    type=_absolute_path)
        integer_review.add_argument("--" + field + "-sha256", required=field in ("baseline", "policy"),
                                    type=_pin)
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
    review_mode = review.add_mutually_exclusive_group(required=True)
    review_mode.add_argument("--work", action=_AdviceValueOnce)
    review_mode.add_argument("--result-file", action=_AdviceValueOnce,
                             help="Read one exact retained terminal line without reopening the handoff")
    review.add_argument("--fallback", action="store_true", help="Review one fixed synthetic alternate separately")
    review.add_argument("--include-result", action="store_true",
                        help="Disclose and emit a bounded result after one current Echo confirmation")
    review.add_argument("--result-sha256", action=_AdviceValueOnce, help="Independently retained file SHA-256")
    review.add_argument("--claim-sha256", action=_AdviceValueOnce, help="Separately retained occurrence SHA-256")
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
            stdin=None if ((args.action == "handoff-review" and args.work is not None)
                           or followup or is_selected or copy_review or resume_recovery) else subprocess.DEVNULL,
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
