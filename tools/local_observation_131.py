"""Test-only observer/readback and ordinary SDK client for 131."""
import argparse
import asyncio
import ctypes
import errno
from ctypes import wintypes
import hashlib
import importlib.util
import json
import logging
import os
from pathlib import Path
import re
import secrets
import sys

BOUND = 32768
REF = "refs/heads/work/w11-local-occurrence-observation-witness-131"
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


def verify_effective_sid(expected=None, *, ordinary=True):
    """Check actual process token, not USERNAME or selected process metadata."""
    if expected is None:
        expected=os.environ.get("DF131_EXPECTED_NATIVE_SID","")
    need(type(expected) is str and re.fullmatch(r"S-1-(?:[0-9]+-){1,14}[0-9]+",expected))
    k32=ctypes.WinDLL("kernel32",use_last_error=True)
    sec=ctypes.WinDLL("advapi32",use_last_error=True)
    k32.GetCurrentProcess.restype=wintypes.HANDLE
    k32.CloseHandle.argtypes=[wintypes.HANDLE]
    k32.LocalFree.argtypes=[wintypes.LPVOID]
    k32.LocalFree.restype=wintypes.LPVOID
    sec.OpenProcessToken.argtypes=[wintypes.HANDLE,wintypes.DWORD,ctypes.POINTER(wintypes.HANDLE)]
    sec.GetTokenInformation.argtypes=[wintypes.HANDLE,ctypes.c_int,wintypes.LPVOID,
                                      wintypes.DWORD,ctypes.POINTER(wintypes.DWORD)]
    sec.ConvertSidToStringSidW.argtypes=[wintypes.LPVOID,ctypes.POINTER(wintypes.LPWSTR)]
    token,size=wintypes.HANDLE(),wintypes.DWORD()
    need((not ordinary or ctypes.windll.shell32.IsUserAnAdmin()==0) and
         sec.OpenProcessToken(k32.GetCurrentProcess(),8,ctypes.byref(token)))
    try:
        sec.GetTokenInformation(token,1,None,0,ctypes.byref(size))
        need(0 < size.value <= 4096)
        buf=ctypes.create_string_buffer(size.value)
        need(sec.GetTokenInformation(token,1,buf,size.value,ctypes.byref(size)))
        sid=ctypes.cast(buf,ctypes.POINTER(wintypes.LPVOID))[0]
        value=wintypes.LPWSTR()
        need(sec.ConvertSidToStringSidW(sid,ctypes.byref(value)))
        try:
            need(value.value==expected)
        finally:
            k32.LocalFree(ctypes.cast(value,wintypes.LPVOID))
    finally:
        k32.CloseHandle(token)


def verify_access_denials(root):
    """No-effect rights inquiries from the same ordinary fixture token."""
    k32=ctypes.WinDLL("kernel32",use_last_error=True)
    create=k32.CreateFileW
    create.argtypes=[wintypes.LPCWSTR,wintypes.DWORD,wintypes.DWORD,wintypes.LPVOID,
                     wintypes.DWORD,wintypes.DWORD,wintypes.HANDLE]
    create.restype=wintypes.HANDLE
    close=k32.CloseHandle
    close.argtypes=[wintypes.HANDLE]
    invalid=ctypes.c_void_p(-1).value
    # Observe read/write-open on the file, and mutating rights on both objects.
    # OPEN_EXISTING: no writes, no deletion, no creation even if access were granted.
    for target, rights in ((root/"probe.bin",(0x80000000,0x40000000,0x10000,0x40000)),
                           (root,(0x2,0x4,0x40,0x10000,0x40000)),
                           (root.parent,(0x2,0x4,0x40,0x10000,0x40000))):
        for access in rights:
            handle=create(str(target),access,7,None,3,0x02000000,None)
            if handle != invalid:
                close(handle)
                raise ValueError("DF131_UNEXPECTED_RIGHT")
            if ctypes.get_last_error()!=5:
                raise ValueError("DF131_DENIAL_NOT_PROVEN")


