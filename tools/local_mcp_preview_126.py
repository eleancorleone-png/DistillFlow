"""126 test-only stdio bridge. Not a product endpoint or production authority."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import asyncio
from importlib.metadata import version
from importlib.util import find_spec
import json
import logging
import os
from pathlib import Path
import re
import subprocess
import sys
import uuid

REF = "refs/heads/work/w09-local-mcp-preview-witness-126"
# The isolated worker only imports a known sibling staged as test tooling.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from local_preview_mcp_protocol import HOLD, PIN, SELECTOR, TOOL, install_sdk_import_path, serve


def trusted_environment():
    if not (os.name == "nt" and os.environ.get("GITHUB_ACTIONS") == "true"
            and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
            and os.environ.get("GITHUB_REPOSITORY") == "eleancorleone-png/DistillFlow"
            and os.environ.get("GITHUB_EVENT_NAME") == "push"
            and os.environ.get("GITHUB_REF") == REF
            and re.fullmatch("[0-9a-f]{40}", os.environ.get("GITHUB_SHA", ""))):
        raise ValueError("witness scope")


async def run_witness(opts, selector, expected, stale_binding, same_verdict_other_binding):
    from mcp import ClientSession, StdioServerParameters, types
    from mcp.client.stdio import stdio_client

    active = json.loads(expected)["binding_sha256"]
    wrong = ("0" if selector[0] != "0" else "1") + selector[1:]
    if len({active, stale_binding, same_verdict_other_binding}) != 3:
        raise ValueError("independent binding variants")

    async def witness_with_preselection(trusted_binding, cases):
        server = StdioServerParameters(
            command=sys.executable,
            args=["-I", "-B", "-S", str(Path(__file__).resolve()), str(opts.sdk_home),
                  str(opts.launcher), str(opts.workspace), opts.project, selector, trusted_binding],
            env={name: os.environ[name] for name in ("GITHUB_ACTIONS", "RUNNER_ENVIRONMENT",
                 "GITHUB_REPOSITORY", "GITHUB_EVENT_NAME", "GITHUB_REF", "GITHUB_SHA")},
            cwd=opts.cwd, encoding="utf-8",
        )
        with open(os.devnull, "w", encoding="utf-8") as stderr:
            async with asyncio.timeout(30):
                async with stdio_client(server, errlog=stderr) as (read, write):
                    async with ClientSession(read, write) as client:
                        _ = await client.initialize()
                        listed = (await client.list_tools()).tools
                        if len(listed) != 1 or listed[0].name != TOOL:
                            raise ValueError("one listed tool")
                        for candidate_selector, candidate_binding, data in cases:
                            got = await client.call_tool(TOOL, arguments={
                                "selector": candidate_selector, "binding": candidate_binding})
                            if (got.isError != (data is None) or got.structuredContent is not None
                                or len(got.content) != 1 or not isinstance(got.content[0], types.TextContent)
                                or got.content[0].text != (HOLD if data is None else data.decode("utf-8"))):
                                raise ValueError("tool response")

    await witness_with_preselection(active, [(selector, stale_binding, None),
        (selector, same_verdict_other_binding, None), (wrong, active, None),
        (selector, active, expected)])
    # This new listener is deliberately bootstrapped with the old pin that
    # the operator recorded before the actual revision. The matching caller
    # pin passes adapter selection; the real installed product denies it.
    await witness_with_preselection(stale_binding, [(selector, stale_binding, None)])


def exercise(sdk_home, launcher, workspace, project, cwd, expected, stale, other):
    trusted_environment()
    install_sdk_import_path(sdk_home)
    from secrets import token_hex
    logging.disable(logging.CRITICAL)
    args = argparse.Namespace(sdk_home=sdk_home, launcher=launcher, workspace=workspace,
                              project=project, cwd=cwd)
    asyncio.run(run_witness(args, token_hex(16), expected, stale, other))


def main():
    argv = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    for field in ("sdk_home", "launcher", "workspace"):
        argv.add_argument(field, type=Path)
    for field in ("project", "selector", "binding"):
        argv.add_argument(field)
    try:
        args = argv.parse_args()
        trusted_environment()
        if (not SELECTOR.fullmatch(args.selector) or not PIN.fullmatch(args.binding)
                or str(uuid.UUID(args.project)) != args.project
                or not args.workspace.is_absolute() or args.workspace.resolve(strict=True) != args.workspace
                or not args.launcher.is_absolute() or args.launcher.resolve(strict=True) != args.launcher
                or args.launcher.name != "launch.py" or args.launcher.parent.name != "preview"
                or args.launcher.parent.parent.name != "distillflow-personal-cloud@0.91.0"):
            raise ValueError("preselected fixture")
        install_sdk_import_path(args.sdk_home)
        logging.disable(logging.CRITICAL)
        asyncio.run(serve(args))
    except Exception:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
