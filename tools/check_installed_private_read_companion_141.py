"""Hosted ordinary Windows witness of the actual delivered offline companion."""
import argparse
import asyncio
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sys
from tempfile import TemporaryFile

if __name__ == "__main__" and sys.flags.isolated:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_installed_local_confirmed_intent_preview_120 as legacy
import check_installed_local_result_registration_140 as fixture


_PHASE = "INPUTS"


def mark(phase):
    global _PHASE
    _PHASE = phase


def digest(raw):
    return sha256(raw).hexdigest()


def options(a, stage):
    return ["--installer", str(a.installer), "--product-archive", str(a.product_archive),
            "--product-workspace", str(a.product_workspace), "--assets", str(a.assets),
            "--assets-sha256", a.assets_sha256, "--selection", str(stage)]


def refused(result):
    legacy.need(result.returncode == 2 and result.stdout == b""
                and result.stderr.strip() == b"PRIVATE_READ_COMPANION_HOLD_NO_WRITE", "NO_WRITE_HOLD")


def assembled(a, caller, stage, workspace, identity, current, snapshot):
    arguments = ["register-and-prepare", *options(a, stage), "--project-directory", str(workspace),
                 "--project-id", identity, "--current", current]
    refused(legacy.launch(a.entry, *arguments, cwd=caller))
    legacy.need(not any(stage.iterdir()), "UNCONFIRMED_TARGET_EMPTY")
    mark("CONSENT_DENIED")
    with legacy.Guided(a.entry, caller, arguments + ["--confirm-prepare"]) as denied:
        actual = denied.read()
        live_id = actual.get("confirmation_id")
        legacy.need(type(live_id) is str and re.fullmatch(r"[0-9a-f]{32}", live_id)
                    and actual == dict(status="CONFIRM_LOCAL_RESULT_REGISTRATION", current=current,
                                       confirmation_id=live_id), "ACTUAL_DECLINE_PROMPT")
        denied.send("DECLINE REGISTER")
        refused(denied.finish())
    legacy.need(not any(stage.iterdir()) and legacy.capture(workspace) == snapshot,
                "REAL_DECLINE_NO_WRITE")
    mark("ASSEMBLE")
    with legacy.Guided(a.entry, caller, arguments + ["--confirm-prepare"]) as live:
        row = live.read()
        token = row.get("confirmation_id")
        legacy.need(type(token) is str and re.fullmatch(r"[0-9a-f]{32}", token)
                    and row == dict(status="CONFIRM_LOCAL_RESULT_REGISTRATION", current=current,
                                    confirmation_id=token)
                    and not any(stage.iterdir()) and legacy.capture(workspace) == snapshot, "REAL_140_PROMPT")
        live.send("CONFIRM REGISTER " + token)
        result = live.finish()
    legacy.need(result.returncode == 0 and not result.stderr
                and result.stdout.strip() == b"PRIVATE_READ_COMPANION_PREPARED"
                and {p.name for p in stage.iterdir()} == {"selection.json", "server", "sdk"},
                "REAL_141_PREPARED")
    raw = (stage / "selection.json").read_bytes()
    state = legacy.capture(stage)
    refused(legacy.launch(a.entry, "prepare", *options(a, stage), "--selection-sha256", digest(raw),
                          "--confirm-prepare", cwd=caller))
    refused(legacy.launch(a.entry, "serve", *options(a, stage), "--selection-sha256", "0" * 64, cwd=caller))
    legacy.need(state == legacy.capture(stage) and legacy.capture(workspace) == snapshot, "REFUSAL_READ_ONLY")
    return json.loads(raw), digest(raw), state


