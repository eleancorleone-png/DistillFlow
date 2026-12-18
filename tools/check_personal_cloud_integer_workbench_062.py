"""062 real installed workbench and Linux no-bind witness; public synthetic arithmetic only."""
from hashlib import sha256
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import subprocess
import sys
from time import monotonic
from urllib.parse import urlencode, urlsplit

BASE = "8432223d16484a74a238f134beb592bf409de442"
PIN = "f7b2d79a481fea8073499af1725c14533500e3e2bab2648c4fcb129c581a9a0c"
PASS = "INSTALLED_INTEGER_PROPOSAL_WORKBENCH_PASS_062"
LINUX = "INSTALLED_LINUX_INTEGER_WORKBENCH_REFUSED_062"
MODE = "--review-integer-proposal"
ERROR = b"WORKSPACE_INTEGER_REVIEW_HOLD"


def sha(data):
    return sha256(data).hexdigest()


def wire(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":")).encode("ascii")


def need(ok, code):
    if not ok:
        raise RuntimeError("WORKBENCH_062_" + code)


def invoke(launch, cwd, *opts, profile=False, audit=False):
    env = {"SYSTEMROOT": os.environ["SYSTEMROOT"]} if os.name == "nt" else {}
    if profile and os.name == "nt":
        env.update({k: os.environ[k] for k in ("USERPROFILE", "HOMEDRIVE", "HOMEPATH") if k in os.environ})
    hook = """import runpy,sys
def guard(event,args):
    if event in ('socket.bind','subprocess.Popen','os.system','os.exec','os.posix_spawn'):
        raise AssertionError('Linux workspace attempted a bind or spawn')
sys.addaudithook(guard)
sys.argv=sys.argv[1:]
runpy.run_path(sys.argv[0],run_name='__main__')
"""
    return subprocess.run([sys.executable, "-I", "-B", "-S", *(["-c", hook] if audit else []),
                           str(launch), *map(str, opts)], cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                          capture_output=True, timeout=20, check=False)


def document(run, rc, label):
    need(run.returncode == rc and not run.stderr and len(run.stdout.splitlines()) == 1, label)
    return json.loads(run.stdout)


def fixture(root, case):
    root.mkdir(mode=0o700)
    if case == "match":
        target, names, baseline, before, after = ("raise_score", ["score"],
            b"def raise_score(score):\r\n    return score + 7\r\n", b"score + 7", b"score + 10")
        values = ([0], [3], [-2])
        rows = [(10, 7, 10), (13, 10, 13), (8, 5, 8)]
    else:
        target, names, baseline, before, after = ("scale_window", ["width", "factor"],
            b"def scale_window(width, factor):\n    return width * factor\n",
            b"width * factor", b"width * factor + 2")
        values = ([1, 6], [2, 3], [4, 2])
        rows = [(8, 6, 8), (11, 6, 8), (10, 8, 10)]
    sources = (baseline, wire({"before": before.decode("ascii"), "after": after.decode("ascii")}),
               wire(dict(schema="DF-INTEGER-REVIEW/1", target=target, signature=names,
                         cases=[dict(inputs=inputs, expected=row[0]) for inputs, row in zip(values, rows)])))
    files = tuple(root / (name + "-062.txt") for name in ("baseline", "proposal", "policy"))
    for path, data in zip(files, sources):
        path.write_bytes(data)
    pins = tuple(map(sha, sources))
    options = []
    for name, path, pin in zip(("baseline", "proposal", "policy"), files, pins):
        options.extend(("--" + name, str(path), "--" + name + "-sha256", pin))
    start = baseline.index(before)
    return files, sources, pins, options, rows, sha(baseline.replace(before, after, 1)), (start, start+len(before)), (start, start+len(after))


def check_cli(launch, cwd, case, f):
    files, sources, pins, options, rows, candidate_pin, br, cr = f
    actual = document(invoke(launch,cwd,"integer-data-review",*options), 0 if case=="match" else 3, "CLI")
    need(actual["status"] == ("CANDIDATE_MATCHED" if case=="match" else "CANDIDATE_MISMATCH")
         and actual["baseline"]["source_sha256"] == pins[0] and actual["candidate"]["source_sha256"] == candidate_pin
         and actual["policy_sha256"] == pins[2] and actual["proposal"] == dict(
            source_sha256=pins[1], baseline_range=list(br), candidate_range=list(cr))
         and all(actual[k] is False for k in ("dispatch","execution_eligible","release","formal_acceptance")),
         "CLI_BINDING")
    observed = [(r["expected"], r["baseline"]["actual"], r["candidate"]["actual"]) for r in actual["cases"]]
    need(observed == rows, "CLI_HAND_ORACLE")
    return actual


def no_result(result, exact=True):
    return result.returncode == 2 and not result.stdout and (result.stderr.strip() == ERROR if exact else
                                                            b"PAIR " not in result.stderr and b"127.0.0.1:" not in result.stderr)


