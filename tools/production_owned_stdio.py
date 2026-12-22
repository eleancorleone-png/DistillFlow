"""W09 candidate: SDK public MCP and a separate guarded, single-owner private write."""
import json
from collections import deque
from dataclasses import dataclass
from importlib.metadata import version

import anyio
from mcp import types
from mcp.server import Server
from mcp.server.lowlevel import NotificationOptions
from mcp.shared.message import SessionMessage

from production_read_session import HOLD, READY, TERMINATED, TOOL
from windows_pipe_writer import Control, Outcome, WindowsPipeWriter

MAX_FRAME, MAX_QUEUE, MAX_IDS = 16384, 8, 1024


class _Stop(Exception):
    pass


def _map(pairs):
    row = dict(pairs)
    if len(row) != len(pairs):
        raise ValueError("DUPLICATE_KEY")
    return row


def _response(ident, payload):
    return types.JSONRPCResponse(jsonrpc="2.0", id=ident,
        result=payload.model_dump(mode="json", by_alias=True, exclude_none=True))


def _hold(ident):
    return _response(ident, types.CallToolResult(isError=True,
        content=[types.TextContent(type="text", text=HOLD)]))


@dataclass
class _Slot:
    ident: object
    ticket: object = None
    done: bool = False
    used: bool = False