async def sdk_test(a, caller, stage, own, own_pin, other, stale, expected):
    from mcp import ClientSession, StdioServerParameters, types
    from mcp.client.stdio import stdio_client
    argv = ["-I", "-B", "-S", str(a.entry), "serve", *options(a, stage), "--selection-sha256", own_pin]
    params = StdioServerParameters(command=sys.executable, args=argv, cwd=str(caller), encoding="utf-8")
    with TemporaryFile(mode="w+b") as err:
        async with asyncio.timeout(60):
            async with stdio_client(params, errlog=err) as (source, sink):
                async with ClientSession(source, sink) as api:
                    await api.initialize()
                    listed = (await api.list_tools()).tools
                    legacy.need(len(listed) == 1 and listed[0].name == "local_confirmed_intent_preview", "ONE_TOOL")
                    for selector, binding, payload in (
                        (own["selector"], own["binding"], expected),
                        (own["selector"], stale, None),
                        (other["selector"], own["binding"], None),
                        (other["selector"], other["binding"], None),
                        (own["selector"], own["binding"], expected),
                    ):
                        response = await api.call_tool(listed[0].name, arguments=dict(selector=selector, binding=binding))
                        legacy.need(response.isError == (payload is None)
                                    and response.structuredContent is None and len(response.content) == 1
                                    and isinstance(response.content[0], types.TextContent)
                                    and response.content[0].text.encode("utf-8") ==
                                        (b"LOCAL_PREVIEW_HOLD" if payload is None else payload), "EXACT_SCOPED_READ")


