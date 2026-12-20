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
    need(sha(raw)=="6453cd59bd136330f3494d596414b039c5f1a9e02a98bbbe68f3d8c05ec04c05")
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
    need(len(sys.argv)==2 and os.environ.get("GITHUB_SHA")==git("rev-parse","HEAD"))
    need(os.environ.get("RUNNER_ENVIRONMENT")=="github-hosted" and os.environ.get("GITHUB_RUN_ATTEMPT")=="1")
    d=Path(sys.argv[1]).resolve(strict=True)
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
    print("DF3_BUILD_OK")

if __name__=="__main__":
    phase="PREFLIGHT"
    try:
        main()
    except BaseException:
        print("DF3_HOLD_"+phase)
        sys.exit(1)
