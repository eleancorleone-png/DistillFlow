"""Test-only observer/readback and ordinary SDK client for 131."""
import argparse
import asyncio
import ctypes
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
import time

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
    spec=importlib.util.spec_from_file_location("_df133_protocol",sdk.parent/"local_preview_mcp_protocol.py")
    core=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(core)
    core.install_sdk_import_path(sdk)
    logging.disable(logging.CRITICAL)
    import anyio
    import msvcrt
    from mcp import ClientSession, types
    from mcp.shared.message import SessionMessage
    # Framing/validation/session remain official SDK. Poll the inherited Windows
    # pipe before reading so its reader task always has a cooperative cancel point.
    k32=ctypes.WinDLL("kernel32",use_last_error=True)
    peek=k32.PeekNamedPipe
    peek.argtypes=[wintypes.HANDLE,wintypes.LPVOID,wintypes.DWORD,
                   ctypes.POINTER(wintypes.DWORD),ctypes.POINTER(wintypes.DWORD),
                   ctypes.POINTER(wintypes.DWORD)]
    stdin=sys.stdin.fileno()
    handle=msvcrt.get_osfhandle(stdin)
    receive_sender, receive=anyio.create_memory_object_stream(0)
    send, send_receiver=anyio.create_memory_object_stream(0)

    async def reader():
        pending=bytearray()
        total=0
        async with receive_sender:
            while True:
                available=wintypes.DWORD()
                if not peek(handle,None,0,None,ctypes.byref(available),None):
                    need(ctypes.get_last_error() in (109,232) and not pending)
                    break
                if available.value==0:
                    await anyio.sleep(0.01)
                    continue
                part=os.read(stdin,min(4096,available.value))
                need(part)
                total+=len(part)
                need(total<=BOUND)
                pending.extend(part)
                while b"\n" in pending:
                    line, _, residue=bytes(pending).partition(b"\n")
                    pending=bytearray(residue)
                    parsed=types.JSONRPCMessage.model_validate_json(line)
                    await receive_sender.send(SessionMessage(parsed))

    async def writer():
        total=0
        async with send_receiver:
            async for message in send_receiver:
                raw=(message.message.model_dump_json(by_alias=True,exclude_none=True)+"\n").encode("utf-8")
                total+=len(raw)
                need(total<=BOUND and sys.stdout.buffer.write(raw)==len(raw))
                sys.stdout.buffer.flush()

    with anyio.fail_after(20):
        async with anyio.create_task_group() as workers:
            workers.start_soon(reader)
            workers.start_soon(writer)
            try:
                async with ClientSession(receive,send) as session:
                    await session.initialize()
                    listed=(await session.list_tools()).tools
                    need(len(listed)==1 and listed[0].name==TOOL)
                    got=await session.call_tool(TOOL,arguments={"selector":selector,"binding":binding})
                    need(not got.isError and len(got.content)==1 and isinstance(got.content[0],types.TextContent)
                         and digest(got.content[0].text.encode("utf-8"))==expected)
            finally:
                workers.cancel_scope.cancel()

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
    need(seal.keys()=={"occurrence","reserve_sha256","request_sha256","response_sha256","terminal"}
         and seal["terminal"] in ("CLEAN","UNKNOWN")
         and seal["occurrence"]==reserve["occurrence"]
         and seal["reserve_sha256"]==digest(raw(directory/"reserve.json")))
    request,response=raw(directory/"request.bin"),raw(directory/"response.bin")
    need(digest(request)==seal["request_sha256"] and digest(response)==seal["response_sha256"])
    try:
        check_observed_pair(request,response,reserve,expected_binding)
    except (ValueError,KeyError,TypeError):
        if seal["terminal"]=="UNKNOWN":
            return "UNKNOWN_PARTIAL_OR_INCONSISTENT_CAPTURE"
        raise
    if seal["terminal"]=="UNKNOWN":
        return "RETAINED_COMPLETE_TERMINAL_UNKNOWN"

    return "MATCH_SYNTHETIC_OBSERVED_OCCURRENCE"


def main():
    try:
        need(os.name=="nt" and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
             and os.environ.get("GITHUB_ACTIONS")=="true" and os.environ.get("RUNNER_ENVIRONMENT")=="github-hosted"
             and os.environ.get("GITHUB_REPOSITORY")=="eleancorleone-png/DistillFlow"
             and os.environ.get("GITHUB_EVENT_NAME")=="push" and os.environ.get("GITHUB_REF")==REF)
        mode,*args=sys.argv[1:]
        if mode=="client":
            need(len(args)==6 and args[-2] in ("normal","deliberate-nonclean"))
            verify_effective_sid()
            barrier=Path(args[-1])
            need(barrier.is_absolute() and barrier.parent==Path(args[0]).parent
                 and barrier.name in ("release-1","release-2"))
            asyncio.run(sdk_client(Path(args[0]),*args[1:4]))
            # Terminal reply was consumed, but no endpoint can finish yet.
            # Observer releases this barrier only after an independent real
            # read of its own flushed file originals while both peers live.
            end=time.monotonic()+28
            while not barrier.is_file():
                need(time.monotonic()<end)
                time.sleep(0.03)
            if args[-2]=="deliberate-nonclean":
                # Explicitly shut only the transport descriptor, then stay alive
                # in a separate synthetic terminal-stall control.
                fd=sys.stdout.fileno()
                sys.stdout.flush()
                sys.stdout.close()
                os.close(fd)
                time.sleep(35)
                return 7
        elif mode=="oracle":
            need(len(args)==2)
            verify_effective_sid(args[1],ordinary=False)
            print(expected_fixture_digest(args[0]))
        elif mode=="inflight":
            need(len(args)==3)
            directory=Path(args[0])
            verify_effective_sid(args[2],ordinary=False)
            reserve=row(directory/"reserve.json")
            need(reserve["observer_sid"]==args[2] and reserve["binding"]==args[1]
                 and reserve["expected_body_sha256"]==expected_fixture_digest(args[1]))
            check_observed_pair(raw(directory/"request.bin"),raw(directory/"response.bin"),reserve,args[1])
            print("IN_FLIGHT_PERSISTED_PAIR_MATCH")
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
