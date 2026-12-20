"""Scoped local preview MCP protocol core (engineering witness)."""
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

TOOL = "local_confirmed_intent_preview"
HOLD = "LOCAL_PREVIEW_HOLD"
SCHEMA = "DF-LOCAL-CONTINUATION-INTENT-PREVIEW/1"
_dll_paths = []
KEYS = {"schema", "status", "current", "binding_sha256", "draft_status",
        "local_verdict", "origin", "verification_scope", "task_completion", "intent"}
PIN = re.compile("[0-9a-f]{64}")
SELECTOR = re.compile("[0-9a-f]{32}")


def install_sdk_import_path(sdk_home):
    # The ordinary witness stages this pinned, read-only CI-only dependency directory.
    sdk_home = Path(sdk_home)
    if not sdk_home.is_absolute() or sdk_home.resolve(strict=True) != sdk_home:
        raise ValueError("witness SDK path")
    # PyWin32's pinned wheel puts its extensions in win32 and its Python
    # glue in win32/lib. Add only those exact paths and its DLL directory;
    # never process .pth files or general site hooks.
    win32 = sdk_home / "win32"
    glue = win32 / "lib"
    dlls = sdk_home / "pywin32_system32"
    for path in (win32, glue, dlls):
        if not path.is_dir() or path.resolve(strict=True) != path:
            raise ValueError("witness staged platform dependency")
    sys.path[0:0] = [str(sdk_home), str(win32), str(glue)]
    _dll_paths.append(os.add_dll_directory(str(dlls)))
    mcp = find_spec("mcp")
    if (version("mcp") != "1.30.0" or mcp is None or not mcp.origin
            or Path(mcp.origin).resolve(strict=True) != (sdk_home / "mcp" / "__init__.py")):
        raise ValueError("witness SDK identity")


def run_selected(*, launcher, workspace, project_id, selected, supplied, expected_binding, binding, directory):
    if type(supplied) is not str or not SELECTOR.fullmatch(supplied) or supplied != selected:
        return None
    if type(binding) is not str or not PIN.fullmatch(binding) or binding != expected_binding:
        return None
    env = {name: os.environ[name] for name in
           ("SystemRoot", "WINDIR", "SystemDrive", "PATH", "TEMP", "TMP", "APPDATA",
            "LOCALAPPDATA", "USERPROFILE") if name in os.environ}
    with subprocess.Popen(
        [sys.executable, "-I", "-B", "-S", str(launcher), "local-verify-result", "open",
         "--directory", str(workspace), "--project-id", project_id, "--continuation-preview",
         "--expected-binding-sha256", binding, "--include-confirmed-intent"],
        cwd=directory, env=env, shell=False, stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE) as proc:
        with ThreadPoolExecutor(max_workers=2) as readers:
            stdout = readers.submit(proc.stdout.read, 16_385)
            stderr = readers.submit(proc.stderr.read, 1)
            try:
                stdout_bytes = stdout.result(timeout=12)
                if not 0 < len(stdout_bytes) <= 16_384 or stderr.result(timeout=1):
                    return None
                if proc.wait(timeout=1) != 0:
                    return None
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait(timeout=1)
    payload = stdout_bytes.decode("utf-8", errors="strict")
    result = json.loads(payload)
    if (type(result) is not dict or result.keys() != KEYS or result["schema"] != SCHEMA
            or result["status"] != "LOCAL_PREVIEW_ONLY" or result["binding_sha256"] != binding
            or result["current"] not in ("ORIGINAL", "REVISION") or result["draft_status"] != "UNSENT"
            or result["origin"] != "UNVERIFIED" or result["task_completion"] != "UNKNOWN"
            or result["verification_scope"] != "BOUNDED_LOCAL_INTEGER_CASES"
            or result["local_verdict"] not in ("LOCAL_CANDIDATE_MATCHED", "LOCAL_CANDIDATE_MISMATCH")
            or type(result["intent"]) is not list or not 2 <= len(result["intent"]) <= 8):
        return None
    for i, row in enumerate(result["intent"]):
        if (type(row) is not dict or row.keys() != {"role", "text"}
                or row["role"] != ("confirmed" if i else "goal") or type(row["text"]) is not str):
            return None
    return payload


async def serve(kit):
    from mcp import types
    from mcp.server import Server
    from mcp.server.stdio import stdio_server

    holder = Server("distillflow-ci-preview-126", version="1")

    @holder.list_tools()
    async def list_tools():
        return [types.Tool(name=TOOL, description="Read only a preselected synthetic current intent.",
                           inputSchema={"type": "object", "additionalProperties": False,
                               "required": ["selector", "binding"],
                               "properties": {"selector": {"type": "string", "pattern": "^[0-9a-f]{32}$"},
                                              "binding": {"type": "string", "pattern": "^[0-9a-f]{64}$"}}})]

    @holder.call_tool(validate_input=False)
    async def call_tool(name, arguments):
        try:
            exact = type(arguments) is dict and arguments.keys() == {"selector", "binding"}
            payload = (await asyncio.to_thread(run_selected, launcher=kit.launcher, workspace=kit.workspace,
                       project_id=kit.project, selected=kit.selector, supplied=arguments["selector"],
                       expected_binding=kit.binding, binding=arguments["binding"], directory=Path.cwd())
                       if name == TOOL and exact else None)
        except (OSError, ValueError, TypeError, KeyError, TimeoutError, subprocess.SubprocessError):
            payload = None
        return types.CallToolResult(isError=payload is None,
               content=[types.TextContent(type="text", text=payload if payload is not None else HOLD)])

    async with stdio_server() as (read, write):
        await holder.run(read, write, holder.create_initialization_options())


