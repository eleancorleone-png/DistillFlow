"""081 installed Firefox and Linux refusal witness. Public synthetic data only."""
from contextlib import contextmanager, redirect_stdout
import ctypes
import io
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
from time import monotonic
from urllib.parse import urlencode, urlsplit

HERE = Path(__file__).parent
OLD = runpy.run_path(str(HERE / "check_personal_cloud_integer_workbench_062.py"))
BOUND = runpy.run_path(str(HERE / "check_personal_cloud_task_bound_integer_verdict_078.py"))
UI = runpy.run_path(str(HERE / "check_personal_cloud_workspace_preview.py")) if os.name == "nt" else None
PASS = "INSTALLED_TASK_BOUND_INTEGER_VIEW_PASS_081"
HOLD = b"WORKSPACE_INTEGER_REVIEW_HOLD"
MODE = "--review-task-bound-integer-proposal"
TRACE = b"WITNESS_081 "
sha, wire = OLD["sha"], OLD["wire"]


def need(ok, label):
    if not ok:
        raise RuntimeError("BOUND_VIEW_081_" + label)


# Presence of a raw string in argv is not a path operation. Count audited
# selected-path entry/open/read/evaluation plus raw Path constructors and
# common metadata operations in both launcher processes.
EXTRA = r"""
from pathlib import PurePath as _w_pure
_w_extra = []
_w_constructor = _w_pure.__new__
def _w_path_ctor(cls, *parts, **kw):
    for value in parts:
        if isinstance(value, str) and value in _w_raw:
            _w_extra.append("construct")
    return _w_constructor(cls, *parts, **kw)
_w_pure.__new__ = staticmethod(_w_path_ctor)
def _w_wrap(name, original):
    def watched(path, *args, **kw):
        if isinstance(path, (str, bytes, _w_os.PathLike)) and \
                _w_os.path.normcase(_w_os.fsdecode(path)) in _w_raw_keys:
            _w_extra.append(name)
        return original(path, *args, **kw)
    return watched
_w_raw = {p for p, _ in _w_verification_paths}
_w_raw_keys = {_w_os.path.normcase(p) for p in _w_raw}
for _w_op in ("stat", "lstat", "readlink", "listdir", "scandir", "_getfinalpathname",
              "_getfullpathname", "_path_exists", "_path_isfile"):
    if hasattr(_w_os, _w_op):
        setattr(_w_os, _w_op, _w_wrap(_w_op, getattr(_w_os, _w_op)))
    if hasattr(_w_os.path, _w_op):
        setattr(_w_os.path, _w_op, _w_wrap(_w_op, getattr(_w_os.path, _w_op)))
_w_events = []
def _w_audit(event, args):
    if event == "socket.bind":
        _w_events.append(event)
_w_sys.addaudithook(_w_audit)
@_w_exit.register
def _w_081_report():
    _w_sys.stderr.write("WITNESS_081 " + _w_json.dumps(
        {"role_path_ops": _w_extra, "bind": _w_events}) + "\n")
"""
ENTRY = r"""
import json
import runpy
import subprocess
import sys
tracer, extra, paths, launcher, *args = sys.argv[1:]
header = "_w_verification_paths = " + repr(json.loads(paths)) + "\n_w_drift_source = None\n"
code = header + tracer + "\n" + extra + "\n"
run = subprocess.run
def wrapped(command, **kw):
    assert command[1:5] == ["-I", "-B", "-S", "-c"]
    return run([*command[:5], code + command[5], *command[6:]], **kw)
exec(code)
subprocess.run = wrapped
sys.argv = [launcher, *args]
runpy.run_path(launcher, run_name="__main__")
"""


def refusal(run):
    return run.returncode == 2 and not run.stdout and run.stderr.strip() == HOLD


def clean_launch(launch, cwd, args, *, tracked=None):
    prefix = []
    if tracked is not None:
        prefix = ["-c", ENTRY, BOUND["TRACER"], EXTRA, json.dumps(tracked)]
    env = {k:v for k,v in os.environ.items() if k.upper() in
           {"SYSTEMROOT", "WINDIR", "SYSTEMDRIVE", "TEMP", "TMP", "USERPROFILE", "LOCALAPPDATA"}}
    return subprocess.run([sys.executable, "-I", "-B", "-S", *prefix, str(launch),
                           "workspace", MODE, *args], cwd=cwd, env=env,
                          stdin=subprocess.DEVNULL, capture_output=True, timeout=20)