async def sdk_client(sdk, selector, binding, expected):
    need(hexd(selector,32) and hexd(binding,64) and hexd(expected,64))
    spec=importlib.util.spec_from_file_location("_df131_protocol",sdk.parent/"local_preview_mcp_protocol.py")
    core=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(core)
    core.install_sdk_import_path(sdk)
    logging.disable(logging.CRITICAL)
    from mcp import ClientSession, types
    from mcp.server.stdio import stdio_server
    # The official stream adapter decodes generic MCP messages; swapping
    # client/server process roles does not change its wire format.
    async with asyncio.timeout(30):
        async with stdio_server() as (read,write):
            async with ClientSession(read,write) as session:
                await session.initialize()
                listed=(await session.list_tools()).tools
                need(len(listed)==1 and listed[0].name==TOOL)
                got=await session.call_tool(TOOL, arguments={"selector":selector,"binding":binding})
                need(not got.isError and len(got.content)==1 and isinstance(got.content[0],types.TextContent)
                     and digest(got.content[0].text.encode("utf-8"))==expected)
            # The official adapter intentionally keeps the OS stdio handles
            # open and joins its reader/writer tasks. The terminal reply above
            # proves our last request was flushed. End the outgoing memory
            # stream and signal EOF out of band while its reader remains live.
            fd = sys.stdout.fileno()
            await write.aclose()
            sys.stdout.flush()
            sys.stdout.close()
            # CPython wraps inherited stdio with closefd=False. Close the CRT
            # descriptor itself, not just the Python wrapper, to give the
            # independent observer real pipe EOF on Windows.
            try:
                os.close(fd)
            except OSError as exc:
                if exc.errno != errno.EBADF:
                    raise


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


def verify_occurrence(directory, expected_occurrence, expected_binding):
    """Observer-side stdlib-only offline readback; exact bytes and occurrence."""
    reserve=row(directory/"reserve.json")
    need(reserve.keys()=={"occurrence","binding","selector","expected_body_sha256","candidate_sid","observer_sid"}
         and hexd(reserve["occurrence"],32) and hexd(reserve["selector"],32)
         and hexd(reserve["binding"],64) and hexd(reserve["expected_body_sha256"],64)
         and reserve["binding"]==expected_binding and reserve["occurrence"]==expected_occurrence
         and all(type(reserve[k]) is str and re.fullmatch(r"S-1-(?:[0-9]+-){1,14}[0-9]+",reserve[k])
                 for k in ("candidate_sid","observer_sid")) and reserve["candidate_sid"]!=reserve["observer_sid"])
    need(reserve["expected_body_sha256"]==expected_fixture_digest(expected_binding))
    if any(not (directory/n).is_file() for n in ("request.bin","response.bin","sealed.json")):
        return "UNKNOWN_MISSING_CAPTURE"
    seal=row(directory/"sealed.json")
    need(seal.keys()=={"occurrence","reserve_sha256","request_sha256","response_sha256"}
         and seal["occurrence"]==reserve["occurrence"]
         and seal["reserve_sha256"]==digest(raw(directory/"reserve.json")))
    request,response=raw(directory/"request.bin"),raw(directory/"response.bin")
    need(digest(request)==seal["request_sha256"] and digest(response)==seal["response_sha256"])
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
    return "MATCH_SYNTHETIC_OBSERVED_OCCURRENCE"


def main():
    try:
        need(os.name=="nt" and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
             and os.environ.get("GITHUB_ACTIONS")=="true" and os.environ.get("RUNNER_ENVIRONMENT")=="github-hosted"
             and os.environ.get("GITHUB_REPOSITORY")=="eleancorleone-png/DistillFlow"
             and os.environ.get("GITHUB_EVENT_NAME")=="push" and os.environ.get("GITHUB_REF")==REF)
        mode,*args=sys.argv[1:]
        if mode=="client":
            need(len(args)==4 and ctypes.windll.shell32.IsUserAnAdmin()==0)
            verify_effective_sid()
            asyncio.run(sdk_client(Path(args[0]),*args[1:]))
        elif mode=="oracle":
            need(len(args)==2)
            verify_effective_sid(args[1],ordinary=False)
            print(expected_fixture_digest(args[0]))
        elif mode=="verify":
            need(len(args)==4)
            verify_effective_sid(args[3],ordinary=False)
            need(row(Path(args[0])/"reserve.json")["observer_sid"]==args[3])
            print(verify_occurrence(Path(args[0]),args[1],args[2]))
        else:
            need(False)
    except Exception:
        return 2
    return 0


if __name__=="__main__":
    raise SystemExit(main())
