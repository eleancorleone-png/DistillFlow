"""Hosted ordinary Windows witness of the actual delivered offline companion."""
import argparse
import asyncio
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sys
from tempfile import TemporaryFile

if __name__ == "__main__" and sys.flags.isolated:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_installed_local_confirmed_intent_preview_120 as legacy
import check_installed_local_result_registration_140 as fixture


_PHASE = "INPUTS"


def mark(phase):
    global _PHASE
    _PHASE = phase


def digest(raw):
    return sha256(raw).hexdigest()



import subprocess, contextlib, msvcrt
from types import ModuleType
from argparse import Namespace

def load_entry(path, pin):
    raw=path.read_bytes()
    legacy.need(digest(raw)==pin,"ENTRY_PIN")
    module=ModuleType("checked_entry")
    module.__file__=str(path)
    exec(compile(raw,str(path),"exec"),module.__dict__)
    return module

def hosted():
    legacy.need(os.name=="nt" and sys.flags.isolated and sys.flags.no_site
                and sys.dont_write_bytecode and os.environ.get("RUNNER_ENVIRONMENT")=="github-hosted"
                and os.environ.get("GITHUB_ACTIONS")=="true"
                and os.environ.get("GITHUB_REPOSITORY")=="eleancorleone-png/DistillFlow","HOSTED")

def broker():
    hosted()
    legacy.need(os.environ.get("DF_SYNTHETIC_CHILD")=="v3","DRIVER_ONLY")
    # Standalone synthetic driver only. Never copy this callback to a user-facing entry.
    h=int(sys.argv[2])
    os.set_handle_inheritable(h,False)
    with os.fdopen(msvcrt.open_osfhandle(h,os.O_RDONLY|os.O_BINARY),"rb") as f:
        raw=f.read(2049)
    legacy.need(0<len(raw)<=2048,"LIMIT")
    row=json.loads(raw)
    legacy.need(type(row) is list and len(row)==13 and row[0]=="fixture-v3"
                and re.fullmatch("[a-f0-9]{32}",row[1])
                and all(type(x) is str and x and chr(0) not in x for x in row)
                and raw==json.dumps(row,separators=(",",":")).encode(),"FRAME")
    _,_,entry,pin,installer,product,workspace,assets,asset_pin,target,project,identity,version=row
    legacy.need(version in ("ORIGINAL","REVISION"),"VERSION")
    base=Path.cwd().resolve().parent
    revision=version=="REVISION"
    legacy.need(Path.cwd().name=="caller" and
                Path(workspace)==base/"install" and
                Path(project)==base/"projects"/("revised" if revision else "original") and
                Path(target)==base/("revision-host" if revision else "original-host"),"FIXTURE_SCOPE")
    obj=load_entry(Path(entry),pin)
    request=Namespace(installer=Path(installer),product_archive=Path(product),
        product_workspace=Path(workspace),assets=Path(assets),assets_sha256=asset_pin,
        selection=Path(target),selection_sha256=None,action="register-and-prepare",
        confirm_prepare=True,project_directory=Path(project),project_id=identity,current=version)
    def synthetic(line):
        record=json.loads(line)
        token=record.get("confirmation_id")
        legacy.need(re.fullmatch("[a-f0-9]{32}",token) and record==dict(
            status="CONFIRM_LOCAL_RESULT_REGISTRATION",current=version,confirmation_id=token),"PROMPT")
        return ("CONFIRM REGISTER "+token).encode("ascii")
    return obj.private_session(request,synthetic)

