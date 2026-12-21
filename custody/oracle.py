"""Pure checks extracted from f8eb9afc tools/local_observation_131.py."""
import hashlib
import json
import re

BOUND = 32768
REF = "refs/heads/work/w11-streaming-occurrence-capture-witness-133"
TOOL = "local_confirmed_intent_preview"


def need(value):
    if not value:
        raise ValueError("DF131_PROTOCOL")


def digest(body):
    return hashlib.sha256(body).hexdigest()


def hexd(text, width):
    return type(text) is str and bool(re.fullmatch("[0-9a-f]{%d}" % width,text))


def raw(path):
    with path.open("rb") as f:
        body = f.read(BOUND+1)
    need(0 < len(body) <= BOUND)
    return body


def row(path):
    doc=json.loads(raw(path))
    need(type(doc) is dict)
    return doc


def frames(body):
    need(body.endswith(b"\n"))
    messages = tuple(json.loads(line) for line in body.splitlines())
    need(len(messages)<=12 and all(type(x) is dict and x.get("jsonrpc")=="2.0" for x in messages))
    return messages


def expected_fixture_digest(binding):
    """Independent fixed 120 fixture oracle; the current binding is supplied, not inferred."""
    need(hexd(binding,64))
    expected = {"schema":"DF-LOCAL-CONTINUATION-INTENT-PREVIEW/1","status":"LOCAL_PREVIEW_ONLY",
                "current":"REVISION","binding_sha256":binding,"draft_status":"UNSENT",
                "local_verdict":"LOCAL_CANDIDATE_MATCHED","origin":"UNVERIFIED",
                "verification_scope":"BOUNDED_LOCAL_INTEGER_CASES","task_completion":"UNKNOWN",
                "intent":[{"role":"goal","text":"Refile café envelopes in shelf 108."},
                          {"role":"confirmed","text":"Retain folder 15."},
                          {"role":"confirmed","text":"Keep the original order."}]}
    return digest(json.dumps(expected,ensure_ascii=False,allow_nan=False,sort_keys=True,
                             separators=(",",":")).encode("utf-8")+b"\n")


def check_observed_pair(request,response,reserve,expected_binding):
    calls=[m for m in frames(request) if m.get("method")=="tools/call"]
    need(len(calls)==1 and type(calls[0].get("id")) is int and calls[0].get("params")=={
        "name":TOOL,"arguments":{"selector":reserve["selector"],"binding":reserve["binding"]}})
    replies=[m for m in frames(response) if m.get("id")==calls[0]["id"]]
    need(len(replies)==1 and "error" not in replies[0])
    result=replies[0]["result"]
    content=result["content"]
    need(not result.get("isError") and len(content)==1 and content[0]["type"]=="text"
         and digest(content[0]["text"].encode("utf-8"))==reserve["expected_body_sha256"])
    reported=json.loads(content[0]["text"])
    need(reported["binding_sha256"]==expected_binding and reported["status"]=="LOCAL_PREVIEW_ONLY"
         and reported["origin"]=="UNVERIFIED" and reported["task_completion"]=="UNKNOWN")
