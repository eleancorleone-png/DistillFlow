"""CI-only chassis for the pinned 133 pure occurrence checker, not a model."""
import importlib.util
import json
import os
from pathlib import Path
import socket
import struct
import sys

def require(condition):
    if not condition:
        raise ValueError("synthetic discriminator refused")

def encode(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode() + b"\n"

def peer_uid(conn):
    return struct.unpack("3i", conn.getsockopt(socket.SOL_SOCKET,
                                              socket.SO_PEERCRED, 12))[1]

def one(stream):
    data = stream.readline(4097)
    require(data.endswith(b"\n") and len(data) <= 4096 and stream.read(1) == b"")
    return data

def save(path, data):
    with path.open("xb") as out:
        out.write(data)
        out.flush()
        os.fsync(out.fileno())

def run(mode, corefile, area, own, group, producer, observer, reader, selector, binding, occurrence):
    require(sys.platform == "linux" and os.getuid() == os.geteuid() == own > 0
            and os.getgid() == os.getegid() == group > 0 and not os.getgroups()
            and len({producer, observer, reader}) == 3)
    statuses = dict(line.split(":", 1) for line in Path("/proc/self/status").read_text().splitlines()
                    if ":" in line)
    require(not int(statuses["CapEff"], 16) and statuses["NoNewPrivs"].strip() == "1")
    spec = importlib.util.spec_from_file_location("fixed_133_checker", corefile)
    core = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(core)
    area = Path(area)
    sock = str(area / "wire" / "ipc")
    original = area / "seal"
    call = {"jsonrpc":"2.0","id":1,"method":"tools/call",
            "params":{"name":core.TOOL,"arguments":{"selector":selector,"binding":binding}}}
    fixture = {"schema":"DF-LOCAL-CONTINUATION-INTENT-PREVIEW/1","status":"LOCAL_PREVIEW_ONLY",
               "current":"REVISION","binding_sha256":binding,"draft_status":"UNSENT",
               "local_verdict":"LOCAL_CANDIDATE_MATCHED","origin":"UNVERIFIED",
               "verification_scope":"BOUNDED_LOCAL_INTEGER_CASES","task_completion":"UNKNOWN",
               "intent":[{"role":"goal","text":"Refile café envelopes in shelf 108."},
                         {"role":"confirmed","text":"Retain folder 15."},
                         {"role":"confirmed","text":"Keep the original order."}]}
    reserve = dict(selector=selector,binding=binding,
                   expected_body_sha256=core.expected_fixture_digest(binding))
    if mode == "observe":
        require(own == observer)
        os.umask(0o027)
        with socket.socket(socket.AF_UNIX) as listener:
            listener.settimeout(8)
            listener.bind(sock)
            os.chmod(sock, 0o660)
            listener.listen(1)
            (area / "wire" / "ready").touch(exist_ok=False)
            with listener.accept()[0] as conn:
                conn.settimeout(8)
                require(peer_uid(conn) == producer)
                request = one(conn.makefile("rb"))
                require(request == encode(call))
                save(original / "request.bin", request)
                response = encode({"jsonrpc":"2.0","id":1,"result":{"content":[
                    {"type":"text","text":encode(fixture).decode()}]}})
                save(original / "response.bin", response)
                save(original / "seal.json", encode(dict(
                    occurrence=occurrence,binding=binding,producer=producer,observer=observer,
                    request_sha256=core.digest(request),response_sha256=core.digest(response))))
                # No clean acknowledgement until exact fixture bytes are retained.
                conn.sendall(response)
    elif mode == "produce":
        require(own == producer)
        with socket.socket(socket.AF_UNIX) as conn:
            conn.settimeout(8)
            conn.connect(sock)
            require(peer_uid(conn) == observer)
            conn.sendall(encode(call))
            conn.shutdown(socket.SHUT_WR)
            one(conn.makefile("rb"))
    elif mode == "deny":
        require(own == producer)
        for path in (original, original.parent, original / "request.bin",
                     original / "response.bin", original / "seal.json"):
            require(not os.access(path, os.W_OK, effective_ids=True))
        # A writable handle would falsify the fixture; do not truncate or change data.
        for name in ("request.bin", "response.bin", "seal.json"):
            try:
                fd = os.open(original / name, os.O_WRONLY | os.O_NOFOLLOW)
            except PermissionError:
                continue
            os.close(fd)
            require(False)
    elif mode == "read":
        require(own == reader)
        for path in (original, original.parent, original / "request.bin",
                     original / "response.bin", original / "seal.json"):
            require(not os.access(path, os.W_OK, effective_ids=True))
        request = core.raw(original / "request.bin")
        response = core.raw(original / "response.bin")
        require(core.row(original / "seal.json") == dict(
            occurrence=occurrence,binding=binding,producer=producer,observer=observer,
            request_sha256=core.digest(request),response_sha256=core.digest(response)))
        require(request == encode(call))
        core.check_observed_pair(request,response,reserve,binding)
        print("PASS_SYNTHETIC_LINUX_SAME_ADMIN_DOMAIN_ONLY")
    else:
        require(False)

if __name__ == "__main__":
    try:
        mode, corefile, area, own, group, producer, observer, reader, selector, binding, occurrence = sys.argv[1:]
        run(mode, corefile, area, int(own), int(group), int(producer), int(observer), int(reader), selector, binding, occurrence)
    except Exception:
        print("HOLD_SYNTHETIC_DISCRIMINATOR", file=sys.stderr)
        sys.exit(2)