def denied_launch(launch, cwd, args, files):
    direct = clean_launch(launch, cwd, args)
    need(refusal(direct), "UNINSTRUMENTED_REFUSAL")
    tracked = list(zip(map(str, files), BOUND["ROLES"]))
    observed = clean_launch(launch, cwd, args, tracked=tracked)
    need(observed.returncode == direct.returncode and observed.stdout == direct.stdout,
         "TRACER_EXIT")
    stderr = []
    count = {}
    for line in observed.stderr.splitlines():
        if line.startswith(TRACE):
            need(json.loads(line[len(TRACE):]) == dict(role_path_ops=[], bind=[]), "PATH_OR_BIND")
            count["view"] = count.get("view", 0) + 1
        elif line.startswith(BOUND["TRACE_PREFIX"].encode()):
            need(json.loads(line.split(b" ", 1)[1]) == dict(paths=[], reads=[], opens=[],
                     evaluation=0, drift_injected=False), "SELECT_OR_READ_OR_EVAL")
            count["verdict"] = count.get("verdict", 0) + 1
        else:
            stderr.append(line)
    need(b"\n".join(stderr) == HOLD and count.get("view") == count.get("verdict")
         and count.get("view", 0) in (1, 2), "TRACER_REPORT")
    return count["view"]


@contextmanager
def live(launch, cwd, args):
    child = subprocess.Popen([sys.executable, "-I", "-B", "-S", str(launch), "workspace", MODE, *args],
                             stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, bufsize=0,
                             stderr=subprocess.DEVNULL, cwd=cwd,
                             env={k:v for k,v in os.environ.items() if k.upper() in UI["RUNTIME"]})
    try:
        read = UI["lines"](child.stdout)
        url, pairing = read(), read()
        need(re.fullmatch(r"http://127\.0\.0\.1:\d{4,5}/", url)
             and 1024 < urlsplit(url).port < 65536
             and re.fullmatch(r"PAIR [0-9a-f]{16}", pairing), "PAIR_PROTOCOL")
        yield child, url, pairing[5:]
    finally:
        need(UI["stop_child"](child), "SERVER_TREE_CLEANUP")


def http_redacted(url, method, endpoint, status, secret, payload=None):
    http = HTTPConnection("127.0.0.1", urlsplit(url).port, timeout=10)
    try:
        headers = {} if payload is None else {"Origin": url[:-1],
                   "Content-Type": "application/x-www-form-urlencoded"}
        http.request(method, endpoint, None if payload is None else urlencode(payload), headers)
        response = http.getresponse()
        body = response.read(32769)
        head = repr(response.getheaders()).encode("utf-8")
        need(response.status == status and 0 < len(body) <= 32768
             and response.getheader("Cache-Control") == "no-store, max-age=0"
             and not any(v.encode("utf-8") in part for v in secret for part in (body, head))
             and b"integer-review-case-" not in body and b"integer-review-status" not in body,
             "REDACTED_HTTP")
    finally:
        http.close()


def check_rows(driver, record, oracle):
    expected = [(str(i), str(want), str(left), "MATCH" if left == want else "MISMATCH",
                 str(right), "MATCH" if right == want else "MISMATCH")
                for i,(want,left,right) in enumerate(oracle, 1)]
    need(driver.text("#integer-review-status") == record["status"], "ROW_STATUS")
    actual = [tuple(driver.text(f"#integer-review-case-{i} td:nth-child({j})") for j in range(1, 7))
              for i in range(1,len(expected)+1)]
    elems = driver.call("POST", "/elements", {"using":"css selector", "value":"tr[id^=integer-review-case-]"})
    need(actual == expected and len(elems) == len(expected), "ALL_ORDERED_ROWS")


def task_args(task):
    return ["--task-file", str(task), "--task-sha256", sha(task.read_bytes())]


