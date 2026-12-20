"""One fixed hosted build. No installation, no SDK imports, no network in verify mode."""
import ast, hashlib, json, os, re, runpy, subprocess, sys, sysconfig, zipfile
from pathlib import Path

root=Path(__file__).resolve().parents[1]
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
    raw=(tools/"v3-pins.json").read_bytes()
    need(sha(raw)=="c58e1cc89eb74f55f657c5b585989cb9cc7c62af3a2d6bdcdf8fb14afd649cb3")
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
    need(len(sys.argv)==2 and os.environ.get("GITHUB_SHA")==git("rev-parse","HEAD"))
    need(os.environ.get("RUNNER_ENVIRONMENT")=="github-hosted" and os.environ.get("GITHUB_RUN_ATTEMPT")=="1")
    d=Path(sys.argv[1]).resolve(strict=True)
    need(d.parent==Path(os.environ["RUNNER_TEMP"]).resolve(strict=True) and not any(d.iterdir()))
    phase="RUNTIME_VENDOR"
    import urllib.request
    target=d/'python-3.14.11-embed-amd64.zip'
    url='https://www.python.org/ftp/python/3.14.11/python-3.14.11-embed-amd64.zip'
    with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"DistillFlow release engineering"}),timeout=30) as resp:
        need(resp.geturl()==url and resp.status==200)
        payload=resp.read(12663206)
    exact(payload,output['python-3.14.11-embed-amd64.zip'])
    with target.open("xb") as stream:
        need(stream.write(payload)==len(payload))
    check(target,output['python-3.14.11-embed-amd64.zip'])
    phase="SDK_BYTES"
    for k,pin in cfg["build_tools"].items():
        check(root/k,pin)
    sdk=d/'mcp-1.30.0-cp314-win-amd64.zip'
    run(sys.executable,"-I","-B","-S",tools/"sdk_fetch_builder.py",sdk,
        tools/"windows-cp314-wheels.lock",tools/"sdk-runtime.inventory.json")
    check(sdk,output['mcp-1.30.0-cp314-win-amd64.zip'])
    print("DF3_BUILD_OK")

if __name__=="__main__":
    phase="PREFLIGHT"
    try:
        main()
    except BaseException:
        print("DF3_HOLD_"+phase)
        sys.exit(1)
