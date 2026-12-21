"""140 ordinary Windows synthetic witness; no network/provider or model."""
import argparse
import asyncio
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
import re
import shutil
import sys

# The existing -I -B -S runner does not add the script directory. Only the
# runner-staged, read-only source directory is eligible for these imports.
if __name__ == "__main__" and sys.flags.isolated:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

# No exception text or arbitrary result values may cross the witness boundary.
_PHASE = "BOOT"
_LINEAGE = "NONE"
_PHASES = frozenset("""BOOT INPUTS HOST_ADMISSION SOURCE_FREE INSTALL_INIT INSTALL
INSTALLED_PIN EXTERNAL_VERIFY FIXTURE SEED_GUIDED SEED_BINDING SEED_REVIEW
SEED_REVISION SEED_RETAIN WRITER_DENIAL WRITER_PROMPT WRITER_CONFIRM WRITER_DUPLICATE
ADAPTER_STAGE ADAPTER_CONFIG SDK_CALL ADAPTER_DENIAL FINAL_CHECK PACKAGED_FRESH_READER""".split())
_TRANSPORT = frozenset("""DF128_SERVER_ENV DF128_SERVER_DESCRIPTOR DF128_SERVER_SDK DF128_SERVER_STDIO
DF128_CLIENT_SDK DF128_CLIENT_SESSION DF128_CLIENT_INIT DF128_CLIENT_LIST
DF128_CALL_OTHER_BINDING DF128_CALL_STALE_BINDING DF128_CALL_OTHER_SELECTOR DF128_CALL_CURRENT""".split())


def mark(phase, lineage=None):
    global _PHASE, _LINEAGE
    if phase not in _PHASES or (lineage is not None and lineage not in ("NONE", "ORIGINAL", "REVISION")):
        raise ValueError("diagnostic invariant")
    _PHASE = phase
    if lineage is not None:
        _LINEAGE = lineage


def fail(error):
    code = getattr(error, "code", None)
    if type(code) is str and code in _TRANSPORT:
        reason = code
    elif isinstance(error, PermissionError):
        reason = "ACCESS"
    elif isinstance(error, FileNotFoundError):
        reason = "MISSING"
    elif isinstance(error, (TimeoutError, asyncio.TimeoutError)):
        reason = "TIMEOUT"
    elif isinstance(error, (TypeError, ValueError, KeyError)):
        reason = "FORMAT"
    elif isinstance(error, KeyboardInterrupt):
        reason = "INTERRUPTED"
    else:
        reason = "REJECTED"
    print(f"DF140_HOLD:{_LINEAGE}:{_PHASE}:{reason}", file=sys.stderr)
    return 2


try:
    from check_installed_local_confirmed_intent_preview_120 import (
        Guided, MATERIAL_SOURCE, ROLES, V2, accepted_review, byte_oracle, canonical,
        capture, checkout_unavailable, current_windows_sid, exact_proc, keep_options, launch, need, new_args,
        private, put, retain_with_decision, revise_args, role_args, staged_guided,
    )
    from freeze_local_registration_host_140 import BASE_CANDIDATE, BASE_LABEL, BASE_LAUNCH, LABEL, freeze
except (Exception, KeyboardInterrupt) as error:
    raise SystemExit(fail(error))


def sha(raw):
    return sha256(raw).hexdigest()


ORIGINAL = ("Goal: Count synthetic lighthouse cards.\r\n"
            "Requirement: Keep the west stack.\r\n"
            "Requirement: Keep the north stack last.\r\n"
            "Inference: Leave this out.\r\n").encode()
REVISION = ("Goal: Count synthetic lighthouse cards.\n"
            "Requirement: Keep the north stack last.\n"
            "Requirement: Keep all of the west stack.\n"
            "Inference: Leave this out.\n").encode()
ORIGINAL_INTENT = [dict(role="goal", text="Count synthetic lighthouse cards."),
                   dict(role="confirmed", text="Keep the west stack."),
                   dict(role="confirmed", text="Keep the north stack last.")]
REVISION_INTENT = [dict(role="goal", text="Count synthetic lighthouse cards."),
                   dict(role="confirmed", text="Keep the north stack last."),
                   dict(role="confirmed", text="Keep all of the west stack.")]


def cli(workspace, project, stage, current):
    return ["local-verify-result", "register", "--directory", str(workspace), "--project-id", project,
            "--registration-directory", str(stage), "--current", current]


def hold(result, code="LOCAL_RESULT_REGISTRATION_HOLD"):
    need(result.returncode == 2 and not result.stdout and result.stderr.strip() == code.encode(),
         "EXACT_REGISTRATION_HOLD")