def prepared(launch, cwd, task, fixture, case):
    files, _, pins, args, oracle, *_ = fixture
    t = task_args(task)
    p = [arg for name, value in zip(BOUND["ROLES"], pins) for arg in ("--"+name+"-sha256", value)]
    invoke, doc = OLD["invoke"], OLD["document"]
    preview = doc(invoke(launch, cwd, "integer-data-review", "--binding-preview", *t, *p), 0, "PREVIEW")
    w06 = doc(invoke(launch, cwd, "task-intent-prepare", "--file", str(task), "--sha256", t[-1]), 0, "W06")
    binding = dict(domain=BOUND["DOM"], task_source_sha256=t[-1],
                   task_request_sha256=w06["instruction_request"]["sha256"],
                   verification_roles=list(map(list, zip(BOUND["ROLES"], pins))))
    bpin = sha(wire(binding))
    need(preview == dict(BOUND["FLAGS"], status="BINDING_PREVIEW", binding=binding,
                         binding_sha256=bpin), "INDEPENDENT_BINDING")
    opts = [*t, "--expected-binding-sha256", bpin, *args]
    verdict = doc(invoke(launch, cwd, "integer-data-review", "--bound-evaluate", *opts),
                  0 if case=="match" else 3, "CLI_078")
    expected = [dict(number=i, expected=want,
                     baseline=BOUND["H"]["observation"](left, want),
                     candidate=BOUND["H"]["observation"](right, want))
                for i,(want,left,right) in enumerate(oracle,1)]
    need(verdict == dict(OLD["check_cli"](launch,cwd,case,fixture),
                         binding=binding,binding_sha256=bpin) and verdict["cases"] == expected,
         "TYPED_078_AND_062_PARITY")
    return opts, verdict


def pair(driver, code):
    driver.call("POST", driver.element("#code")+"/value", {"text":code})
    driver.click("pair", "配对")


def forms_stop(driver):
    forms = driver.call("POST", "/elements", {"using":"css selector", "value":"form"})
    need(len(forms) == 1 and driver.prop("form", "action").endswith("/stop"), "STOP_ONLY")


