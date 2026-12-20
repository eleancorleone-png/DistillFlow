"""Editor-only test shim around the existing pinned v3 protocol; no product read."""
import asyncio
from types import SimpleNamespace
from contextlib import asynccontextmanager
import json
import os
from pathlib import Path
import sys


def main():
    if os.name != "nt" or os.environ.get("GITHUB_ACTIONS") != "true":
        return 73
    if len(sys.argv) != 2 or not (sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode):
        return 73
    root = Path(sys.argv[1])
    if root != Path(os.environ["DF_EDITOR_FIXTURE"]) or not root.is_absolute():
        return 73
    (root / "server-entered").touch(exist_ok=False)
    repo_tools = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(repo_tools))
    import private_protocol_v3 as core
    core.install_sdk_import_path(root / "sdk")
    from anyio import EndOfStream
    from mcp.server import stdio as transport

    expected = {
        "type": "object", "additionalProperties": False,
        "required": ["selector", "binding"],
        "properties": {"selector": {"type": "string", "pattern": "^[0-9a-f]{32}$"},
                       "binding": {"type": "string", "pattern": "^[0-9a-f]{64}$"}},
    }
    state = dict(pending={}, initialize=False, initialized=False, list=False)
    original = transport.stdio_server
    selector, current, stale = "a" * 32, "b" * 64, "c" * 64
    fixture_text = "DF-W09-EDITOR-FIXTURE-CURRENT"
    allowed = (current, stale)
    call_requests = []
    call_responses = set()

    def fixture_read(**request):
        # This deliberately does not use a real install or read any project.
        if (request["selected"], request["supplied"], request["expected_binding"],
                request["binding"]) == (selector, selector, current, current):
            return fixture_text
        return None

    def publish(name, row):
        path = root / name
        if path.exists():
            return
        scratch = path.with_suffix(".new")
        with scratch.open("x", encoding="utf-8") as file:
            json.dump(row, file)
        scratch.rename(path)

    class Observe:
        def __init__(self, stream):
            self.stream = stream

        async def __aenter__(self):
            await self.stream.__aenter__()
            return self

        async def __aexit__(self, *details):
            return await self.stream.__aexit__(*details)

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
                raise item
            data = item.message.model_dump(mode="json", by_alias=True, exclude_none=True)
            method = data.get("method")
            if method == "notifications/initialized" and state["initialize"]:
                state["initialized"] = True
            elif method in ("initialize", "tools/list", "ping") and "id" in data:
                if ((method == "tools/list" and not state["initialized"])
                    or data["id"] in state["pending"] or len(state["pending"]) >= 8):
                    raise ValueError("WITNESS_ORDER")
                state["pending"][data["id"]] = method, None
            elif method == "tools/call" and "id" in data and state["list"]:
                params = dict(data.get("params", {}))
                # Pinned VS Code sends _meta even outside Chat, for progress.
                # No chat identifiers, tracing fields, or alternative arguments.
                meta = params.pop("_meta", {})
                progress = meta.get("progressToken") if type(meta) is dict else None
                index = len(call_requests)
                if (type(meta) is not dict or set(meta) - {"progressToken"}
                        or ("progressToken" in meta
                            and (type(progress) not in (str, int) or len(str(progress)) > 128))
                        or data["id"] in state["pending"] or index >= len(allowed)
                        or params != dict(name=core.TOOL,
                                          arguments=dict(selector=selector, binding=allowed[index]))):
                    (root / "unexpected").touch(exist_ok=True)
                    raise ValueError("WITNESS_CALL_SCOPE")
                call_requests.append(index)
                state["pending"][data["id"]] = method, index
            else:
                (root / "unexpected").touch(exist_ok=True)
                raise ValueError("WITNESS_UNEXPECTED_REQUEST")
            return item

        async def send(self, item):
            data = item.message.model_dump(mode="json", by_alias=True, exclude_none=True)
            method, index = state["pending"].pop(data.get("id"), (None, None))
            if method is None or "method" in data:
                (root / "unexpected").touch(exist_ok=True)
                raise ValueError("WITNESS_UNSOLICITED_OUTPUT")
            result = data.get("result", {})
            if method == "initialize":
                state["initialize"] = ("tools" in result.get("capabilities", {})
                                       and result.get("serverInfo", {}).get("name")
                                       == "distillflow-ci-preview-126")
            if method == "tools/list":
                tools = result.get("tools", [])
                state["list"] = (len(tools) == 1 and tools[0].get("name") == core.TOOL
                                 and tools[0].get("inputSchema") == expected)
            if method == "tools/call":
                value = fixture_text if index == 0 else core.HOLD
                if (result.get("isError", False) is not (index == 1)
                        or result.get("content") != [dict(type="text", text=value)]):
                    (root / "unexpected").touch(exist_ok=True)
                    raise ValueError("WITNESS_CALL_RESPONSE")
                call_responses.add(index)
            await self.stream.send(item)
            if state["initialize"] and state["initialized"] and state["list"]:
                publish("observed.json", dict(initialize=True, initialized=True, list=True, schema=True))
            if call_responses == {0, 1}:
                publish("call-observed.json", dict(current=True, stale_refused=True, synthetic=True))

    @asynccontextmanager
    async def witness_stdio():
        async with original() as (read, write):
            yield Observe(read), Observe(write)

    transport.stdio_server = witness_stdio
    # Only the two fixed test cases enter the real core call handler.
    core.run_selected = fixture_read
    kit = SimpleNamespace(launcher=None, workspace=None, project=None,
                          selector=selector, binding=current)
    asyncio.run(core.serve(kit))
    return 0


if __name__ == "__main__":
    sys.exit(main())