def linux(launch, root):
    need(os.geteuid()!=0, "NONROOT")
    root.mkdir()
    cwd = root / "caller"
    cwd.mkdir()
    digests = []
    for name in ("match", "miss"):
        f = fixture(root/name, name)
        digests.append(sha(wire(check_cli(launch,cwd,name,f))))
        for audited in (False, True):
            need(no_result(invoke(launch,cwd,"workspace",MODE,*f[3],audit=audited)), "LINUX_WINDOW_BOUNDARY")
        need(all(p.read_bytes()==b for p,b in zip(f[0],f[1])), "LINUX_INPUTS")
    need(not list(cwd.iterdir()), "LINUX_CALLER")
    return dict(status=LINUX, real_cli_cases=2, audit_no_bind_or_spawn=True,
                nonroot=True, ordered_review_sha256=digests, browser="not_run", formal_acceptance=False)


def denied(ui, url, where, method, form, forbidden, *, host=None, origin=None):
    c = HTTPConnection("127.0.0.1", urlsplit(url).port, timeout=10)
    try:
        headers = {}
        if host is not None:
            headers["Host"] = host
        if form is not None:
            headers.update(Origin=url[:-1] if origin is None else origin,
                           **{"Content-Type":"application/x-www-form-urlencoded"})
        probe = "DENIED_" + ("INDEX" if where == "/" else where[1:].upper())
        if host is not None:
            probe += "_HOST"
        if origin is not None:
            probe += "_ORIGIN"
        response = ui.http_response(c, "PRODUCT", probe, method, where,
                                    body=None if form is None else urlencode(form), headers=headers)
        raw = ui.http_body(response, 32769, "PRODUCT", probe)
        need(response.status==403 and 0<len(raw)<=32768 and
             response.getheader("Cache-Control")=="no-store, max-age=0" and
             not any(x.encode("utf-8") in raw for x in forbidden), "ROUTE_DENIAL")
    finally:
        c.close()


def install_old(archive, installer, cwd, root):
    need(sha(archive.read_bytes()) == PIN, "OLD_PIN")
    root.mkdir()
    need(document(invoke(installer,cwd,"init-workspace",root,profile=True),0,"OLD_INIT") ==
         {"status":"WORKSPACE_READY"}, "OLD_WORKSPACE")
    receipt = document(invoke(installer,cwd,"install",archive,"--sha256",PIN,"--workspace",root,profile=True),0,"OLD_INSTALL")
    label = "distillflow-personal-cloud@0.53.0"
    need(receipt["workspace_relative_path"]==label and receipt["sha256"]==PIN
         and receipt["status"]=="FILES_INSTALLED_NOT_EXECUTED", "OLD_RECEIPT")
    old = root / label
    need(json.loads((old/"SOURCE-PROVENANCE.json").read_bytes())["candidate_commit"]==BASE, "OLD_PROVENANCE")
    launch = old / "preview/launch.py"
    need(document(invoke(launch,cwd,"doctor"),0,"OLD_DOCTOR") ==
         {"status":"INSTALLED_SOURCE_CONSISTENT","scope":"INSTALLED_SOURCE_RECORD_ONLY"}, "OLD_HEALTH")
    return launch