def seed(launcher, caller, workspace, old, new, roles, role_pins):
    mark("SEED_GUIDED", "ORIGINAL" if new is None else "REVISION")
    _, packet = byte_oracle(launcher, caller, old, ORIGINAL,
                            expected_roles=("goal", "confirmed", "confirmed", "inferred"))
    import base64
    # The guided product emits the decoded W06 projection, not its wrapping native packet.
    expected = json.loads(base64.b64decode(packet["instruction_request"]["original_b64"], validate=True))
    project = staged_guided(launcher, caller, workspace, old, expected)

    def current():
        return exact_proc(launch(launcher, *new_args("--binding-preview", workspace, project),
                                 *role_args(roles, role_pins), cwd=caller), 0)["binding_sha256"]
    mark("SEED_BINDING")
    stale = current()
    if new is not None:
        mark("SEED_REVIEW")
        review, _ = accepted_review(launcher, caller, workspace, project, new, sha(REVISION))
        mark("SEED_REVISION")
        _, saved = retain_with_decision(launcher, caller,
                                        revise_args(V2, workspace, project, new, sha(REVISION), sha(review)),
                                        project, sha(REVISION), sha(review), lambda token: token, accepted_save=True)
        need(saved["status"] == "LOCAL_DRAFT_REVISION_RETAINED", "REAL_REVISION")
    mark("SEED_BINDING")
    selected = current()
    mark("SEED_RETAIN")
    with Guided(launcher, caller, keep_options(workspace, project, selected, roles, role_pins)) as flow:
        verdict = flow.read()
        need(verdict["status"] == "LOCAL_CANDIDATE_MATCHED" and verdict["binding_sha256"] == selected
             and verdict["project_id"] == project, "REAL_SELECTED_VERDICT")
        consent = flow.read()
        need(consent["status"] == "CONFIRM_KEEP_LOCAL_VERIFY_RESULT"
             and re.fullmatch(r"[0-9a-f]{64}", consent["challenge"]), "ACTUAL_RETENTION_PROMPT")
        flow.send("CONFIRM KEEP " + consent["challenge"])
        need(exact_proc(flow.finish(), 0)["status"] == "LOCAL_VERIFY_RESULT_KEPT", "RETAINED_RESULT")
    return project, selected, stale


def registration(launcher, caller, workspace, project, destination, current, accept, bound):
    mark("WRITER_PROMPT", current)
    args = cli(workspace, project, destination, current)
    with Guided(launcher, caller, args) as live:
        prompt = live.read()
        confirmation_id = prompt.get("confirmation_id")
        need(type(confirmation_id) is str and re.fullmatch(r"[0-9a-f]{32}", confirmation_id)
             and prompt == dict(status="CONFIRM_LOCAL_RESULT_REGISTRATION", current=current,
                                confirmation_id=confirmation_id)
             and not any(destination.iterdir()) and capture(workspace) == bound, "LIVE_BEFORE_WRITE")
        mark("WRITER_CONFIRM")
        if accept:
            live.send("CONFIRM REGISTER " + confirmation_id)
        result = live.finish()
    if not accept:
        # Prompt was the only permitted stdout; a decline must not write.
        need(result.returncode == 2 and result.stderr.strip() == b"LOCAL_RESULT_REGISTRATION_HOLD"
             and not any(destination.iterdir()) and capture(workspace) == bound, "DECLINED")
        return
    need(result.returncode == 0 and not result.stderr
         and result.stdout == canonical(dict(status="LOCAL_RESULT_REGISTERED", current=current)) + b"\n"
         and {p.name for p in destination.iterdir()} == {"selection.json"}
         and capture(workspace) == bound, "PRIVATE_EXACT_REGISTRATION")
    mark("WRITER_DUPLICATE")
    captured = capture(destination)
    hold(launch(launcher, *args, cwd=caller))
    need(captured == capture(destination), "NO_OVERWRITE")
    return (destination / "selection.json").read_bytes()


