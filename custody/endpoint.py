"""Synthetic stdio participants adapted from e8d0871f occurrence.py."""
import json
import sys
import oracle as core


def require(condition):
    if not condition:
        raise ValueError("synthetic discriminator refused")

def encode(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode() + b"\n"

def main(mode, selector, binding):
    call = {"jsonrpc":"2.0","id":1,"method":"tools/call",
            "params":{"name":core.TOOL,"arguments":{"selector":selector,"binding":binding}}}
    fixture = {"schema":"DF-LOCAL-CONTINUATION-INTENT-PREVIEW/1","status":"LOCAL_PREVIEW_ONLY",
               "current":"REVISION","binding_sha256":binding,"draft_status":"UNSENT",
               "local_verdict":"LOCAL_CANDIDATE_MATCHED","origin":"UNVERIFIED",
               "verification_scope":"BOUNDED_LOCAL_INTEGER_CASES","task_completion":"UNKNOWN",
               "intent":[{"role":"goal","text":"Refile café envelopes in shelf 108."},
                         {"role":"confirmed","text":"Retain folder 15."},
                         {"role":"confirmed","text":"Keep the original order."}]}
    if mode == "sender":
        sys.stdout.buffer.write(encode(call))
    elif mode == "responder":
        require(sys.stdin.buffer.read(4097) == encode(call))
        sys.stdout.buffer.write(encode({"jsonrpc":"2.0","id":1,"result":{"content":[
            {"type":"text","text":encode(fixture).decode()}]}}))
    else:
        raise ValueError()


if __name__ == "__main__":
    main(*sys.argv[1:])
