"""Editor-only test shim around the existing pinned v3 protocol; no product read."""
import asyncio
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
                state["pending"][data["id"]] = method
            else:
                (root / "unexpected").touch(exist_ok=True)
                raise ValueError("WITNESS_DISCOVERY_ONLY")
            return item

        async def send(self, item):
            data = item.message.model_dump(mode="json", by_alias=True, exclude_none=True)
            method = state["pending"].pop(data.get("id"), None)
            result = data.get("result", {})
            if method == "initialize":
                state["initialize"] = ("tools" in result.get("capabilities", {})
                                       and result.get("serverInfo", {}).get("name")
                                       == "distillflow-ci-preview-126")
            if method == "tools/list":
                tools = result.get("tools", [])
                state["list"] = (len(tools) == 1 and tools[0].get("name") == core.TOOL
                                 and tools[0].get("inputSchema") == expected)
            await self.stream.send(item)
            receipt = root / "observed.json"
            if state["initialize"] and state["initialized"] and state["list"] and not receipt.exists():
                # An atomic rename keeps a reader from accepting partial evidence.
                work = root / "observed.new"
                with work.open("x", encoding="utf-8") as f:
                    json.dump(dict(initialize=True, initialized=True, list=True, schema=True), f)
                work.rename(receipt)

    @asynccontextmanager
    async def witness_stdio():
        async with original() as (read, write):
            yield Observe(read), Observe(write)

    transport.stdio_server = witness_stdio
    # The shim never forwards tools/call and no installed product is supplied.
    asyncio.run(core.serve(None))
    return 0


if __name__ == "__main__":
    sys.exit(main())
