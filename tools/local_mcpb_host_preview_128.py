"""128 fixture-neutral host-shaped launcher plus independently invoked CI witness."""
import argparse
from contextlib import contextmanager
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
import subprocess
import tempfile
import sys
import uuid

PRODUCT = "f093d91864749e90d5b3dc18db8f66a81e12070f"
NATIVE_LAUNCH_SHA = "6f5ef8fd094e1eacefee3c577bc127bee7644f7444dd16d8ff85024039f9123e"
MCPB_SCHEMA_SHA = "068557824c651d6d49b86ad132adeafe62ca788d918b3e1e2b224bf0f91320fd"
TOOL = "local_confirmed_intent_preview"
REF = "refs/heads/work/w09-host-selection-config-witness-129"
OBSERVE_REF = "refs/heads/work/w11-local-occurrence-observation-witness-131"
SELECTOR = re.compile("[0-9a-f]{32}")
PIN = re.compile("[0-9a-f]{64}")


class WitnessStop(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def require(value):
    if not value:
        raise ValueError("HOST_LAUNCH_SCOPE")


@contextmanager
def stage(code):
    try:
        yield
    except WitnessStop:
        raise
    except Exception:
        raise WitnessStop(code) from None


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


def selected(package, trusted_pin):
    d = document(package / "selection.json",trusted_pin)
    require(d.keys() == {"schema","product_commit","launcher","workspace","project","selector","binding"}
            and d["schema"] == "DF-LOCAL-PREVIEW-SELECTION/1" and d["product_commit"] == PRODUCT
            and type(d["selector"]) is str and SELECTOR.fullmatch(d["selector"])
            and type(d["binding"]) is str and PIN.fullmatch(d["binding"])
            and type(d["project"]) is str and str(uuid.UUID(d["project"])) == d["project"])
    launcher = safe_path(d["launcher"],file=True)
    workspace = safe_path(d["workspace"],file=False)
    require(launcher.name == "launch.py" and launcher.parent.name == "preview"
            and launcher.parent.parent.name == "distillflow-personal-cloud@0.91.0"
            and workspace.parent.parent == package.parent
            and workspace.parent != package)
    with launcher.open("rb") as file:
        digest = hashlib.sha256(file.read(262145)).hexdigest()
    require(digest == NATIVE_LAUNCH_SHA)
    return argparse.Namespace(launcher=launcher,workspace=workspace,project=d["project"],
                              selector=d["selector"],binding=d["binding"])


def launch():
    # No host-dependent fixture properties or side effects before admission.
    with stage("DF128_SERVER_ENV"):
        require(os.name == "nt" and sys.version_info >= (3,11) and sys.flags.isolated
                and sys.flags.no_site and sys.dont_write_bytecode and len(sys.argv) == 1)
        package = safe_path(Path(__file__).resolve().parents[1],file=False)
        if os.environ.get("GITHUB_REF") == OBSERVE_REF:
            core(package/"server"/"local_observation_131.py").verify_effective_sid()
    with stage("DF128_SERVER_DESCRIPTOR"):
        selection = selected(package,os.environ.get("DF_LOCAL_SELECTION_SHA256"))
    with stage("DF128_SERVER_SDK"):
        component = core(package / "server" / "local_preview_mcp_protocol.py")
        component.install_sdk_import_path(safe_path(package / "sdk",file=False))
        logging.disable(logging.CRITICAL)
    with stage("DF128_SERVER_STDIO"):
        asyncio.run(component.serve(selection))


def resolve_manifest(package, manifest, schema, platform, operator_config):
    # This resolver supports only the exact tested MCPB subset, not arbitrary
    # host configuration, expansion, commands or user-controlled executable.
    import jsonschema
    try:
        jsonschema.Draft7Validator(schema).validate(manifest)
    except jsonschema.ValidationError:
        raise ValueError("HOST_MANIFEST_SCHEMA") from None
    require(platform == "win32" and manifest.get("manifest_version") == "0.4"
            and manifest.get("compatibility",{}).get("platforms") == ["win32"]
            and manifest.get("compatibility",{}).get("runtimes") == {"python":">=3.11.0 <4"}
            and manifest.get("user_config") == {"selection_sha256":{"type":"string",
                "title":"Operator-approved selection SHA-256","description":"Use the exact locally approved descriptor digest. It does not grant project access.","required":True}}
            and manifest["tools"][0]["name"] == TOOL
            and len(manifest["tools"]) == 1)
    server = manifest["server"]
    require(server == {"type":"python","entry_point":"server/launch.py",
                       "mcp_config":{"command":"python",
                                     "args":["-I","-B","-S","${__dirname}/server/launch.py"],
                                     "env":{"DF_LOCAL_SELECTION_SHA256":"${user_config.selection_sha256}"}}})
    require(type(operator_config) is dict and operator_config.keys() == {"selection_sha256"}
            and type(operator_config["selection_sha256"]) is str
            and PIN.fullmatch(operator_config["selection_sha256"]))
    # Exact placeholder is the sole user-config substitution in this supported subset.
    environment = {key: operator_config["selection_sha256"]
                   for key in server["mcp_config"]["env"]}
    entry = safe_path(package / server["entry_point"],file=True)
    return str(safe_path(sys.executable,file=True)),["-I","-B","-S",str(entry)],environment


async def transport(command, argv, environment, selector, active, expected, stale, wrong_binding, cwd):
    with stage("DF128_CLIENT_SDK"):
        from mcp import ClientSession, StdioServerParameters, types
        from mcp.client.stdio import stdio_client
        params = StdioServerParameters(command=command,args=argv,cwd=cwd,
            env=environment,encoding="utf-8")
    other = ("0" if selector[0] != "0" else "1") + selector[1:]
    cases = [("DF128_CALL_OTHER_BINDING",selector,wrong_binding,None),
             ("DF128_CALL_STALE_BINDING",selector,stale,None),
             ("DF128_CALL_OTHER_SELECTOR",other,active,None),
             ("DF128_CALL_CURRENT",selector,active,expected.decode("utf-8"))]
    with tempfile.TemporaryFile(mode="w+b") as mute:
        try:
            with stage("DF128_CLIENT_SESSION"):
                async with asyncio.timeout(25):
                    async with stdio_client(params,errlog=mute) as (read,write):
                        async with ClientSession(read,write) as client:
                            with stage("DF128_CLIENT_INIT"):
                                await client.initialize()
                            with stage("DF128_CLIENT_LIST"):
                                tools = (await client.list_tools()).tools
                                require(len(tools) == 1 and tools[0].name == TOOL)
                            for code, tag, binding, answer in cases:
                                with stage(code):
                                    resp = await client.call_tool(TOOL,arguments={"selector":tag,"binding":binding})
                                    require(resp.isError == (answer is None) and resp.structuredContent is None
                                            and len(resp.content) == 1 and isinstance(resp.content[0],types.TextContent)
                                            and resp.content[0].text == ("LOCAL_PREVIEW_HOLD" if answer is None else answer))
        except WitnessStop:
            mute.seek(0)
            code = mute.read(96).strip()
            if code in (b"DF128_SERVER_ENV",b"DF128_SERVER_DESCRIPTOR",b"DF128_SERVER_SDK",b"DF128_SERVER_STDIO"):
                raise WitnessStop(code.decode("ascii")) from None
            raise


def exercise(sdk,launcher,workspace,project,cwd,expected,stale,foreign,*,make_private,observer_prepare=False):
    with stage("DF128_CI_ENV"):
        require(os.name == "nt" and os.environ.get("GITHUB_ACTIONS") == "true"
                and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
                and os.environ.get("GITHUB_REPOSITORY") == "eleancorleone-png/DistillFlow"
                and os.environ.get("GITHUB_EVENT_NAME") == "push"
                and os.environ.get("GITHUB_REF") == (OBSERVE_REF if observer_prepare else REF))
    files = sdk.parent
    with stage("DF128_CLIENT_SDK"):
        c = core(files/"local_preview_mcp_protocol.py")
        c.install_sdk_import_path(sdk)
        logging.disable(logging.CRITICAL)
    with stage("DF128_SCHEMA_PIN"):
        schema = document(files/"mcpb-manifest-v0.4.schema.json",MCPB_SCHEMA_SHA)
    # Stage operator launcher/descriptor/SDK beside, never inside, the measured
    # project scope. Even deleting a transient child changes its parent mtime.
    package = workspace.parent.parent/"host-contract"
    with stage("DF128_PRIVATE_STAGE"):
        make_private(package)
    try:
        with stage("DF128_PRIVATE_STAGE"):
            serv = package/"server"
            serv.mkdir()
            shutil.copyfile(__file__,serv/"launch.py")
            shutil.copyfile(files/"local_preview_mcp_protocol.py",serv/"local_preview_mcp_protocol.py")
            if observer_prepare:
                shutil.copyfile(files/"local_observation_131.py",serv/"local_observation_131.py")
            shutil.copytree(sdk,package/"sdk")
            (package/"manifest.json").write_bytes((files/"mcpb_manifest_128.json").read_bytes())
        with stage("DF128_MANIFEST_RESOLVE"):
            manifest = json.loads((package/"manifest.json").read_bytes())
        with stage("DF128_DESCRIPTOR"):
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
            try:
                selected(package,None)
            except ValueError:
                pass
            else:
                raise ValueError("UNPINNED_SELECTION")
            selected(package,pin)
        if observer_prepare:
            with stage("DF129_CONFIG_RESOLUTION"):
                command,argv,environment = resolve_manifest(
                    package,manifest,schema,sys.platform,{"selection_sha256":pin})
            return {"command":command,"argv":argv,"environment":environment,
                    "selector":selector,"binding":active,"expected_body_sha256":hashlib.sha256(expected).hexdigest(),
                    "sdk":str(sdk)}
        prior = os.environ.get("DF_LOCAL_SELECTION_SHA256")
        os.environ["DF_LOCAL_SELECTION_SHA256"] = pin
        try:
            with stage("DF129_CONFIG_NEGATIVES"):
                # A known valid ambient value cannot repair any absent or malformed setting.
                import copy
                wrong = copy.deepcopy(manifest)
                wrong["server"]["mcp_config"]["args"][-1] = "${user_config.unqualified}/launch.py"
                traversal = copy.deepcopy(manifest)
                traversal["server"]["mcp_config"]["args"][-1] = "${__dirname}/../launch.py"
                bad_schema = copy.deepcopy(manifest)
                bad_schema["server"]["mcp_config"]["args"] = 1
                extra_env = copy.deepcopy(manifest)
                extra_env["server"]["mcp_config"]["env"]["OTHER"] = "${user_config.selection_sha256}"
                negatives = [(manifest,"win32",config) for config in ({},{"selection_sha256":7},
                    {"selection_sha256":"X"*64},{"selection_sha256":pin,"project_path":"not allowed"})]
                negatives += [(bad,pf,{"selection_sha256":pin}) for bad,pf in
                              ((wrong,"win32"),(traversal,"win32"),(bad_schema,"win32"),
                               (extra_env,"win32"),(manifest,"linux"))]
                for illegitimate,pf,config in negatives:
                    try:
                        resolve_manifest(package,illegitimate,schema,pf,config)
                    except ValueError:
                        pass
                    else:
                        raise ValueError("UNQUALIFIED_HOST_CONFIG")
            with stage("DF129_WRONG_PIN_HOST"):
                wrong_pin = ("0" if pin[0]!="0" else "1")+pin[1:]
                wrong_command,wrong_args,wrong_environment = resolve_manifest(
                    package,manifest,schema,sys.platform,{"selection_sha256":wrong_pin})
                os_env = {k: os.environ[k] for k in ("SystemRoot","WINDIR","SystemDrive","USERPROFILE",
                    "LOCALAPPDATA","APPDATA","TEMP","TMP") if k in os.environ}
                refused = subprocess.run([wrong_command,*wrong_args],shell=False,cwd=cwd,
                    env={**os_env,**wrong_environment},stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=10)
                require(refused.returncode==2 and not refused.stdout
                        and refused.stderr.strip()==b"DF128_SERVER_DESCRIPTOR"
                        and wrong_environment=={"DF_LOCAL_SELECTION_SHA256":wrong_pin})
            # Keep an intentionally wrong ambient value even during the successful SDK session.
            # Only the resolver's explicit setting may supply the approved value.
            os.environ["DF_LOCAL_SELECTION_SHA256"] = wrong_pin
            with stage("DF129_CONFIG_RESOLUTION"):
                command,argv,environment = resolve_manifest(
                    package,manifest,schema,sys.platform,{"selection_sha256":pin})
                require(environment=={"DF_LOCAL_SELECTION_SHA256":pin})
            asyncio.run(transport(command,argv,environment,selector,active,expected,stale,foreign,cwd))
        finally:
            if prior is None:
                os.environ.pop("DF_LOCAL_SELECTION_SHA256",None)
            else:
                os.environ["DF_LOCAL_SELECTION_SHA256"] = prior
    finally:
        if not observer_prepare:
            with stage("DF128_CLEANUP"):
                shutil.rmtree(package)


if __name__ == "__main__":
    try:
        launch()
    except WitnessStop as exc:
        if exc.code in ("DF128_SERVER_ENV","DF128_SERVER_DESCRIPTOR","DF128_SERVER_SDK","DF128_SERVER_STDIO"):
            print(exc.code,file=sys.stderr)
        raise SystemExit(2)
    except Exception:
        raise SystemExit(2)
