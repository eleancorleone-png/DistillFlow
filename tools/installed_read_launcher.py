"""One CI-only editor transport bridge, never an installable launcher or consent UI."""
from contextlib import asynccontextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat
import sys
from types import ModuleType, SimpleNamespace

SOURCE = "b20cee936a83f0686f36b775f03f07a7654ec72e"
INSTALLER = (None, "6233f43079b21cabab3c4b70ca3216252776df4848cfea5ac1b263fa2daec3ba")
PRODUCT = (1259554, "ecb7bd9898ba27b9a2ee5d3b5e83a5caf9f201266d59e4a2f1341ffea144ae11")
ASSETS = (42592865, "4878e4c795ae6bac7c7f556fbc181c9b8181b6d0c204c5d2144b00bcb60e5593")
ENTRY = (37871, "7e9e5c519d6a15c035ac5f0272f2e01351e66f8d9c8523e0fd4168ad430a35a7")
ADAPTER = "a80b02fd7fd881132668c8e8f47ea2a910f687b47bf12dbea4f3b3e21a191e43"
PROTOCOL = (8124, "5436eab210b53cb3110cfafdf84dbb6ea0f1e4068e7263d71543d895e6050c24")
BRANCH = "refs/heads/work/w09-editor-winpipe-mode-probe"
SELECT = "a" * 32
PUBLIC = ("b" * 64, "c" * 64)
TEXT = "DF-W09-INSTALLED-GUARDED-CURRENT"
TOOL = "local_confirmed_intent_preview"
HOLD = "LOCAL_PREVIEW_HOLD"
INTENT = [dict(role="goal", text="Count synthetic lighthouse cards."),
          dict(role="confirmed", text="Keep the north stack last."),
          dict(role="confirmed", text="Keep all of the west stack.")]
SCHEMA = dict(
    type="object", additionalProperties=False, required=["selector", "binding"],
    properties=dict(selector=dict(type="string", pattern="^[0-9a-f]{32}$"),
                    binding=dict(type="string", pattern="^[0-9a-f]{64}$")))
PIN = re.compile(r"[a-f0-9]{64}")
SELECTOR = re.compile(r"[a-f0-9]{32}")


def check(ok):
    if not ok:
        raise ValueError("DF_W09_INSTALLED_BRIDGE_HOLD")


def exact_file(path, size, digest, limit):
    check(path.resolve(strict=True) == path)
    before = path.lstat()
    check(stat.S_ISREG(before.st_mode) and not getattr(before, "st_file_attributes", 0) & 0x400
          and before.st_nlink == 1 and before.st_size <= limit
          and (size is None or before.st_size == size))
    with path.open("rb") as stream:
        current = os.fstat(stream.fileno())
        check(os.path.samestat(before, current))
        data = stream.read(limit + 1)
    after = path.lstat()
    check(os.path.samestat(before, after) and len(data) == before.st_size
          and sha256(data).hexdigest() == digest)
    return data


def plain_dir(path):
    check(path.resolve(strict=True) == path)
    info = path.lstat()
    check(stat.S_ISDIR(info.st_mode) and not info.st_file_attributes & 0x400)


def write_once(path, body):
    # Scratch-only markers contain only fixed witness facts, never locators or pins.
    temp = path.with_suffix(".new")
    with temp.open("xb") as out:
        check(out.write(body) == len(body))
    temp.rename(path)