def verify(mode, installed, scratch):
    platform = "windows" if mode == "--windows" else "linux"
    if platform == "windows":
        need(os.name == "nt" and not ctypes.windll.shell32.IsUserAnAdmin(), "ORDINARY_WINDOWS")
    else:
        need(mode == "--linux" and sys.platform.startswith("linux") and os.geteuid()!=0, "NONROOT_LINUX")
    root = scratch/"bound-view-081"
    root.mkdir(mode=0o700)
    cwd = root/"caller"
    cwd.mkdir(mode=0o700)
    task, modified, ambiguous = [root/p for p in ("selected-task.txt","changed-task.txt","unclear-task.txt")]
    goal = b"Goal: Compare OrchardMarker081 synthetic arithmetic.\n"
    task.write_bytes(goal + b"Requirement: Preserve both case orders.\n")
    modified.write_bytes(goal + b"Requirement: Reverse the case order.\n")
    ambiguous.write_bytes(goal + b"Ambiguity: Which case order should be displayed?\n")
    launch = installed/"preview"/"launch.py"
    fixture = {case: OLD["fixture"](root/case,case) for case in ("match", "miss")}
    entries = {case: prepared(launch,cwd,task,f,case) for case,f in fixture.items()}
    retained = entries["match"][0]
    f = fixture["match"]
    different_policy = root/"changed-policy.json"
    doc = json.loads(f[0][2].read_bytes())
    doc["cases"][1]["expected"] += 1
    raw = wire(doc)
    different_policy.write_bytes(raw)
    rewrite = dict(zip(retained[::2], retained[1::2]))
    changed_policy = dict(rewrite, **{"--policy":str(different_policy), "--policy-sha256":sha(raw)})
    flatten = lambda values: [v for item in values.items() for v in item]
    cases = {
        "changed_constraint": ([*task_args(modified), *retained[4:]], f[0]),
        "repinned_policy": (flatten(changed_policy), (*f[0][:2],different_policy)),
        "wrong_binding": (flatten(dict(rewrite, **{"--expected-binding-sha256":"0"*64})),f[0]),
        "malformed_binding": (flatten(dict(rewrite, **{"--expected-binding-sha256":"bad"})),f[0]),
        "clarify": ([*task_args(ambiguous), *retained[4:]],f[0]),
    }
    cleared = OLD["document"](OLD["invoke"](launch,cwd,"task-intent-prepare","--file",str(ambiguous),
                                "--sha256",sha(ambiguous.read_bytes())),2,"CLARIFICATION_CONTROL")
    need(cleared["status"] == "CLARIFY", "CLARIFICATION_CONTROL")
    frozen = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
    report = dict(status="HOLD", platform=platform, formal_acceptance=False)
    report["ordered_verdict_sha256"] = [sha(wire(result)) for _,result in entries.values()]
    if platform == "linux":
        report["refusal_boundary_processes"] = {case:denied_launch(launch,cwd,opts,fixture[case][0])
                                                  for case,(opts,_) in entries.items()}
        # Keep the released 078 installed witness intact, including its own
        # former stable-read/refusal controls; do not reinstall its old ZIP.
        output = io.StringIO()
        with redirect_stdout(output):
            BOUND["verify"](installed, root)
        old_evidence = json.loads(output.getvalue())
        need(old_evidence["status"] == BOUND["PASS"], "UNCHANGED_078_WITNESS")
        report.update(new_mode_no_bind=True, independently_generated=True,
                      old_078_projection_preserved=True, old_078_status=old_evidence["status"])
    else:
        report["refusal_boundary_processes"] = {name:denied_launch(launch,cwd,opts,files)
                                                  for name,(opts,files) in cases.items()}
        with UI["browser"](root, report) as driver:
            for case,(opts,verdict) in entries.items():
                f = fixture[case]
                binding = verdict["binding"]
                values = {"binding-sha256":verdict["binding_sha256"],
                          "task-source-sha256":binding["task_source_sha256"],
                          "task-request-sha256":binding["task_request_sha256"]}
                values.update({"binding-"+role+"-sha256":pin for role,pin in binding["verification_roles"]})
                private = [str(task), task.name, "OrchardMarker081", *(str(p) for p in f[0]), *(p.name for p in f[0])]
                with live(launch,cwd,opts) as (child,url,code):
                    secret = [*private,*values.values(),code,verdict["status"]]
                    driver.call("POST","/url",{"url":url})
                    need(not any(s in driver.text("body") for s in secret), "UNPAIRED_BROWSER")
                    http_redacted(url,"GET","/",200,secret)
                    wrong = ("1" if code[0]=="0" else "0")+code[1:]
                    http_redacted(url,"POST","/pair",403,secret,{"code":wrong})
                    pair(driver,code)
                    need(all(driver.text("#integer-review-"+key)==value for key,value in values.items())
                         and not any(x in driver.text("body") for x in private), "VISIBLE_BINDING_ONLY")
                    check_rows(driver,verdict,f[4])
                    forms_stop(driver)
                    http_redacted(url,"GET","/",403,secret)
                    http_redacted(url,"POST","/pair",403,secret,{"code":code})
                    if case=="match":
                        driver.click("stop","停止")
                        body = driver.text("body")
                        need("已停止" in body and not any(v in body for v in secret), "STOP_REDACTION")
                        UI["closed"](child,url,0)
                    else:
                        since = monotonic()
                        need(child.wait(timeout=75)==2 and monotonic()-since>=20, "PAIRED_EXPIRY")
                        UI["closed"](child,url,2)
            f = fixture["match"]
            with UI["workspace"](launch,cwd,integer_args=f[3]) as (child,url,code):
                driver.call("POST","/url",{"url":url})
                pair(driver, code)
                old = OLD["check_cli"](launch,cwd,"match",f)
                check_rows(driver,old,f[4])
                need(not driver.call("POST","/elements",{"using":"css selector","value":"#integer-review-binding-sha256"}),
                     "LEGACY_VIEW_UNBOUND")
                driver.click("stop","停止")
                UI["closed"](child,url,0)
        need(report.get("driver_cleanup") in {"SESSION_DELETED_TREE_STOPPED","TREE_STOPPED"}, "BROWSER_CLEANUP")
        report.update(ordinary_user=True, paired_matches=2, redacted_http=True,
                      paired_expiry=True, stopped=True, legacy_062_smoke=True)
    need(not list(cwd.iterdir()) and all(p.read_bytes()==raw for p,raw in frozen.items()), "INPUTS_AND_CALLER")
    report.update(status=PASS, exact_cli_type_and_order=True, no_os_wide_telemetry=True)
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    mode, installed, scratch = sys.argv[1:]
    verify(mode, Path(installed).resolve(strict=True), Path(scratch).resolve(strict=True))