def execute(a):
    legacy.need(os.name == "nt" and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
                and os.environ.get("GITHUB_REPOSITORY") == "eleancorleone-png/DistillFlow"
                and os.environ.get("GITHUB_ACTIONS") == "true"
                and legacy.checkout_unavailable(a.checkout_probe), "ORDINARY_NO_SOURCE")
    legacy.need(digest(a.entry.read_bytes()) == a.entry_sha256, "FIXED_COMPANION_ENTRY")
    label = "distillflow-personal-cloud@0.92.0"
    lhash = "6f5ef8fd094e1eacefee3c577bc127bee7644f7444dd16d8ff85024039f9123e"
    phash = "bc058bee9a8aecb4d7af6aa9be480f98b7e4126fa904e620b9e4cbd9ade20dad"
    mark("INSTALL")
    a.product_workspace = a.scratch / "install"
    a.product_workspace.mkdir()
    legacy.need(legacy.exact_proc(legacy.launch(a.installer, "init-workspace", a.product_workspace,
                                                cwd=a.scratch),0)["status"] == "WORKSPACE_READY", "WORKSPACE_READY")
    legacy.need(legacy.exact_proc(legacy.launch(a.installer, "install", a.product_archive, "--sha256", phash,
                "--workspace", a.product_workspace, cwd=a.scratch),0)["status"] == "FILES_INSTALLED_NOT_EXECUTED",
                "FIXED_INSTALLED_PRODUCT")
    launcher = a.product_workspace / label / "preview" / "launch.py"
    legacy.need(digest(launcher.read_bytes()) == lhash, "FIXED_LAUNCHER")
    caller, group, materials = (a.scratch / name for name in ("caller", "projects", "inputs"))
    for d in (caller, group, materials):
        d.mkdir()
    source = legacy.put(materials / "original.txt", fixture.ORIGINAL)
    revision = legacy.put(materials / "revision.txt", fixture.REVISION)
    policy = legacy.canonical(dict(schema="DF-INTEGER-REVIEW/1", target="tally", signature=["n"],
                                   cases=[dict(inputs=[3], expected=5), dict(inputs=[-4], expected=-2)])) + b"\n"
    roles = dict(zip(legacy.ROLES, (
        legacy.put(materials / "baseline.txt", legacy.MATERIAL_SOURCE),
        legacy.put(materials / "proposal.json", legacy.canonical(dict(before="n + 7", after="n + 2")) + b"\n"),
        legacy.put(materials / "policy.json", policy))))
    pins = {role: digest(path.read_bytes()) for role, path in roles.items()}
    sid = legacy.current_windows_sid(a.scratch)
    paths = [group / "original", group / "revised"]
    stages = [a.scratch / "original-host", a.scratch / "revision-host"]
    for path in (*paths, *stages):
        legacy.private(path, sid)
    mark("SEED")
    seeded = [fixture.seed(launcher, caller, paths[0], source, None, roles, pins),
              fixture.seed(launcher, caller, paths[1], source, revision, roles, pins)]
    current = ["ORIGINAL", "REVISION"]
    intent = [fixture.ORIGINAL_INTENT, fixture.REVISION_INTENT]
    checkpoints = [legacy.capture(p) for p in paths]
    result = [assembled(a, caller, stage, path, seed[0], kind, check)
              for stage,path,seed,kind,check in zip(stages, paths, seeded, current, checkpoints)]
    # The test itself uses the delivered SDK from the product-prepared tree:
    # no SDK fixture download, copy or import from an ambient site.
    mark("SDK_SETUP")
    client_sdk = stages[0] / "sdk"
    protocol = stages[0] / "server" / "local_preview_mcp_protocol.py"
    import importlib.util
    protocol_spec = importlib.util.spec_from_file_location("_df141_client_sdk_check", protocol)
    protocol_module = importlib.util.module_from_spec(protocol_spec)
    protocol_spec.loader.exec_module(protocol_module)
    protocol_module.install_sdk_import_path(client_sdk)
    for i, ((bound, selection_pin, state), stage, seed, version, ions) in enumerate(
        zip(result, stages, seeded, current, intent)):
        legacy.need(bound["binding"] == seed[1] and result[1-i][0]["selector"] != bound["selector"], "BOUND")
        expected = legacy.canonical(dict(schema="DF-LOCAL-CONTINUATION-INTENT-PREVIEW/1",
                        status="LOCAL_PREVIEW_ONLY", current=version, binding_sha256=seed[1],
                        draft_status="UNSENT", local_verdict="LOCAL_CANDIDATE_MATCHED", origin="UNVERIFIED",
                        verification_scope="BOUNDED_LOCAL_INTEGER_CASES", task_completion="UNKNOWN",
                        intent=ions)) + b"\n"
        mark("SDK_EXACT")
        refused(legacy.launch(a.entry, "serve", *options(a, stage), "--selection-sha256",
                              result[1-i][1], cwd=caller))
        asyncio.run(sdk_test(a, caller, stage, bound, selection_pin, result[1-i][0], seeded[1][2], expected))
        mark("NO_MUTATION")
        legacy.need(state == legacy.capture(stage) and checkpoints[i] == legacy.capture(paths[i]),
                    "NO_MUTATION_ON_SERVE")
    return dict(status="PASS_BOUNDED_141_INSTALLED_PRIVATE_COMPANION", original=True,
                revision=True, sdk_runtime_without_checkout=True, model_or_formal_acceptance=False)


def main():
    p = argparse.ArgumentParser(allow_abbrev=False)
    for field in ("installer", "product-archive", "assets", "entry", "scratch", "checkout-probe"):
        p.add_argument("--" + field, type=Path, required=True)
    p.add_argument("--entry-sha256", required=True)
    p.add_argument("--assets-sha256", required=True)
    args = p.parse_args()
    try:
        for field in ("installer", "product_archive", "assets", "entry", "scratch"):
            setattr(args, field, getattr(args, field).resolve(strict=True))
        print(json.dumps(execute(args), sort_keys=True))
        return 0
    except (Exception, KeyboardInterrupt) as error:
        reason = ("TIMEOUT" if isinstance(error, TimeoutError) else
                  "ACCESS" if isinstance(error, PermissionError) else
                  "MISSING" if isinstance(error, FileNotFoundError) else
                  "INTERRUPTED" if isinstance(error, KeyboardInterrupt) else "REJECTED")
        print(f"DF141_WITNESS_HOLD:{_PHASE}:{reason}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