class _Pump:
    def __init__(self, pipe, codes, editor, local):
        self.pipe, self.codes, self.editor, self.local = pipe, codes, editor, local
        self.inbox, self.tail, self.seen, self.cancelled = deque(), b"", set(), set()
        self.active = None
        self.closing = None
        self.init_id = None
        self.init_sent = self.initialized = False
        self.known_ready = False
        self.list_seen = False
        self.first_list_id = None
        self.empty_list_delivered = False
        self.writer = WindowsPipeWriter(pipe, native_codes=codes,
            take_current=local.take_current, poll_phase=local.poll_phase,
            stop=editor.eof, drain_control=self.controls)

    def close(self, why):
        if self.closing is None:
            self.closing = why
            self.editor.eof()

    def pull(self, ident):
        """Read currently available bytes, handling terminal controls, not dispatching."""
        for _ in range(MAX_QUEUE):
            status, data, _ = self.pipe.read_some()
            if status is self.codes.EOF:
                self.close("EOF")
                return Control.EOF
            if status is self.codes.EMPTY:
                return Control.CLEAR
            if status is not self.codes.DATA or not data:
                self.close("INPUT_HOLD")
                return Control.UNKNOWN
            self.tail += data
            while b"\n" in self.tail:
                line, self.tail = self.tail.split(b"\n", 1)
                if not line or len(line) > MAX_FRAME:
                    raise _Stop("FRAME_HOLD")
                try:
                    rpc = types.JSONRPCMessage.model_validate(
                        json.loads(line.decode("utf-8"), object_pairs_hook=_map)).root
                except (ValueError, RecursionError):
                    raise _Stop("FRAME_HOLD") from None
                if isinstance(rpc, types.JSONRPCNotification) and rpc.method == "notifications/cancelled":
                    try:
                        cancel = types.CancelledNotification.model_validate(rpc.model_dump()).params.requestId
                    except ValueError:
                        raise _Stop("CONTROL_HOLD") from None
                    if type(cancel) not in (str, int) or len(self.cancelled) >= MAX_IDS:
                        raise _Stop("CONTROL_HOLD")
                    # A request and its cancellation may arrive in a single
                    # native read, before an active worker slot even exists.
                    self.cancelled.add((type(cancel), cancel))
                    if ident is not None and (type(ident), ident) in self.cancelled:
                        self.close("CANCEL")
                        return Control.CANCEL
                    continue
                if len(self.inbox) == MAX_QUEUE:
                    raise _Stop("INPUT_BOUND")
                self.inbox.append(rpc)
            if len(self.tail) > MAX_FRAME:
                raise _Stop("FRAME_HOLD")
        raise _Stop("INPUT_BOUND")

    def controls(self, ident):
        if self.closing is not None:
            return Control.UNKNOWN
        try:
            if (type(ident), ident) in self.cancelled:
                self.close("CANCEL")
                return Control.CANCEL
            status = self.pull(ident)
            # A split control frame is fine in the main input loop, but not
            # safe to ignore at the final private publication boundary.
            if status is Control.CLEAR and self.tail:
                self.close("CONTROL_PARTIAL")
                return Control.UNKNOWN
            return status
        except _Stop as exc:
            self.close(exc.args[0])
            return Control.UNKNOWN

    def public_write(self, rpc):
        if self.closing is not None:
            return
        if self.local.poll_phase() == TERMINATED:
            self.close("TERMINATED")
            return
        line = rpc.model_dump_json(by_alias=True, exclude_none=True).encode("utf-8") + b"\n"
        if len(line) > MAX_FRAME:
            raise _Stop("FRAME_HOLD")
        status, count, _ = self.pipe.write_once(line)
        if status is not self.codes.WRITTEN or type(count) is not int or count != len(line):
            raise _Stop("WRITE_UNKNOWN")

    async def read(self, slot):
        # No cancellation of a waiter substitutes for native reader completion.
        slot.ticket = await anyio.to_thread.run_sync(self.editor.invoke, TOOL, {})
        slot.done = True

    def submit(self, slot, ident, ticket):
        if (self.active is not slot or not slot.done or slot.used or ticket is None
                or slot.ticket is not ticket or type(ident) is not type(slot.ident) or ident != slot.ident):
            return Outcome.SUPPRESSED
        slot.used = True
        return self.writer.publish(request_id=ident, ticket=ticket)

    def dispatch(self, rpc, sdk_in, group):
        if isinstance(rpc, types.JSONRPCNotification):
            if rpc.method == "notifications/initialized" and self.init_sent and not self.initialized:
                # Do not infer client readiness merely from sending InitializeResult.
                self.initialized = True
                sdk_in.send_nowait(SessionMessage(types.JSONRPCMessage(rpc)))
            return
        if not isinstance(rpc, types.JSONRPCRequest) or type(rpc.id) not in (int, str):
            raise _Stop("REQUEST_HOLD")
        if len(self.seen) >= MAX_IDS or rpc.id in self.seen:
            raise _Stop("REQUEST_ID_HOLD")
        self.seen.add(rpc.id)
        method, ident = rpc.method, rpc.id
        if method == "initialize":
            if self.init_id is not None:
                raise _Stop("HANDSHAKE_HOLD")
            types.InitializeRequest.model_validate(rpc.model_dump())
            self.init_id = ident
        elif method != "ping" and not self.initialized:
            raise _Stop("HANDSHAKE_HOLD")
        if method in ("initialize", "ping", "tools/list"):
            if method == "tools/list" and not self.list_seen:
                self.known_ready = self.local.poll_phase() == READY
                self.list_seen = True
                self.first_list_id = ident
            sdk_in.send_nowait(SessionMessage(types.JSONRPCMessage(rpc)))
        elif method == "tools/call":
            try:
                params = types.CallToolRequest.model_validate(rpc.model_dump()).params
            except ValueError:
                self.public_write(_hold(ident))
                return
            if (params.name != TOOL or (params.arguments is not None and params.arguments != {})
                    or self.active is not None or not self.writer.permit_read(ident)):
                if self.closing is None and self.local.poll_phase() != TERMINATED:
                    self.public_write(_hold(ident))
                return
            self.active = _Slot(ident)
            group.start_soon(self.read, self.active)
        else:
            self.public_write(types.JSONRPCError(jsonrpc="2.0", id=ident,
                error=types.ErrorData(code=-32601, message="Method not found")))

    async def loop(self, sdk_in, sdk_out, group, discovery=None):
        try:
            while self.closing is None:
                self.pull(self.active.ident if self.active is not None else None)
                if self.closing is not None:
                    break
                state = self.local.poll_phase()
                if state == TERMINATED:
                    self.close("TERMINATED")
                    break
                active_ready = state == READY
                if self.initialized and self.list_seen and active_ready != self.known_ready:
                    self.public_write(types.JSONRPCNotification(
                        jsonrpc="2.0", method="notifications/tools/list_changed"))
                self.known_ready = active_ready if self.initialized and self.list_seen else False
                while self.inbox and self.closing is None:
                    self.dispatch(self.inbox.popleft(), sdk_in, group)
                if self.closing is not None:
                    break
                while True:
                    try:
                        item = sdk_out.receive_nowait()
                    except anyio.WouldBlock:
                        break
                    public = item.message.root
                    self.public_write(public)
                    if (self.closing is None and isinstance(public, types.JSONRPCResponse)
                            and public.id == self.init_id):
                        self.init_sent = True
                    if (self.closing is None and isinstance(public, types.JSONRPCResponse)
                            and public.id == self.first_list_id
                            and public.result == {"tools": []} and not self.empty_list_delivered):
                        self.empty_list_delivered = True
                        if discovery is not None:
                            discovery.set()
                slot = self.active
                if slot is not None and slot.done:
                    outcome = self.submit(slot, slot.ident, slot.ticket)
                    self.active = None
                    if outcome is not Outcome.WRITTEN:
                        self.close("WRITE_UNKNOWN" if outcome is Outcome.UNKNOWN else "TERMINATED")
                await anyio.sleep(.01)
        except _Stop as exc:
            self.close(exc.args[0])
        except Exception:
            self.close("TRANSPORT_HOLD")
        finally:
            # The caller owns the real guard context. Cancel/join here, then
            # release it only through the base rule's native-reader drain.
            self.editor.eof()


