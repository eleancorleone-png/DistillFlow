"""Synthetic raw terminal witness for one pinned VS Code child, not product MCP."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat
import sys
from time import monotonic, sleep
from types import ModuleType

PROTO = "2025-11-25"  # Fixed VS Code 1.151.1 MCP.LATEST_PROTOCOL_VERSION.
BRANCH = "refs/heads/work/w09-editor-winpipe-raw-eof"
PIPE_PIN = (6440, "8204fd3a61731d407c0f5f293486827584850a875c1e4fe782b2626de5f16043")
TERMINALS = {38: "HANDLE_EOF", 109: "BROKEN_PIPE", 233: "PIPE_NOT_CONNECTED"}
MAX_LINE, MAX_WIRE, MAX_MESSAGES = 8192, 16384, 12


def wire(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii") + b"\n"


def strict_object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("WIRE_DUPLICATE_FIELD")
    return result


class TerminalHold(Exception):
    pass


def _write_once(pipe, codes, request_id, result):
    status, _count, _error = pipe.write_once(wire(dict(jsonrpc="2.0", id=request_id, result=result)))
    if status is not codes.WRITTEN:
        # Never append a remainder, error response, or retry to a tainted stream.
        raise TerminalHold("PUBLIC_WRITE_HOLD")


def run_probe(pipe, codes, receipt, *, now=monotonic, wait=sleep):
    """Sole wire owner. Respond only to fixed public discovery; no grant or reader."""
    deadline = now() + 12
    init = initialized = listed = ready = False
    total = messages = 0
    seen_ids = set()
    tail = b""
    while now() < deadline:
        status, body, error = pipe.read_some()
        if status is codes.EMPTY:
            # A 232/no-data observation *after* writing the empty list must
            # precede the editor's stop; EOF is proved independently.
            if listed and not ready and not tail:
                receipt("raw-ready.json", dict(empty_tools=True, post_list_empty_read=True))
                deadline = now() + 7  # less than VS Code's 10s forced-stop grace
                ready = True
            wait(.02)
            continue
        if status is codes.EOF:
            if not (ready and not tail and error in TERMINALS):
                raise TerminalHold("PREMATURE_NATIVE_EOF")
            return dict(terminal="NATIVE_EOF", code=TERMINALS[error],
                        empty_not_eof=True, stdout_after_eof=False)
        if status is not codes.DATA or not body:
            raise TerminalHold("NATIVE_READ_HOLD")
        total += len(body)
        if total > MAX_WIRE:
            raise TerminalHold("WIRE_LIMIT")
        tail += body
        while b"\n" in tail:
            line, tail = tail.split(b"\n", 1)
            messages += 1
            if not line or len(line) > MAX_LINE or messages > MAX_MESSAGES:
                raise TerminalHold("WIRE_LIMIT")
            try:
                item = json.loads(line.decode("utf-8"), object_pairs_hook=strict_object)
            except (ValueError, RecursionError):
                raise TerminalHold("WIRE_SHAPE_HOLD") from None
            if type(item) is not dict or item.get("jsonrpc") != "2.0" or type(item.get("method")) is not str:
                raise TerminalHold("WIRE_SHAPE_HOLD")
            method = item["method"]
            if method == "notifications/initialized":
                if not init or initialized or "id" in item:
                    raise TerminalHold("WIRE_ORDER_HOLD")
                initialized = True
                continue
            ident = item.get("id")
            if type(ident) is not int or not 1 <= ident <= 1000 or ident in seen_ids:
                raise TerminalHold("WIRE_ID_HOLD")
            seen_ids.add(ident)
            if method == "initialize" and not init:
                params = item.get("params")
                if not (type(params) is dict and params.get("protocolVersion") == PROTO):
                    raise TerminalHold("WIRE_VERSION_HOLD")
                value = dict(protocolVersion=PROTO, capabilities=dict(tools=dict(listChanged=False)),
                             serverInfo=dict(name="df-w09-raw-terminal-witness", version="1"))
                init = True
            elif method == "tools/list" and initialized:
                value = dict(tools=[])
            elif method == "ping" and init:
                value = {}
            else:
                raise TerminalHold("WIRE_METHOD_HOLD")
            if now() >= deadline:
                raise TerminalHold("NATIVE_EOF_UNOBSERVED" if ready else "DISCOVERY_TIMEOUT")
            _write_once(pipe, codes, ident, value)
            if method == "tools/list":
                listed = True
        if len(tail) > MAX_LINE:
            raise TerminalHold("WIRE_LIMIT")
    raise TerminalHold("NATIVE_EOF_UNOBSERVED" if ready else "DISCOVERY_TIMEOUT")


def _ordinary_owned_probe_environment():
    script = Path(__file__).absolute()
    caller, stage = script.parent, script.parent.parent
    if not (os.name == "nt" and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
            and len(sys.argv) == 1 and script.name == "installed_read_launcher.py" and Path.cwd() == caller
            and caller.name == "caller" and re.fullmatch(r"df-w09-editor-[a-f0-9]{32}", stage.name)
            and os.environ.get("GITHUB_ACTIONS") == "true"
            and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
            and os.environ.get("GITHUB_REPOSITORY") == "eleancorleone-png/DistillFlow"
            and os.environ.get("GITHUB_REF") == BRANCH and os.environ.get("GITHUB_RUN_ATTEMPT") == "1"
            and stage.resolve(strict=True) == stage and caller.resolve(strict=True) == caller):
        raise TerminalHold("ENV_HOLD")
    for directory in (stage, caller):
        st = directory.lstat()
        if not stat.S_ISDIR(st.st_mode) or st.st_file_attributes & 0x400:
            raise TerminalHold("ENV_HOLD")
    return caller


def _load_owned_modes(path):
    st = path.lstat()
    if (not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or st.st_size != PIPE_PIN[0]
            or st.st_file_attributes & 0x400 or path.resolve(strict=True) != path):
        raise TerminalHold("MODE_PIN_HOLD")
    with path.open("rb") as stream:
        a = os.fstat(stream.fileno())
        raw = stream.read(PIPE_PIN[0] + 1)
        b = os.fstat(stream.fileno())
    d = path.lstat()
    def key(obj):
        return (obj.st_dev, obj.st_ino, obj.st_size, obj.st_mtime_ns, obj.st_ctime_ns, obj.st_nlink)
    if not (key(st) == key(a) == key(b) == key(d) and len(raw) == PIPE_PIN[0]
            and sha256(raw).hexdigest() == PIPE_PIN[1]):
        raise TerminalHold("MODE_PIN_HOLD")
    modes = ModuleType("df_w09_exact_terminal_pipe")
    modes.__file__ = str(path)
    exec(compile(raw, modes.__file__, "exec"), modes.__dict__)
    return modes


def main():
    caller = _ordinary_owned_probe_environment()

    def receipt(leaf, value):
        if leaf not in ("raw-ready.json", "raw-terminal.json", "raw-hold.json"):
            raise TerminalHold("RECEIPT_NAME_HOLD")
        data = wire(value)
        with (caller / leaf).open("xb") as stream:
            if stream.write(data) != len(data):
                raise TerminalHold("RECEIPT_WRITE_HOLD")

    try:
        modes = _load_owned_modes(caller/"windows_inherited_byte_pipe.py")
        with modes.inherited_nowait_client_pair(retire_on_native_eof=True) as pipe:
            observed = run_probe(pipe, modes.Code, receipt)
        receipt("raw-terminal.json", observed)
        return 0
    except TerminalHold as exc:
        receipt("raw-hold.json", dict(reason=exc.args[0]))
        return 75
    except Exception:
        receipt("raw-hold.json", dict(reason="MODE_OR_RECEIPT_HOLD"))
        return 75


if __name__ == "__main__":
    try:
        code = main()
    except Exception:
        code = 73
    if code:
        print("DF_W09_RAW_TERMINAL_HOLD_" + str(code), file=sys.stderr, flush=True)
    sys.exit(code)