def consume(a, launcher, cwd, stage, workspace, project, raw, binding, stale, foreign, intent, current):
    mark("ADAPTER_STAGE", current)
    settings = json.loads(raw)
    need(settings == dict(schema="DF-LOCAL-PREVIEW-SELECTION/1", product_commit=a.candidate,
                          launcher=str(launcher), workspace=str(workspace), project=project,
                          selector=settings["selector"], binding=binding)
         and re.fullmatch(r"[0-9a-f]{32}", settings["selector"]), "EXACT_PRIVATE_FORMAT")
    source = a.tooling / "local_mcpb_host_preview_128.py"
    frozen = freeze(source.read_bytes(), candidate=a.candidate, label=LABEL,
                    archive_sha256=a.archive_sha256, launcher_sha256=BASE_LAUNCH)
    need(sha(frozen) == a.adapter_sha256, "FIXED_ROTATED_ADAPTER")
    server = stage / "server"
    server.mkdir()
    path = put(server / "launch.py", frozen)
    shutil.copyfile(a.tooling / "local_preview_mcp_protocol.py", server / "local_preview_mcp_protocol.py")
    shutil.copytree(a.sdk, stage / "sdk")
    spec = spec_from_file_location("_df_registration_host_140", path)
    host = module_from_spec(spec)
    spec.loader.exec_module(host)
    mark("ADAPTER_CONFIG")
    manifest = json.loads((a.tooling / "mcpb_manifest_128.json").read_bytes())
    pin = sha(raw)
    host.core(server / "local_preview_mcp_protocol.py").install_sdk_import_path(a.sdk.resolve())
    native = host.document(a.tooling / "mcpb-manifest-v0.4.schema.json", host.MCPB_SCHEMA_SHA)
    command, argv, env = host.resolve_manifest(stage, manifest, native, sys.platform, {"selection_sha256": pin})

    # Consume the exact product-emitted file before any tamper/restoration.
    expected = canonical(dict(schema="DF-LOCAL-CONTINUATION-INTENT-PREVIEW/1", status="LOCAL_PREVIEW_ONLY",
                              current=current, binding_sha256=binding, draft_status="UNSENT",
                              local_verdict="LOCAL_CANDIDATE_MATCHED", origin="UNVERIFIED",
                              verification_scope="BOUNDED_LOCAL_INTEGER_CASES", task_completion="UNKNOWN",
                              intent=intent)) + b"\n"
    need((stage / "selection.json").read_bytes() == raw, "ORIGINAL_REGISTRATION_BEFORE_READ")
    mark("SDK_CALL")
    asyncio.run(host.transport(command, argv, env, settings["selector"], binding, expected, stale, foreign, str(cwd)))

    mark("ADAPTER_DENIAL")

    def refuse(expected_pin):
        try:
            host.selected(stage, expected_pin)
        except ValueError:
            return
        raise ValueError("WRONG_SELECTION_ACCEPTED")

    wrong_pin = ("0" if pin[0] != "0" else "1") + pin[1:]
    refuse(wrong_pin)
    descriptor = stage / "selection.json"
    # Only the new synthetic registration is mutated, solely for negative controls.
    old_label = cwd / BASE_LABEL / "preview"
    old_label.mkdir(parents=True, exist_ok=True)
    old_launcher = old_label / "launch.py"
    if not old_launcher.exists():
        shutil.copyfile(launcher, old_launcher)
    need(sha(old_launcher.read_bytes()) == BASE_LAUNCH, "CONTROL_EXISTING_OTHER_LABEL")
    for mutation in (dict(product_commit=BASE_CANDIDATE), dict(launcher=str(old_launcher))):
        bad = json.dumps(settings | mutation, separators=(",", ":"), sort_keys=True).encode("ascii")
        descriptor.write_bytes(bad)
        try:
            refuse(pin)
            refuse(sha(bad))
        finally:
            descriptor.write_bytes(raw)
    need(descriptor.read_bytes() == raw and sha(path.read_bytes()) == sha(frozen), "SEALED_INPUTS_UNCHANGED")