def wire(row):
    return (json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n").encode("ascii")


def synthetic_decision(entry, expected_binding):
    used = False

    def decide(line):
        nonlocal used
        try:
            check(not used)
            used = True
            row = json.loads(line)
            check(entry._confirm_frame(row, "REVISION", expected_binding) == line)
        except (ValueError, AttributeError, TypeError, KeyError):
            return b"DECLINE REGISTER"
        return ("CONFIRM REGISTER " + row["confirmation_id"]).encode("ascii")

    return decide


class Witness:
    """Wire validation only: never replaces or runs the installed read handler."""

    def __init__(self, install, fixture, kit):
        check(kit.launcher == install and kit.workspace == fixture
              and SELECTOR.fullmatch(kit.selector) and PIN.fullmatch(kit.binding))
        self.selector, self.binding = kit.selector, kit.binding
        self.bad_binding = ("1" if kit.binding == "0" * 64 else "0") * 64
        self.pending = {}
        self.initialize = self.initialized = self.list = False
        self.calls = 0
        self.completed = []
        self.failed = False

    def _deny(self):
        self.failed = True
        check(False)

    def receive(self, row):
        try:
            return self._receive(row)
        except (TypeError, ValueError, KeyError, AttributeError):
            self._deny()

    def _receive(self, row):
        method, req_id = row.get("method"), row.get("id")
        if method == "notifications/initialized":
            check("id" not in row and self.initialize and not self.initialized)
            self.initialized = True
            return row
        check(type(req_id) in (int, str) and req_id not in self.pending and len(self.pending) < 8)
        index = None
        if method == "initialize":
            client = row["params"]["clientInfo"]
            check(not self.initialize and not self.pending
                  and client["name"] == "Visual Studio Code" and client["version"] == "1.151.1"
                  and row["params"]["protocolVersion"] == "2025-11-25")
        elif method in ("tools/list", "ping"):
            check(self.initialized and (method != "tools/list" or not self.list))
        elif method == "tools/call":
            index = self.calls
            params = dict(row["params"])
            meta = params.pop("_meta", {})
            check(self.list and index < len(PUBLIC) and len(self.completed) == index
                  and type(meta) is dict and not set(meta) - {"progressToken"}
                  and ("progressToken" not in meta or
                       (type(meta["progressToken"]) in (int, str) and len(str(meta["progressToken"])) <= 128))
                  and params == dict(name=TOOL, arguments=dict(selector=SELECT, binding=PUBLIC[index])))
            self.calls += 1
            row = {**row, "params": {**row["params"], "arguments": {
                "selector": self.selector, "binding": self.binding if index == 0 else self.bad_binding}}}
        else:
            self._deny()
        self.pending[req_id] = method, index
        return row

    def send(self, row):
        try:
            return self._send(row)
        except (TypeError, ValueError, KeyError, AttributeError):
            self._deny()

    def _send(self, row):
        check("method" not in row and "error" not in row and row.get("id") in self.pending)
        method, index = self.pending.pop(row["id"])
        data = row["result"]
        if method == "initialize":
            check(data["protocolVersion"] == "2025-11-25" and "tools" in data["capabilities"]
                  and data["serverInfo"] == {"name": "distillflow-ci-preview-126", "version": "1"})
            self.initialize = True
        if method == "tools/list":
            tools = data["tools"]
            check(len(tools) == 1 and tools[0]["name"] == TOOL and tools[0]["inputSchema"] == SCHEMA)
            self.list = True
        if method == "tools/call":
            check(index == len(self.completed) and data.get("isError", False) is (index == 1))
            content = data["content"]
            check(type(content) is list and len(content) == 1
                  and type(content[0]) is dict and set(content[0]) == {"type", "text"}
                  and content[0]["type"] == "text")
            if index == 0:
                # Only accept the exact output of the pinned installed open-v1
                # for the already-guarded, disposable revised synthetic project.
                check(json.loads(content[0]["text"]) == dict(
                    schema="DF-LOCAL-CONTINUATION-INTENT-PREVIEW/1", status="LOCAL_PREVIEW_ONLY",
                    current="REVISION", binding_sha256=self.binding, draft_status="UNSENT",
                    local_verdict="LOCAL_CANDIDATE_MATCHED", origin="UNVERIFIED",
                    verification_scope="BOUNDED_LOCAL_INTEGER_CASES", task_completion="UNKNOWN",
                    intent=INTENT))
            else:
                check(content[0]["text"] == HOLD)
            self.completed.append(index)
            # The real binding and product payload must not reach the editor.
            text = TEXT if index == 0 else HOLD
            return {**row, "result": dict(isError=index == 1, content=[dict(type="text", text=text)])}
        return row

    def done(self):
        return not self.failed and not self.pending and self.list and self.completed == [0, 1]


async def observe_and_serve(serve, kit, receipt_root, install, fixture, state):
    from anyio import EndOfStream
    from mcp import types
    from mcp.server import stdio as transport
    from mcp.shared.message import SessionMessage

    witness = state["wire"] = Witness(install, fixture, kit)
    original = transport.stdio_server

    class Observe:
        def __init__(self, stream):
            self.stream = stream

        async def __aenter__(self):
            await self.stream.__aenter__()
            return self

        async def __aexit__(self, *detail):
            return await self.stream.__aexit__(*detail)

        def __aiter__(self):
            return self

        async def __anext__(self):
            try:
                return await self.receive()
            except EndOfStream:
                raise StopAsyncIteration from None

        async def receive(self):
            item = await self.stream.receive()
            if isinstance(item, Exception):
                witness._deny()
            row = item.message.model_dump(mode="json", by_alias=True, exclude_none=True)
            output = witness.receive(row)
            return item if output is row else SessionMessage(types.JSONRPCMessage.model_validate(output))

        async def send(self, item):
            row = item.message.model_dump(mode="json", by_alias=True, exclude_none=True)
            output = witness.send(row)
            await self.stream.send(item if output is row else SessionMessage(
                types.JSONRPCMessage.model_validate(output)))
            if witness.list and not state["discovery"]:
                write_once(receipt_root / "observed.json",
                           wire(dict(initialize=True, initialized=True, list=True, schema=True)))
                state["discovery"] = True
            if witness.done() and not state["calls"]:
                write_once(receipt_root / "call-observed.json",
                           wire(dict(current=True, wrong_binding_refused=True, synthetic=True,
                                     installed_product=True, native_consent=False)))
                state["calls"] = True

    @asynccontextmanager
    async def with_observer():
        async with original() as (read, write):
            yield Observe(read), Observe(write)

    transport.stdio_server = with_observer
    try:
        await serve(kit)
    finally:
        transport.stdio_server = original


def main():
    check(os.name == "nt" and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
          and len(sys.argv) == 1 and os.environ.get("GITHUB_ACTIONS") == "true"
          and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
          and os.environ.get("GITHUB_REPOSITORY") == "eleancorleone-png/DistillFlow"
          and os.environ.get("GITHUB_REF") == BRANCH and os.environ.get("GITHUB_RUN_ATTEMPT") == "1")
    script = Path(__file__).absolute()
    caller, stage = script.parent, script.parent.parent
    check(script.name == "installed_read_launcher.py" and caller.name == "caller" and Path.cwd() == caller)
    check(re.fullmatch(r"df-w09-editor-[0-9a-f]{32}", stage.name))
    fixture, selection, workspace = stage/"projects"/"revised", stage/"revision-host", stage/"install"
    for directory in (caller, stage, stage/"projects", fixture, selection, workspace):
        plain_dir(directory)
    installer, product, assets = stage/"bundle_installer.py", stage/"product.zip", stage/"assets.zip"
    module_path = caller/"windows_inherited_byte_pipe.py"
    mode_source = exact_file(module_path, 6219, "4d46b7cc6f56d5b119d9e92b731bf630faeff2fae3d207305c7506c045cf63ef", 262144)
    windows_modes = ModuleType("df_w09_exact_pipe_modes")
    windows_modes.__file__ = str(module_path)
    exec(compile(mode_source, windows_modes.__file__, "exec"), windows_modes.__dict__)
    try:
        mode_receipt = windows_modes.probe_inherited_modes()
    except RuntimeError as error:
        label = error.args[0] if error.args else None
        allowed = ("DISTINCT_STD_HANDLES_REQUIRED", "HANDLE_IS_NOT_PIPE", "PIPE_INFO_UNAVAILABLE",
                   "PIPE_STATE_UNAVAILABLE", "EXPECTED_WAIT_BYTE_CLIENT_PIPE", "PIPE_MODE_UNAVAILABLE",
                   "PIPE_MODE_READBACK_MISMATCH", "PIPE_MODE_RESTORE_FAILED")
        tag = label if label in allowed else "OTHER_HOLD"
        write_once(caller/"windows-mode-reason.json", wire(dict(reason=tag)))
        raise
    check(mode_receipt == dict(win32_byte_client=True, nowait_readback_both=True, wait_restored_both=True))
    write_once(caller/"windows-modes.json", wire(mode_receipt))
    raw_entry = exact_file(stage/"private_read_companion_141.py", *ENTRY, 262144)
    exact_file(installer, *INSTALLER, 262144)
    exact_file(product, *PRODUCT, 2000000)
    exact_file(assets, *ASSETS, 45000000)
    entry = ModuleType("df_ci_pinned_private_entry")
    entry.__file__ = str(stage/"private_read_companion_141.py")
    exec(compile(raw_entry, entry.__file__, "exec"), entry.__dict__)
    check((entry.S, entry.P, entry.F, entry.PROTOCOL) == (SOURCE, PRODUCT[1], ADAPTER, PROTOCOL[1]))
    _, _, installed, launcher, _ = entry._pinned_installation(installer, workspace, product)
    check(installed.parent == workspace)
    metadata = entry._read_selected_folder(installed, launcher, str(fixture))
    check(metadata["current"] == "REVISION")
    request = SimpleNamespace(installer=installer, product_archive=product, product_workspace=workspace,
                              assets=assets, assets_sha256=ASSETS[1], selection=selection,
                              selection_sha256=None, action="register-and-prepare",
                              confirm_prepare=True, project_directory=fixture,
                              project_id=metadata["project_id"], current="REVISION",
                              expected_binding=metadata["binding_sha256"])
    state = {"wire": None, "discovery": False, "calls": False}
    original_module = entry._module

    def module(name, raw, module_path):
        mod = original_module(name, raw, module_path)
        if name == "_verified_protocol":
            check(len(raw) == PROTOCOL[0] and sha256(raw).hexdigest() == PROTOCOL[1]
                  and module_path == selection/"server"/"local_preview_mcp_protocol.py")
            serve = mod.serve

            async def wrapped(kit):
                check(kit.binding == metadata["binding_sha256"] and kit.project == metadata["project_id"])
                return await observe_and_serve(serve, kit, caller, launcher, fixture, state)

            mod.serve = wrapped
        return mod

    # _serve still verifies selection/ACL/package and calls the untouched serve
    # and run_selected code. Only the official SDK stream is observed/mapped.
    entry._module = module
    code = entry.private_session(request, synthetic_decision(entry, metadata["binding_sha256"]))
    if code != 0:
        return code  # Keep ambiguous registration and failed serving distinct.
    if not (state["wire"] and state["wire"].done() and state["discovery"] and state["calls"]):
        return 75
    try:
        write_once(caller / "session-closed.json", wire(dict(clean=True, installed_product=True, native_consent=False)))
    except (OSError, ValueError):
        return 75
    return 0


if __name__ == "__main__":
    try:
        status = main()
    except (Exception, KeyboardInterrupt):
        status = 73
    if status:
        print("DF_W09_INSTALLED_BRIDGE_HOLD_" + str(status), file=sys.stderr, flush=True)
    sys.exit(status)

