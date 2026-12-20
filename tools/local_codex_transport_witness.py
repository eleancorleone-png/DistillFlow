"""Review-only native Codex transport candidate for the 129 synthetic fixture.

No CLI, workflow, or product entry point. The stock fixture never invokes this.
An independently reviewed runner must wire the containment and ordinary-user seam.
"""
import hashlib
import json
import os
from pathlib import Path
import queue
import re
import subprocess
import tempfile
import threading
import time

EXE_SHA = "a6820f2e507da17ca63f7d27b0ab1dae8481895f99f8f3192924c6c0fddd2213"
SERVER = "distillflow_witness"
TOOL = "local_confirmed_intent_preview"


def require(ok, code):
    if not ok:
        raise ValueError(code)


def exercise(binary, private_stage, command, argv, selection_env,
             selector, current, stale, expected, cwd):
    # Deliberately immutable HOLD for this snapshot. An environment variable,
    # arbitrary callback, or user's claim cannot assert effective containment.
    # Replace only with actual verified runner setup in a subsequent review.
    raise RuntimeError("HOLD_NATIVE_CODEX_EFFECTIVE_NETWORK_FENCE_UNVERIFIED")


def _native_session(binary, private_stage, command, argv, selection_env,
                    selector, current, stale, expected, cwd):
    """Dormant implementation; reachable only from explicit external callers."""
    binary = Path(binary).resolve(strict=True)
    require(os.name == "nt" and os.environ.get("GITHUB_ACTIONS") == "true"
            and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
            and os.environ.get("GITHUB_REPOSITORY") == "eleancorleone-png/DistillFlow",
            "CODEX_HOSTED_WINDOWS_ONLY")
    with binary.open("rb") as src:
        require(hashlib.file_digest(src, "sha256").hexdigest() == EXE_SHA,
                "CODEX_BINARY_PIN")
    require(set(selection_env) == {"DF_LOCAL_SELECTION_SHA256"}
            and re.fullmatch("[0-9a-f]{64}", selection_env["DF_LOCAL_SELECTION_SHA256"])
            and current != stale, "CODEX_SELECTION_SCOPE")
    keys = ("SystemRoot", "WINDIR", "SystemDrive", "USERPROFILE",
            "LOCALAPPDATA", "APPDATA", "TEMP", "TMP")
    env = {key: os.environ[key] for key in keys if key in os.environ}
    with tempfile.TemporaryDirectory(prefix="codex-host-", dir=private_stage) as tmp:
        home = Path(tmp)
        env["CODEX_HOME"] = str(home)
        # Registration is explicitly scoped to a disposable empty home.
        registration = subprocess.run(
            [str(binary), "mcp", "add", SERVER, "--env",
             "DF_LOCAL_SELECTION_SHA256=" + selection_env["DF_LOCAL_SELECTION_SHA256"],
             "--", command, *argv],
            env=env, cwd=home, stdin=subprocess.DEVNULL,
            capture_output=True, timeout=15, shell=False)
        require(registration.returncode == 0, "CODEX_REGISTER")
        with tempfile.TemporaryFile() as err:
            proc = subprocess.Popen(
                [str(binary), "app-server", "--listen", "stdio://"],
                cwd=home, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=err, shell=False)
            responses = queue.Queue(maxsize=64)
            deadline = time.monotonic() + 30
            methods = []

            def receive():
                try:
                    for line in iter(lambda: proc.stdout.readline(65537), b""):
                        responses.put(line, timeout=1)
                    responses.put(None, timeout=1)
                except (OSError, ValueError, queue.Full):
                    pass

            reader = threading.Thread(target=receive, daemon=True)
            reader.start()

            def frame(raw):
                require(raw is not None and len(raw) <= 65536, "CODEX_RPC_STREAM")
                reply = json.loads(raw)
                require(type(reply) is dict, "CODEX_RPC_SHAPE")
                if "method" in reply:
                    require("id" not in reply and isinstance(reply["method"], str),
                            "CODEX_UNEXPECTED_SERVER_REQUEST")
                    require(not reply["method"].startswith(("turn/", "item/")),
                            "CODEX_UNEXPECTED_MODEL_EVENT")
                return reply

            def rpc(method, params=None, *, notify=False):
                methods.append(method)
                ident = len(methods)
                row = {"method": method}
                if params is not None:
                    row["params"] = params
                if not notify:
                    row["id"] = ident
                proc.stdin.write((json.dumps(row) + "\n").encode("utf-8"))
                proc.stdin.flush()
                if notify:
                    return None
                while True:
                    wait = deadline - time.monotonic()
                    require(wait > 0, "CODEX_RPC_TIMEOUT")
                    try:
                        reply = frame(responses.get(timeout=wait))
                    except queue.Empty:
                        raise ValueError("CODEX_RPC_TIMEOUT") from None
                    if "method" not in reply:
                        require(reply.get("id") == ident and "error" not in reply
                                and type(reply.get("result")) is dict, "CODEX_RPC_RESULT")
                        return reply["result"]

            try:
                rpc("initialize", {
                    "clientInfo": {"name": "distillflow-transport-witness",
                                   "version": "1.0"},
                    "capabilities": {"experimentalApi": True}})
                rpc("initialized", notify=True)
                started = rpc("thread/start", {"cwd": str(cwd), "ephemeral": True})
                tid = started["thread"]["id"]
                require(isinstance(tid, str) and bool(tid), "CODEX_EPHEMERAL_THREAD")
                inventory = rpc("mcpServerStatus/list", {
                    "threadId": tid, "serverName": SERVER,
                    "detail": "toolsAndAuthOnly"})["data"]
                require(len(inventory) == 1 and inventory[0].get("name") == SERVER
                        and inventory[0].get("serverCapabilities") is not None
                        and set(inventory[0].get("tools", {})) == {TOOL},
                        "CODEX_NATIVE_CATALOG")
                for version, body, failure in (
                        (stale, "LOCAL_PREVIEW_HOLD", True),
                        (current, expected.decode("utf-8"), False)):
                    result = rpc("mcpServer/tool/call", {
                        "threadId": tid, "server": SERVER, "tool": TOOL,
                        "arguments": {"selector": selector, "binding": version}})
                    require(result.get("isError", False) is failure
                            and result.get("structuredContent") is None
                            and result.get("content") == [{"type": "text", "text": body}],
                            "CODEX_NATIVE_TOOL_RESULT")
                # EOF is the stdio server termination boundary; any unexpected
                # request or turn event queued at shutdown still invalidates it.
                proc.stdin.close()
                require(proc.wait(timeout=4) == 0, "CODEX_CLEAN_EXIT")
                eof = False
                close_deadline = time.monotonic() + 2
                while not eof:
                    try:
                        raw = responses.get(timeout=max(0, close_deadline - time.monotonic()))
                    except queue.Empty:
                        raise ValueError("CODEX_EOF_NOT_OBSERVED") from None
                    eof = raw is None
                    if not eof:
                        require("method" in frame(raw), "CODEX_TRAILING_RESPONSE")
                return {"status": "PASS_BOUNDED_NATIVE_CODEX_STDIO",
                        "codex_version_pinned": "0.179.0",
                        "codex_binary_sha256": EXE_SHA,
                        "rpc_methods": methods,
                        "preview_sha256": hashlib.sha256(expected).hexdigest(),
                        "stale_result": "LOCAL_PREVIEW_HOLD",
                        "clean_eof": True, "model_turn_started": False}
            finally:
                if not proc.stdin.closed:
                    proc.stdin.close()
                if proc.poll() is None:
                    proc.kill()
                    proc.wait(timeout=3)
                proc.stdout.close()
                reader.join(timeout=2)