def run(a):
    mark("HOST_ADMISSION", "NONE")
    need(os.name == "nt" and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
         and os.environ.get("GITHUB_REPOSITORY") == "eleancorleone-png/DistillFlow"
         and os.environ.get("GITHUB_ACTIONS") == "true", "ORDINARY_HOSTED_ONLY")
    mark("SOURCE_FREE")
    need(checkout_unavailable(a.checkout_probe), "SOURCE_FREE_WITNESS")
    launcher = a.installed / "preview" / "launch.py"
    need(not a.installed.exists() and a.installed.parent == a.scratch / "install", "EMPTY_WITNESS_INSTALL")
    mark("INSTALL_INIT")
    a.installed.parent.mkdir()
    initialized = launch(a.installer, "init-workspace", a.installed.parent, cwd=a.scratch)
    need(exact_proc(initialized, 0)["status"] == "WORKSPACE_READY", "ORDINARY_INSTALL_INIT")
    mark("INSTALL")
    installed = launch(a.installer, "install", a.archive, "--sha256", a.archive_sha256,
                       "--workspace", a.installed.parent, cwd=a.scratch)
    need(exact_proc(installed, 0)["status"] == "FILES_INSTALLED_NOT_EXECUTED", "ORDINARY_INSTALLED")
    mark("INSTALLED_PIN")
    need(a.installed.name == LABEL and sha(launcher.read_bytes()) == BASE_LAUNCH
         and a.launcher_sha256 == BASE_LAUNCH and sha(a.archive.read_bytes()) == a.archive_sha256, "FIXED_BUILD")
    provenance = json.loads((a.installed / "SOURCE-PROVENANCE.json").read_bytes())
    need(provenance["candidate_commit"] == a.candidate, "INSTALLED_CANDIDATE")
    mark("EXTERNAL_VERIFY")
    verified = launch(a.installer, "verify-installed", a.archive, "--sha256", a.archive_sha256,
                      "--workspace", a.installed.parent, cwd=a.scratch)
    need(exact_proc(verified, 0)["status"] == "INSTALLED_TREE_MATCH", "EXTERNAL_TREE_VERIFIED")
    mark("FIXTURE")
    sid = current_windows_sid(a.scratch)
    root = a.scratch / "registration140"
    root.mkdir()
    caller, group, inputs = (root / name for name in ("caller", "projects", "synthetic-in"))
    for path in (caller, group, inputs):
        path.mkdir()
    old = put(inputs / "original.txt", ORIGINAL)
    revision = put(inputs / "revision.txt", REVISION)
    policy = canonical(dict(schema="DF-INTEGER-REVIEW/1", target="tally", signature=["n"],
                            cases=[dict(inputs=[3], expected=5), dict(inputs=[-4], expected=-2)])) + b"\n"
    role_files = dict(zip(ROLES, (put(inputs / "integer.txt", MATERIAL_SOURCE),
                                 put(inputs / "proposal.json", canonical(dict(before="n + 7", after="n + 2")) + b"\n"),
                                 put(inputs / "policy.json", policy))))
    role_pins = {role: sha(path.read_bytes()) for role, path in role_files.items()}
    originals, revised = (group / name for name in ("originals", "revised"))
    for folder in (originals, revised):
        private(folder, sid)
    a_id, a_current, _ = seed(launcher, caller, originals, old, None, role_files, role_pins)
    b_id, b_current, b_stale = seed(launcher, caller, revised, old, revision, role_files, role_pins)
    mark("WRITER_DENIAL", "NONE")
    need(len({a_current, b_current, b_stale}) == 3 and a_id != b_id, "DISTINCT_LINEAGES")
    a_dest, b_dest, bad_dest = (root / name for name in ("original-host", "revision-host", "bad-host"))
    for path in (a_dest, b_dest, bad_dest):
        private(path, sid)
    bad = cli(revised, a_id, bad_dest, "REVISION")
    hold(launch(launcher, *bad, cwd=caller))
    hold(launch(launcher, *cli(revised, b_id, bad_dest, "ORIGINAL"), cwd=caller))
    hold(launch(launcher, *cli(revised, b_id, bad_dest / "wrong", "REVISION"), cwd=caller))
    need(not any(bad_dest.iterdir()), "DENIAL_NO_WRITES")
    for workspace, project, stage, current, binding, stale, foreign, intent in (
        (originals, a_id, a_dest, "ORIGINAL", a_current, b_stale, b_current, ORIGINAL_INTENT),
        (revised, b_id, b_dest, "REVISION", b_current, b_stale, a_current, REVISION_INTENT),
    ):
        bound = capture(workspace)
        registration(launcher, caller, workspace, project, stage, current, False, bound)
        raw = registration(launcher, caller, workspace, project, stage, current, True, bound)
        consume(a, launcher, caller, stage, workspace, project, raw, binding, stale, foreign, intent, current)
        mark("FINAL_CHECK", current)
        need(capture(workspace) == bound, "NO_PROJECT_CHANGES")
    return {"status": "PASS_BOUNDED_140_WINDOWS_HOSTED_REGISTRATION",
            "original": True, "revision": True, "ordinary": True,
            "model_or_formal_acceptance": False}


def main():
    p = argparse.ArgumentParser(allow_abbrev=False)
    for field in ("installed", "installer", "archive", "tooling", "sdk", "scratch", "checkout-probe"):
        p.add_argument("--" + field, type=Path, required=True)
    p.add_argument("--candidate", required=True)
    p.add_argument("--archive-sha256", required=True)
    p.add_argument("--launcher-sha256", required=True)
    p.add_argument("--adapter-sha256", required=True)
    a = p.parse_args()
    try:
        mark("INPUTS")
        # Fixed CI staging paths; shorten credentialed process args, then
        # resolve only those provided paths before installed subprocess calls.
        for field in ("installed", "installer", "archive", "tooling", "sdk", "scratch"):
            setattr(a, field, getattr(a, field).resolve(strict=field != "installed"))
        print(json.dumps(run(a), sort_keys=True))
        return 0
    except (Exception, KeyboardInterrupt) as error:
        return fail(error)


if __name__ == "__main__":
    sys.exit(main())