async def serve_owned_pair(pipe, *, native_codes, editor=None, local=None, trusted_async_factory=None):
    """Owner-only framing, plus an optional genuinely asynchronous trusted-local lifecycle."""
    if version("mcp") != "1.30.0":
        raise ValueError("SDK_PIN_HOLD")
    stop_seen, discovery, serving_drained, holding = (anyio.Event() for _ in range(4))
    private_scopes = []
    if trusted_async_factory is not None:
        if editor is not None or local is not None:
            raise ValueError("DUPLICATE_OWNER")

        def observed_control(ident):
            return pump.controls(ident)

        editor, local, lifespan = trusted_async_factory(observed_control, stop_seen)
        if not callable(getattr(lifespan, "registration_claimed", None)):
            raise ValueError("TRUSTED_LOCAL_PHASE_REQUIRED")
    else:
        lifespan = None
    pump = _Pump(pipe, native_codes, editor, local)
    sdk = Server("distillflow-local-read", version="1")

    @sdk.list_tools()
    async def list_tools():
        return [types.Tool(**tool) for tool in editor.list_tools()]

    async def trusted_local():
        with anyio.CancelScope() as scope:
            private_scopes.append(scope)
            await discovery.wait()
            if stop_seen.is_set():
                return
            context = lifespan()
            if not (hasattr(context, "__aenter__") and hasattr(context, "__aexit__")):
                raise ValueError("ASYNC_LOCAL_REQUIRED")
            # Enter and exit in the same owner task, not a UI worker. After
            # READY this context remains held through native reader drain.
            async with context as ready:
                if ready:
                    holding.set()
                    with anyio.CancelScope(shield=True):
                        await serving_drained.wait()

    options = sdk.create_initialization_options(notification_options=NotificationOptions(tools_changed=True))
    to_sdk, sdk_input = anyio.create_memory_object_stream(MAX_QUEUE)
    sdk_output, from_sdk = anyio.create_memory_object_stream(MAX_QUEUE)
    async with anyio.create_task_group() as lifecycle_group:
        if lifespan is not None:
            lifecycle_group.start_soon(trusted_local)
        try:
            async with to_sdk, from_sdk, anyio.create_task_group() as transports:
                transports.start_soon(sdk.run, sdk_input, sdk_output, options)
                try:
                    await pump.loop(to_sdk, from_sdk, transports, discovery)
                finally:
                    stop_seen.set()
                    if (private_scopes and not holding.is_set() and lifespan is not None
                            and not lifespan.registration_claimed()):
                        private_scopes[0].cancel()
                    transports.cancel_scope.cancel()
        finally:
            stop_seen.set()
            # If the UI never started, release its discovery waiter so it
            # observes STOP. Holders release only now, after reader join.
            discovery.set()
            serving_drained.set()
    return pump.closing