async def exchange(proc,stage,seed,stale,expected):
    # SDK ClientSession with explicit framed stdio. SDK stdio_client does not
    # expose the Windows startup handle allowlist needed for the private request.
    import anyio
    from mcp import ClientSession,types
    from mcp.shared.message import SessionMessage
    incoming,source=anyio.create_memory_object_stream(0)
    sink,outgoing=anyio.create_memory_object_stream(0)
    async def read():
        async with incoming:
            while True:
                wire=await asyncio.to_thread(proc.stdout.readline,65537)
                if not wire: return
                legacy.need(len(wire)<=65536 and wire.endswith(b"\n"),"STDIO")
                await incoming.send(SessionMessage(types.JSONRPCMessage.model_validate_json(wire)))
    async def write():
        async with outgoing:
            async for packet in outgoing:
                wire=packet.message.model_dump_json(by_alias=True,exclude_none=True).encode()+b"\n"
                legacy.need(len(wire)<=65536,"OUTPUT")
                proc.stdin.write(wire)
                proc.stdin.flush()
    async with asyncio.timeout(170):
        async with anyio.create_task_group() as group:
            group.start_soon(read)
            group.start_soon(write)
            try:
                async with ClientSession(source,sink,read_timeout_seconds=__import__("datetime").timedelta(seconds=130)) as api:
                    await api.initialize()
                    tools=(await api.list_tools()).tools
                    legacy.need([t.name for t in tools]==["local_confirmed_intent_preview"],"LIST")
                    # Synthetic client reads selector only. Never derive expected pin from this file.
                    selector=json.loads((stage/"selection.json").read_bytes())["selector"]
                    wrong=("1" if selector[0]=="0" else "0")+selector[1:]
                    state=legacy.capture(stage)
                    for key,binding,want in [(selector,seed[1],expected),(selector,stale,None),
                                             (wrong,seed[1],None),(selector,seed[1],expected)]:
                        reply=await api.call_tool(tools[0].name,arguments=dict(selector=key,binding=binding))
                        legacy.need(reply.isError==(want is None) and reply.structuredContent is None
                            and len(reply.content)==1 and isinstance(reply.content[0],types.TextContent)
                            and reply.content[0].text.encode()==(want or b"LOCAL_PREVIEW_HOLD"),"READ")
                    legacy.need(state==legacy.capture(stage),"STABLE")
            finally:
                proc.stdin.close()
                group.cancel_scope.cancel()
    legacy.need(proc.wait(timeout=10)==0 and proc.stderr.read(1)==b"","CLEAN")

