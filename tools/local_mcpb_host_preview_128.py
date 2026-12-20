"""128 fixture-neutral host-shaped launcher plus independently invoked CI witness."""
import argparse
import asyncio
import hashlib
from importlib.util import spec_from_file_location, module_from_spec
import json
import logging
import os
from pathlib import Path
import re
from secrets import token_hex
import shutil
import stat
import sys
import uuid

PRODUCT = "f093d91864749e90d5b3dc18db8f66a81e12070f"
NATIVE_LAUNCH_SHA = "6f5ef8fd094e1eacefee3c577bc127bee7644f7444dd16d8ff85024039f9123e"
MCPB_SCHEMA_SHA = "068557824c651d6d49b86ad132adeafe62ca788d918b3e1e2b224bf0f91320fd"
TOOL = "local_confirmed_intent_preview"
REF = "refs/heads/work/w09-local-host-launch-contract-128"
SELECTOR = re.compile("[0-9a-f]{32}")
PIN = re.compile("[0-9a-f]{64}")


def require(value):
    if not value:
        raise ValueError("HOST_LAUNCH_SCOPE")


def safe_path(path, *, file):
    path = Path(path)
    require(path.is_absolute() and re.fullmatch("[A-Za-z]:", path.drive)
            and path.resolve(strict=True) == path)
    for node in (*path.parents, path):
        st = node.lstat()
        require(not getattr(st,"st_file_attributes",0) & 0x400
                and (stat.S_ISREG(st.st_mode) if file and node == path else stat.S_ISDIR(st.st_mode)))
    return path


def document(path, pin, limit=16384):
    require(type(pin) is str and PIN.fullmatch(pin))
    with safe_path(path,file=True).open("rb") as file:
        raw = file.read(limit + 1)
    require(0 < len(raw) <= limit and hashlib.sha256(raw).hexdigest() == pin)
    def unique(items):
        value = dict(items)
        require(len(items) == len(value))
        return value
    result = json.loads(raw, object_pairs_hook=unique)
    require(type(result) is dict)
    return result


def core(path):
    spec = spec_from_file_location("_df_local_preview_protocol",safe_path(path,file=True))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def selected(package):
    d = document(package / "selection.json",os.environ.get("DF_LOCAL_SELECTION_SHA256"))
    require(d.keys() == {"schema","product_commit","launcher","workspace","project","selector","binding"}
            and d["schema"] == "DF-LOCAL-PREVIEW-SELECTION/1" and d["product_commit"] == PRODUCT
            and type(d["selector"]) is str and SELECTOR.fullmatch(d["selector"])
            and type(d["binding"]) is str and PIN.fullmatch(d["binding"])
            and type(d["project"]) is str and str(uuid.UUID(d["project"])) == d["project"])
    launcher = safe_path(d["launcher"],file=True)
    workspace = safe_path(d["workspace"],file=False)
    require(launcher.name == "launch.py" and launcher.parent.name == "preview"
            and launcher.parent.parent.name == "distillflow-personal-cloud@0.91.0"
            and workspace.parent == package.parent)
    with launcher.open("rb") as file:
        digest = hashlib.sha256(file.read(262145)).hexdigest()
    require(digest == NATIVE_LAUNCH_SHA)
    return argparse.Namespace(launcher=launcher,workspace=workspace,project=d["project"],
                              selector=d["selector"],binding=d["binding"])


def launch():
    # No host-dependent fixture properties, output or side effects before admission.
    require(os.name == "nt" and sys.version_info >= (3,11) and sys.flags.isolated
            and sys.flags.no_site and sys.dont_write_bytecode and len(sys.argv) == 1)
    package = safe_path(Path(__file__).resolve().parents[1],file=False)
    selection = selected(package)
    component = core(package / "server" / "local_preview_mcp_protocol.py")
    component.install_sdk_import_path(safe_path(package / "sdk",file=False))
    logging.disable(logging.CRITICAL)
    asyncio.run(component.serve(selection))


def resolve_manifest(package, manifest, schema, platform):
    # This resolver supports only the exact tested MCPB subset, not arbitrary
    # host configuration, expansion, commands or user-controlled executable.
    import jsonschema
    jsonschema.Draft07Validator(schema).validate(manifest)
    require(platform == "win32" and manifest.get("manifest_version") == "0.4"
            and manifest.get("compatibility",{}).get("platforms") == ["win32"]
            and manifest.get("compatibility",{}).get("runtimes") == {"python":">=3.11.0 <4"}
            and not manifest.get("user_config") and manifest["tools"][0]["name"] == TOOL
            and len(manifest["tools"]) == 1)
    server = manifest["server"]
    require(server == {"type":"python","entry_point":"server/launch.py",
                       "mcp_config":{"command":"python",
                                     "args":["-I","-B","-S","${__dirname}/server/launch.py"],"env":{}}})
    entry = safe_path(package / server["entry_point"],file=True)
    return str(safe_path(sys.executable,file=True)),["-I","-B","-S",str(entry)]