def windows(ui, driver, installed, root, archive, installer, report):
    evidence = report["integer_workbench_062"] = {"status":"HOLD"}
    area = root / "integer-review-062"
    area.mkdir()
    cwd = area/"caller"
    cwd.mkdir()
    launch = installed/"preview/launch.py"
    old = install_old(archive,installer,cwd,area/"historical")
    principal_fixtures = tuple((case, fixture(area/case,case)) for case in ("match","miss"))
    fingerprints = []
    for case, f in principal_fixtures:
        files,sources,pins,args,oracle,candidate_pin,br,cr = f
        result = check_cli(launch,cwd,case,f)
        need(check_cli(old,cwd,case,f) == result and no_result(invoke(old,cwd,"workspace",MODE,*args),False),
             "OLD_WORKBENCH_MODE_ABSENT")
        frozen = ui.stamp(files[0].parent)
        fingerprints.append(sha(wire(result)))
        watch = (pins[0],candidate_pin,pins[1],pins[2],result["profile_sha256"])
        hidden = tuple(str(p) for p in files)+tuple(p.name for p in files)+("raise_score","scale_window","width * factor","score + 7")
        report["phase"]="INTEGER_"+case.upper()
        with ui.workspace(launch,cwd,integer_args=args) as (child,url,code):
            driver.call("POST","/url",{"url":url})
            before = driver.text("body")
            need(not any(v in before for v in (*watch,*hidden,code)), "UNPAIRED")
            _, form = ui.fetch_markup(url,"/",200)
            need(form.forms=={"/pair"}, "PAIR_ONLY")
            wrong = ("1" if code[0]=="0" else "0")+code[1:]
            denied(ui, url,"/pair","POST",{"code":wrong},(*watch,*hidden,code))
            denied(ui, url,"/pair","POST",{"code":code},(*watch,*hidden,code),origin="http://127.0.0.1:1")
            denied(ui, url,"/pair","POST",{"code":code},(*watch,*hidden,code),host="localhost:"+str(urlsplit(url).port))
            parked = files[0].with_name("parked-062.txt")
            files[0].rename(parked)
            try:
                need(not files[0].exists() and parked.read_bytes()==sources[0], "PATH_REMOVED")
                driver.call("POST",driver.element("#code")+"/value",{"text":code})
                driver.click("pair","配对")
                body = driver.text("body")
                need(not any(v in body for v in (*hidden, str(parked), parked.name,code))
                     and driver.element("#integer-proposal-review")
                     and driver.text("#integer-review-status")==result["status"], "VISIBLE_STATUS")
                for key,value in zip(("baseline","candidate","proposal","policy","profile"), watch):
                    need(driver.text("#integer-review-"+key+"-sha256")==value,"VISIBLE_DIGESTS")
                for key,expected_range in (("baseline",br),("candidate",cr)):
                    need(driver.text("#integer-review-"+key+"-range")==f"[{expected_range[0]}, {expected_range[1]})",
                         "VISIBLE_RANGE")
                    tally=result[key]["totals"]
                    need(driver.text("#integer-review-"+key+"-totals")==f"MATCH {tally['matched']} / MISMATCH {tally['mismatch']}",
                         "VISIBLE_TOTALS")
                expected = [(str(i),str(want),str(left),"MATCH" if left==want else "MISMATCH",
                             str(right),"MATCH" if right==want else "MISMATCH")
                            for i,(want,left,right) in enumerate(oracle,1)]
                actual = [tuple(driver.text(f"#integer-review-case-{i} td:nth-child({j})") for j in range(1,7))
                          for i in range(1,len(expected)+1)]
                need(actual==expected and driver.text("#integer-review-scope") ==
                     "仅这些用例。仅供审阅，不应用改动、不执行源码、未授权。", "VISIBLE_ORDERED_ROWS")
                forms = driver.call("POST","/elements",{"using":"css selector","value":"form"})
                inputs = driver.call("POST","/elements",{"using":"css selector","value":"input:not([type=hidden])"})
                need(len(forms)==1 and not inputs and driver.prop("form","action").endswith("/stop"), "STOP_ONLY")
                denied(ui, url,"/","GET",None,(*watch,*hidden,code))
                denied(ui, url,"/pair","POST",{"code":code},(*watch,*hidden,code))
                denied(ui, url,"/stop","POST",{"nonce":"0"*48},(*watch,*hidden,code))
                driver.click("stop","停止")
                stopped = driver.text("body")
                need("已停止" in stopped and not any(v in stopped for v in (*watch,*hidden,code)), "STOP_PAGE")
                ui.closed(child,url,0)
            finally:
                parked.rename(files[0])
        need(frozen==ui.stamp(files[0].parent) and not list(cwd.iterdir()), "INPUTS_CALLER")
    f=principal_fixtures[0][1]
    files,sources,pins,args,*_=f
    wrong_pin = [*args]; wrong_pin[3] = "0"*64
    duplicate = [*args]; duplicate[9]=duplicate[1]; duplicate[11]=duplicate[3]
    managed=area/"negative-managed"; managed.mkdir(); (managed/".handoff").mkdir()
    blocked=managed/"private-baseline.txt"; blocked.write_bytes(sources[0])
    forbidden_args=[*args]; forbidden_args[1]=str(blocked)
    impossible=area/"negative-late"; impossible.mkdir()
    # Baseline +7 remains known; candidate faults only on the second selected case.
    expression=impossible/"proposal.txt"; expression.write_bytes(wire({"before":"score + 7","after":"10 // (score - 3)"}))
    late=[*args]; late[5]=str(expression);late[7]=sha(expression.read_bytes())
    candidate_only=[*args]; candidate_only[4]="--candidate";candidate_only[6]="--candidate-sha256"
    for label, flags in (("PIN",wrong_pin),("DUPLICATE",duplicate),("MANAGED",forbidden_args),
                         ("LATE",late),("CANDIDATE",candidate_only),("MIX",[*args,"--half"])):
        need(no_result(invoke(launch,cwd,"workspace",MODE,*flags)), "NATIVE_REFUSAL_"+label)
    with ui.workspace(launch,cwd,integer_args=args) as (expired,url,_):
        since=monotonic()
        need(expired.wait(timeout=75)==2 and monotonic()-since>=20, "EXPIRED")
        ui.closed(expired,url,2)
    need(not list(cwd.iterdir()), "NO_PROJECT_EFFECT")
    evidence.update(status=PASS, reviewed_pairs=2, real_mismatch=True, baseline_mode_absent=True,
                    ordered_review_sha256=fingerprints, snapshot_after_source_moved=True, native_refusals=6,
                    redacted_no_listener_start_announced=True, browser="Firefox", expiry_and_stop=True,
                    auth_boundary="LOOPBACK_CAPABILITY", formal_acceptance=False, os_wide_telemetry=False)


if __name__ == "__main__":
    print(json.dumps(linux(*map(lambda x: Path(x).resolve(), sys.argv[1:])),sort_keys=True))