def execute(a,entry):
    legacy.need(os.name == "nt" and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
                and os.environ.get("GITHUB_REPOSITORY") == "eleancorleone-png/DistillFlow"
                and os.environ.get("GITHUB_ACTIONS") == "true"
                and legacy.checkout_unavailable(a.checkout_probe), "ORDINARY_NO_SOURCE")
    legacy.need(digest(a.entry.read_bytes()) == a.entry_sha256, "FIXED_COMPANION_ENTRY")
    label = "distillflow-personal-cloud@0.92.0"
    lhash = "6f5ef8fd094e1eacefee3c577bc127bee7644f7444dd16d8ff85024039f9123e"
    phash = "bc058bee9a8aecb4d7af6aa9be480f98b7e4126fa904e620b9e4cbd9ade20dad"
    legacy.need(entry.P != phash and digest(a.product_archive.read_bytes())==entry.P
                and digest(a.installer.read_bytes())==entry.I,"NEW_PRODUCT")
    phash=entry.P
    mark("INSTALL")
    a.product_workspace = a.scratch / "install"
    a.product_workspace.mkdir()
    legacy.need(legacy.exact_proc(legacy.launch(a.installer, "init-workspace", a.product_workspace,
                                                cwd=a.scratch),0)["status"] == "WORKSPACE_READY", "WORKSPACE_READY")
    legacy.need(legacy.exact_proc(legacy.launch(a.installer, "install", a.product_archive, "--sha256", phash,
                "--workspace", a.product_workspace, cwd=a.scratch),0)["status"] == "FILES_INSTALLED_NOT_EXECUTED",
                "FIXED_INSTALLED_PRODUCT")
    launcher = a.product_workspace / label / "preview" / "launch.py"
    legacy.need(digest(launcher.read_bytes()) == lhash, "FIXED_LAUNCHER")
    caller, group, materials = (a.scratch / name for name in ("caller", "projects", "inputs"))
    for d in (caller, group, materials):
        d.mkdir()
    source = legacy.put(materials / "original.txt", fixture.ORIGINAL)
    revision = legacy.put(materials / "revision.txt", fixture.REVISION)
    policy = legacy.canonical(dict(schema="DF-INTEGER-REVIEW/1", target="tally", signature=["n"],
                                   cases=[dict(inputs=[3], expected=5), dict(inputs=[-4], expected=-2)])) + b"\n"
    roles = dict(zip(legacy.ROLES, (
        legacy.put(materials / "baseline.txt", legacy.MATERIAL_SOURCE),
        legacy.put(materials / "proposal.json", legacy.canonical(dict(before="n + 7", after="n + 2")) + b"\n"),
        legacy.put(materials / "policy.json", policy))))
    pins = {role: digest(path.read_bytes()) for role, path in roles.items()}
    sid = legacy.current_windows_sid(a.scratch)
    paths = [group / "original", group / "revised"]
    stages = [a.scratch / "original-host", a.scratch / "revision-host"]
    for path in (*paths, *stages):
        legacy.private(path, sid)
    mark("SEED")
    seeded = [fixture.seed(launcher, caller, paths[0], source, None, roles, pins),
              fixture.seed(launcher, caller, paths[1], source, revision, roles, pins)]
    current = ["ORIGINAL", "REVISION"]
    intent = [fixture.ORIGINAL_INTENT, fixture.REVISION_INTENT]
    checkpoints = [legacy.capture(p) for p in paths]

    legacy.need(seeded[1][2] not in (seeded[0][1],seeded[1][1]),"STALE_FIXTURE")
    # Client dependency staging from the independently pinned archive only.
    installer=entry._pinned_module(a.installer,entry.I,"checked_installer")
    bodies=entry.read_assets(a.assets.read_bytes(),a.assets_sha256,installer.validate_names)
    client=a.scratch/"client"
    legacy.private(client,sid)
    for name,body in bodies.items():
        if name.startswith("sdk/"):
            target=client/name
            target.parent.mkdir(parents=True,exist_ok=True)
            with target.open("xb") as out: out.write(body)
    core=entry._module("client_core",bodies[entry.CORE],client/entry.CORE)
    core.install_sdk_import_path(client/"sdk")
    for i,(stage,seed,version,ions) in enumerate(zip(stages,seeded,current,intent)):
        expected = legacy.canonical(dict(schema="DF-LOCAL-CONTINUATION-INTENT-PREVIEW/1",
                        status="LOCAL_PREVIEW_ONLY", current=version, binding_sha256=seed[1],
                        draft_status="UNSENT", local_verdict="LOCAL_CANDIDATE_MATCHED", origin="UNVERIFIED",
                        verification_scope="BOUNDED_LOCAL_INTEGER_CASES", task_completion="UNKNOWN",
                        intent=ions)) + b"\n"

        fields=list(map(str,[a.entry,a.entry_sha256,a.installer,a.product_archive,a.product_workspace,
                             a.assets,a.assets_sha256,stage,paths[i],seed[0],version]))
        with entry._request("fixture-v3",fields) as (handle,info,_):
            proc=subprocess.Popen([sys.executable,"-I","-B","-S",str(Path(__file__).resolve()),"broker",handle],
                startupinfo=info,close_fds=True,cwd=caller,stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        try:
            asyncio.run(exchange(proc,stage,seed,seeded[1][2],expected))
            legacy.need(legacy.capture(paths[i])==checkpoints[i],"UNCHANGED")
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=2)
    return 0

def main():
    p = argparse.ArgumentParser(allow_abbrev=False)
    for field in ("installer", "product-archive", "assets", "entry", "scratch", "checkout-probe"):
        p.add_argument("--" + field, type=Path, required=True)
    p.add_argument("--entry-sha256", required=True)
    p.add_argument("--assets-sha256", required=True)
    args = p.parse_args()
    try:
        for field in ("installer", "product_archive", "assets", "entry", "scratch"):
            setattr(args, field, getattr(args, field).resolve(strict=True))

        hosted()
        if os.environ.get("DF_SYNTHETIC_CHILD")!="v3":
            from private_job import supervise
            env={k:v for k,v in os.environ.items() if k.upper() in
                ("SYSTEMROOT","WINDIR","SYSTEMDRIVE","TEMP","TMP","USERPROFILE","LOCALAPPDATA",
                 "APPDATA","RUNNER_ENVIRONMENT","GITHUB_ACTIONS","GITHUB_REPOSITORY")}
            env["DF_SYNTHETIC_CHILD"]="v3"
            code,_,active=supervise(Path(__file__).resolve(),sys.argv[1:],600,env)
            legacy.need(code==0 and active==0,"TERMINAL")
            print("SYNTHETIC_SDK_OK")
            return 0
        return execute(args,load_entry(args.entry,args.entry_sha256))
    except BaseException:
        return 74

if __name__=="__main__":
    try:
        result=broker() if sys.argv[1:2]==["broker"] else main()
    except BaseException:
        result=74
    sys.exit(result)