async def transport(command, argv, pin, selector, active, expected, stale, wrong_binding, cwd):
    from mcp import ClientSession, StdioServerParameters, types
    from mcp.client.stdio import stdio_client

    async def session(trust_pin, cases):
        params = StdioServerParameters(command=command,args=argv,cwd=cwd,
            env={"DF_LOCAL_SELECTION_SHA256":trust_pin},encoding="utf-8")
        with open(os.devnull,"w",encoding="utf-8") as mute:
            async with asyncio.timeout(25):
                async with stdio_client(params,errlog=mute) as (read,write):
                    async with ClientSession(read,write) as client:
                        await client.initialize()
                        m = (await client.list_tools()).tools
                        require(len(m) == 1 and m[0].name == TOOL)
                        for tag,binding,answer in cases:
                            resp = await client.call_tool(TOOL,arguments={"selector":tag,"binding":binding})
                            require(resp.isError == (answer is None) and resp.structuredContent is None
                                    and len(resp.content) == 1 and isinstance(resp.content[0],types.TextContent)
                                    and resp.content[0].text == ("LOCAL_PREVIEW_HOLD" if answer is None else answer))
    other = ("0" if selector[0] != "0" else "1") + selector[1:]
    await session(pin,[(selector,wrong_binding,None),(selector,stale,None),(other,active,None),
                       (selector,active,expected.decode("utf-8"))])


def exercise(sdk,launcher,workspace,project,cwd,expected,stale,foreign,*,make_private):
    require(os.name == "nt" and os.environ.get("GITHUB_ACTIONS") == "true"
            and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
            and os.environ.get("GITHUB_REPOSITORY") == "eleancorleone-png/DistillFlow"
            and os.environ.get("GITHUB_EVENT_NAME") == "push" and os.environ.get("GITHUB_REF") == REF)
    files = sdk.parent
    c = core(files/"local_preview_mcp_protocol.py")
    c.install_sdk_import_path(sdk)
    logging.disable(logging.CRITICAL)
    schema = document(files/"mcpb-manifest-v0.4.schema.json",MCPB_SCHEMA_SHA)
    package = workspace.parent/"host-contract"
    make_private(package)
    try:
        serv = package/"server"
        serv.mkdir()
        shutil.copyfile(__file__,serv/"launch.py")
        shutil.copyfile(files/"local_preview_mcp_protocol.py",serv/"local_preview_mcp_protocol.py")
        shutil.copytree(sdk,package/"sdk")
        (package/"manifest.json").write_bytes((files/"mcpb_manifest_128.json").read_bytes())
        manifest = json.loads((package/"manifest.json").read_bytes())
        command, argv = resolve_manifest(package,manifest,schema,sys.platform)
        import copy
        wrong = copy.deepcopy(manifest)
        wrong["server"]["mcp_config"]["args"][-1] = "${user_config.unqualified}/launch.py"
        traversal = copy.deepcopy(manifest)
        traversal["server"]["mcp_config"]["args"][-1] = "${__dirname}/../launch.py"
        for arg,pf in ((wrong,"win32"),(traversal,"win32"),(manifest,"linux")):
            try:
                resolve_manifest(package,arg,schema,pf)
            except ValueError:
                pass
            else:
                raise ValueError("UNQUALIFIED_HOST_CONFIG")
        active = json.loads(expected)["binding_sha256"]
        require(len({active,stale,foreign})==3)
        selector = token_hex(16)
        record = dict(schema="DF-LOCAL-PREVIEW-SELECTION/1",product_commit=PRODUCT,
                      launcher=str(launcher),workspace=str(workspace),project=project,
                      selector=selector,binding=active)
        raw = json.dumps(record,sort_keys=True,separators=(",",":")).encode("ascii")
        with (package/"selection.json").open("xb") as output:
            output.write(raw)
        pin = hashlib.sha256(raw).hexdigest()
        # Reject bad trusted descriptor before serving any endpoint.
        prior = os.environ.pop("DF_LOCAL_SELECTION_SHA256",None)
        try:
            try:
                selected(package)
            except ValueError:
                pass
            else:
                raise ValueError("UNPINNED_SELECTION")
        finally:
            if prior is not None:
                os.environ["DF_LOCAL_SELECTION_SHA256"] = prior
        asyncio.run(transport(command,argv,pin,selector,active,expected,stale,foreign,cwd))
    finally:
        shutil.rmtree(package)


if __name__ == "__main__":
    try:
        launch()
    except Exception:
        raise SystemExit(2)
