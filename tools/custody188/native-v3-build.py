"""One fixed hosted build. No installation, no SDK imports, no network in verify mode."""
import ast, hashlib, json, os, re, runpy, subprocess, sys, sysconfig, zipfile
from pathlib import Path

live=Path(__file__).resolve().parents[2]
root=Path(sys.argv[1]).absolute() if len(sys.argv)>1 else live
tools=root/"tools"
def need(ok):
    if not ok:
        raise ValueError("HOLD")
def sha(raw):
    return hashlib.sha256(raw).hexdigest()
def exact(raw,pin):
    need(len(raw)==pin["bytes"] and sha(raw)==pin["sha256"])
def check(path,pin):
    need(path.is_file() and not path.lstat().st_file_attributes & 1024)
    exact(path.read_bytes(),pin)
def run(*args,where=root):
    return subprocess.check_output(args,cwd=where,stdin=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=260)
def git(*args):
    return run("git",*args).decode("utf-8").strip()
def main():
    global phase
    need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode and __debug__)
    need(sys.version_info[:3]==(3,11,9) and sysconfig.get_platform()=="win-amd64")
    # The donor tree is a separate reviewed checkout. Never set or spoof GITHUB_SHA.
    need(len(sys.argv)==3 and root.resolve(strict=True)==root and root!=live)
    runtime=Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
    need(root.parent==runtime and live.parent==runtime)
    need(re.fullmatch("df188-native-[a-f0-9]{32}",root.name) is not None)
    need(re.fullmatch("dfs-[a-f0-9]{32}",live.name) is not None)
    need(not root.lstat().st_file_attributes & 1024 and not live.lstat().st_file_attributes & 1024)
    need(os.environ.get("GITHUB_REPOSITORY")=="eleancorleone-png/DistillFlow"
         and os.environ.get("GITHUB_REF")=="refs/heads/experiment/aws-custody-probe"
         and os.environ.get("GITHUB_EVENT_NAME")=="push")
    need(run("git","rev-parse","HEAD",where=live).decode().strip()==os.environ.get("GITHUB_SHA"))
    need(run("git","rev-list","--parents","-1","HEAD",where=live).decode().split()[1:]==["3392c34505a66db09b273af248dda18fcbe4f13c"])
    need(not run("git","status","--porcelain","--untracked-files=all",where=live).strip())
    need(git("rev-parse","HEAD")=="6b934155a4a4506195e3de9da7c5feb2b9d22146")
    need(git("rev-parse","HEAD^{tree}")=="2495ba2f28f88b44c7f26c6cdfd9982ca2f78d9b")
    raw=(tools/"v3-pins.json").read_bytes()
    need(sha(raw)=="560fb6d1f53078b6a6504370889dbae0ac8dd567fd9b17ed1a1db26bca343200")
    cfg=json.loads(raw)
    S,T=cfg["commit"],cfg["tree"]
    phase="TREE"
    need(git("rev-parse","HEAD^")==S and git("rev-parse","HEAD^{commit}")==git("rev-parse","HEAD"))
    need(git("rev-parse",S+"^{tree}")==T and git("rev-parse",S+"^")==cfg["base"])
    need(git("rev-parse","--is-shallow-repository")=="false")
    need(git("rev-list","--parents","-1","HEAD").split()[1:]==[S])
    need(git("diff","--no-renames","--name-only",S,"HEAD").splitlines()==sorted(cfg["dispatch"]))
    need(not git("status","--porcelain","--untracked-files=all"))
    for name,pin in cfg["source_files"].items():
        check(root/name,pin)
        exact(run("git","show",S+":"+name),pin)
    for name,pin in cfg["witness"].items():
        check(tools/name,pin)
    output=cfg["outputs"]
    P=output["product.zip"]["sha256"]
    F=output["adapter.py"]["sha256"]
    C=output["stage/local_preview_mcp_protocol.py"]["sha256"]
    # Live source binding was established above; donor HEAD is intentionally distinct.
    need(os.environ.get("RUNNER_ENVIRONMENT")=="github-hosted" and os.environ.get("GITHUB_RUN_ATTEMPT")=="1")
    d=Path(sys.argv[2]).resolve(strict=True)
    need(d.parent==Path(os.environ["RUNNER_TEMP"]).resolve(strict=True) and not any(d.iterdir()))
    phase="PRODUCT"
    prod=d/"product.zip"
    report=json.loads(run(sys.executable,"-B","-S","tools/build_personal_cloud_bundle.py",
                          "--registration-candidate","--candidate-commit",S,"--output",prod))
    need(report["status"]=="PACKED_FILE_ONLY" and report["candidate_commit"]==S and
         report["candidate_tree"]==T and report["sha256"]==P and
         report["package_label"]=="distillflow-personal-cloud@0.92.0")
    check(prod,output["product.zip"])
    _,members=runpy.run_path(str(tools/"bundle_installer.py"))["verify"](prod.read_bytes(),P)
    record=json.loads(members["SOURCE-PROVENANCE.json"])
    need((record["candidate_commit"],record["candidate_tree"])==(S,T))
    need(set(record["blobs"])|{"SOURCE-PROVENANCE.json"}==set(members))
    for key in record["blobs"]:
        need(members[key]==(root/key).read_bytes())
    phase="ROTATE"
    stage=d/"stage"
    rotate=runpy.run_path(str(tools/"rotate_private_v3.py"))["rotate"]
    rotate(tools,stage,prod,S,P,F,C)
    for p in stage.iterdir():
        key="stage/"+p.name
        check(p,output[key] if key in output else cfg["source_files"]["tools/"+p.name])
    for key in ("stage/private_read_companion_141.py","stage/local_preview_mcp_protocol.py"):
        check(d/key,output[key])
    phase="WHEELS"
    sdk=d/"sdk"
    run(sys.executable,"-I","-B","-m","pip","--isolated","--disable-pip-version-check","--no-input",
        "install","--no-index","--no-deps","--require-hashes","--only-binary=:all:","--no-compile",
        "--no-cache-dir","--target",sdk,"-r",tools/"local_mcp_preview_126_windows.lock")
    phase="SCHEMA"
    schema=d/"mcpb-manifest-v0.4.schema.json"
    run("curl.exe","-q","--fail","--silent","--show-error","--max-time","30","--max-filesize","65536",
        "--output",schema,"https://raw.githubusercontent.com/modelcontextprotocol/mcpb/d66d732877559cc1bb2f3621803cfa7d04c3af7c/schemas/mcpb-manifest-v0.4.schema.json")
    check(schema,cfg["schema"])
    phase="ASSETS"
    assets=d/"df-v3-assets.zip"
    built=json.loads(run(sys.executable,"-B","-S",stage/"build_private_read_companion_141.py",
        "--sdk",sdk,"--schema",schema,"--output",assets,where=stage))
    need(built["status"]=="COMPANION_ASSETS_BUILT" and built["product_candidate"]==S and
         built["archive_sha256"]==output[assets.name]["sha256"])
    check(assets,output[assets.name])
    with zipfile.ZipFile(assets) as z:
        need(z.testzip() is None and len(z.namelist())==len(set(z.namelist()))==1193)
        exact(z.read("server/launch.py"),output["adapter.py"])
        exact(z.read("server/local_preview_mcp_protocol.py"),output["stage/local_preview_mcp_protocol.py"])
    print("DF3_BUILD_OK")

if __name__=="__main__":
    phase="PREFLIGHT"
    try:
        main()
    except BaseException:
        print("DF3_HOLD_"+phase)
        sys.exit(1)
