"""024 ordinary Windows installed witness: visible W3C controls, independent FILE readback.
Run only inside the credentialed disposable fixture. No Selenium downloads, JS
injection, browser/driver logs, profile reuse, external navigation or product hooks.
"""
from contextlib import ExitStack, contextmanager, redirect_stderr, redirect_stdout
import ctypes
from hashlib import sha256
from http.client import HTTPConnection
import io
import json
import os
from pathlib import Path
from queue import Empty, Queue
import re
import socket
import subprocess
import sys
from threading import Thread
from unittest.mock import patch
from urllib.parse import urlencode, urlsplit

PACKAGE = "distillflow-personal-cloud@0.20.0"
PROJECT = "fixture-prepared-intent-022"
SOURCE = b"def bump(n):\n    return n - 1\n"
TASK_A = "Keep the public sample output unchanged."
TASK_B = "Increase the public sample output by one."
ELEMENT = "element-6066-11e4-a52e-4f735466cecf"
LOCAL = "127.0.0.1"
RUNTIME = {"SYSTEMROOT","WINDIR","SYSTEMDRIVE","TEMP","TMP","USERPROFILE","LOCALAPPDATA"}


class Held(Exception):
    pass


def need(value, reason):
    if not value:
        raise Held(reason)


def sha(data):
    return sha256(data).hexdigest()


def wire(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",",":"),
                      allow_nan=False).encode("utf-8")


def exact(raw):
    def unique(pairs):
        result = dict(pairs)
        need(len(result) == len(pairs), "DUPLICATE_KEY")
        return result
    return json.loads(raw, object_pairs_hook=unique)


def stamp(root):
    return {p.relative_to(root): (sha(p.read_bytes()), p.stat().st_mtime_ns) if p.is_file()
            else None for p in root.rglob("*")}


def lines(stream):
    queue = Queue()
    def pump():
        try:
            for _ in range(12):
                data = stream.readline(1024)
                if not data:
                    break
                queue.put(data.strip())
        finally:
            queue.put(None)
    Thread(target=pump, daemon=True).start()
    def read():
        try:
            item = queue.get(timeout=12)
        except Empty:
            raise Held("START_TIMEOUT") from None
        need(item is not None, "START_ENDED")
        return item.decode("ascii")
    return read


def stop_child(child):
    if child.poll() is None:
        child.terminate()
        child.wait(timeout=6)
    child.stdout.close()


class Browser:
    def __init__(self, port):
        self.port, self.prefix = port, ""

    def call(self, method, endpoint, data=None):
        # Fresh direct loopback connection. Never use proxy environment,
        # follow redirects, dump browser responses or put secrets into paths.
        connection = HTTPConnection(LOCAL, self.port, timeout=32)
        try:
            connection.request(method, self.prefix + endpoint,
                               body=wire(data) if data is not None else None,
                               headers={"Content-Type":"application/json; charset=utf-8"})
            result = connection.getresponse()
            need(result.status == 200, "DRIVER_RESPONSE_" + str(result.status))
            return exact(result.read(262144))["value"]
        finally:
            connection.close()

    def element(self, css):
        elem = self.call("POST", "/element", {"using":"css selector","value":css})[ELEMENT]
        need(re.fullmatch("[a-zA-Z0-9_.-]{1,240}",elem), "ELEMENT_ID")
        return "/element/" + elem

    def text(self, css):
        return self.call("GET", self.element(css) + "/text")

    def prop(self, css, name):
        return self.call("GET", self.element(css) + "/property/" + name)

    def click(self, key, label):
        target = self.element("#" + key)
        need(self.call("GET", target + "/text") == label and
             self.call("GET", target + "/enabled") is True, "VISIBLE_BUTTON")
        self.call("POST", target + "/click", {})


@contextmanager
def browser(root, report):
    report["phase"] = "BROWSER_AVAILABILITY"
    drive = Path(os.environ["SystemDrive"] + "\\")
    chrome = next((drive / base / "Google/Chrome/Application/chrome.exe"
                   for base in ("Program Files","Program Files (x86)")
                   if (drive / base / "Google/Chrome/Application/chrome.exe").is_file()), None)
    home = drive / "SeleniumWebDrivers/ChromeDriver"
    path = Path(os.getenv("CHROMEWEBDRIVER") or home)
    driver = path / "chromedriver.exe"
    need(chrome and chrome.resolve(strict=True) == chrome, "NO_PREINSTALLED_CHROME")
    need(driver.is_absolute() and driver.is_relative_to(drive) and driver.is_file()
         and driver.resolve(strict=True) == driver and not driver.is_relative_to(root)
         and not any((p / ".git").exists() for p in driver.parents), "NO_PREINSTALLED_DRIVER")
    profile = root / "browser"
    profile.mkdir()
    report["phase"] = "DRIVER_START"
    child = subprocess.Popen([str(driver), "--port=0"], cwd=root, stdin=subprocess.DEVNULL,
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    browser = None
    try:
        read = lines(child.stdout)
        for _ in range(10):
            found = re.fullmatch(r"ChromeDriver was started successfully on port (\d+)\.?", read())
            if found:
                break
        need(found and child.poll() is None and 1024 < int(found[1]) < 65536, "DRIVER_PORT")
        browser = Browser(int(found[1]))
        report["phase"] = "BROWSER_START"
        settings = {"binary":str(chrome),
                    "excludeSwitches":["disable-popup-blocking","ignore-certificate-errors"],
                    "args":["--headless=new","--remote-debugging-pipe","--window-size=1440,1400",
                            "--user-data-dir=" + str(profile),"--no-first-run","--no-default-browser-check",
                            "--disable-background-networking","--disable-component-update",
                            "--disable-sync","--disable-default-apps","--disable-extensions",
                            "--proxy-server=http://127.0.0.1:1","--proxy-bypass-list=127.0.0.1",
                            "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1"]}
        session = browser.call("POST", "/session", {"capabilities":{"alwaysMatch":{
            "browserName":"chrome","acceptInsecureCerts":False,"goog:chromeOptions":settings,
            "timeouts":{"pageLoad":28000,"implicit":750,"script":2000}}}})
        need(re.fullmatch(r"[a-zA-Z0-9-]{8,80}", session["sessionId"]), "DRIVER_SESSION")
        browser.prefix = "/session/" + session["sessionId"]
        caps = session["capabilities"]
        version = caps["browserVersion"]
        adapter = caps["chrome"]["chromedriverVersion"].split()[0]
        need(caps["browserName"] == "chrome" and caps["acceptInsecureCerts"] is False
             and all(re.fullmatch(r"\d+(?:\.\d+){3}", x) for x in (version, adapter))
             and version.split(".")[0] == adapter.split(".")[0], "UNMATCHED_BROWSER_DRIVER")
        report.update(chrome=version, chromedriver=adapter, transport="W3C_HEADLESS")
        yield browser
    finally:
        try:
            if browser is not None and browser.prefix:
                browser.call("DELETE", "")
        finally:
            stop_child(child)


@contextmanager
def workspace(launch, cwd):
    cwd.mkdir()
    child = subprocess.Popen([sys.executable, "-I", "-B", "-S", str(launch), "workspace"],
                             stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL, cwd=cwd,
                             env={k:v for k,v in os.environ.items() if k.upper() in RUNTIME})
    try:
        read = lines(child.stdout)
        url, pairing = read(), read()
        need(re.fullmatch(r"http://127\.0\.0\.1:\d{4,5}/",url)
             and 1024 < urlsplit(url).port < 65536
             and re.fullmatch(r"PAIR [0-9a-f]{16}", pairing), "LAUNCH_PROTOCOL")
        yield child, url, pairing[5:]
    finally:
        stop_child(child)


def denied(url, token):
    connection = HTTPConnection(LOCAL, urlsplit(url).port, timeout=8)
    try:
        connection.request("POST","/approve",body=urlencode({"nonce":token}),headers={
            "Origin":url[:-1],"Content-Type":"application/x-www-form-urlencoded"})
        response = connection.getresponse()
        raw = response.read(65536)
        need(response.status == 403 and all(x.encode() not in raw for x in
             (TASK_A, TASK_B, token, "request_utf8")), "UNPAIRED_OR_REPLAY")
    finally:
        connection.close()


def closed(child, url, status):
    need(child.wait(timeout=10) == status, "WORKSPACE_EXIT")
    with socket.socket() as probe:
        probe.settimeout(2)
        need(probe.connect_ex((LOCAL,urlsplit(url).port)) != 0, "LISTENER_NOT_RELEASED")


def actual_prepared(home, file_personal, local_context):
    source = home / "source" / "main.py"
    work = home / "work"
    spec = work / "edit-spec.json"
    raw = spec.read_bytes()
    doc = exact(raw)
    need(source.read_bytes() == SOURCE and doc["task"] == TASK_A and
         doc["symbol"] == "bump" and doc["target"] == "main.py" and not doc["required"]
         and tuple(doc["files"]) == ("main.py",), "PREPARED_SPEC")
    attempt = exact((work / "intake-attempt.json").read_bytes())
    item = doc["files"]["main.py"]
    installation = file_personal.FileInstallation(**attempt["installation"])
    native = file_personal.FilePersonal(installation, project_id=PROJECT, principal_id="operator",
                                       mode=file_personal.FileMode.RECOVERY)
    proof = native.reconcile(attempt["file_task_id"])
    need(attempt["installation"] == doc["installation"] and attempt["authorized_dispatch"] is False
         and proof["status"] == "DELIVERED" and proof["receipt"]["actual_sha256"] == sha(SOURCE)
         and proof["receipt"]["actual_bytes"] == 30 and proof["receipt_sha256"] == item["receipt_sha256"],
         "NATIVE_FILE_RECEIPT")
    entry = local_context.LocalEntry("main.py", local_context.LocalVersion.from_delivery(item))
    catalog = local_context.manifest_sha256(installation, (entry,))
    # These are independent test oracles, never entered in the browser or supplied
    # to the installed service. Only the separate direct B guard receives them.
    intent = sha(wire({"domain":"DistillFlow.OfflineEditIntent/1","manifest_sha256":catalog,
                       "task_utf8_sha256":sha(TASK_A.encode()),"symbol":"bump",
                       "target":"main.py","required":[]}))
    return spec, raw, catalog, intent, proof["receipt_sha256"]


def replace_task(spec, raw):
    a = wire(TASK_A)
    need(raw.count(a) == 1, "A_LITERAL")
    b = raw.replace(a, wire(TASK_B), 1)
    need(exact(b) == dict(exact(raw),task=TASK_B), "TASK_ONLY")
    # Isolated second test session; the successful A session is never edited.
    spec.write_bytes(b)
    need(spec.read_bytes() == b, "CONTROL_READBACK")


def direct_guard(edit_cli, spec, manifest, intent, target):
    # Separate from the browser run: observe early refusal at the installed
    # preview entry, not system-wide telemetry of an uninstrumented process.
    with ExitStack() as stack:
        spies = [stack.enter_context(patch.object(obj, attr,
                 side_effect=AssertionError("late operation"))) for obj,attr in (
                    (edit_cli,"FilePersonal"),(edit_cli.LocalContext,"open"),
                    (edit_cli,"CodeEdit"),(edit_cli,"DeepSeek"),(edit_cli,"check_task"))]
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            rc = edit_cli.main(["preview","--spec",str(spec),"--manifest-sha256",manifest,
                                "--expected-edit-intent-sha256",intent,"--out",str(target)])
        need(rc == 2 and not stdout.getvalue() and
             wire(exact(stderr.getvalue())) == wire({"status":"HOLD","authorized_dispatch":False,
                                                      "error":"EDIT_INTENT_PIN_UNAVAILABLE"})
             and not target.exists() and not any(spy.call_count for spy in spies), "B_LATE_FILE")


def visible_request(driver, path, catalog, report):
    raw = path.read_bytes()
    doc = exact(raw)
    request = doc["request_utf8"]
    messages = exact(request)["messages"]
    content = messages[0]["content"]
    need(len(messages) == 1 and messages[0]["role"] == "user" and content.count(TASK_A) == 1
         and "--- Task ---\n" + TASK_A + "\nEdit only the body of top-level function bump in main.py."
             in content and TASK_B not in content and
         doc["request_sha256"] == sha(request.encode("utf-8")) and doc["manifest_sha256"] == catalog
         and doc["source_sha256"] == sha(SOURCE) and doc["selection"] == [["main.py",0,30]]
         and doc["target"] == "main.py", "PREVIEW_ARTIFACT")
    need(driver.prop("#request","textContent") == request and driver.text("#request") == request
         and "未发送" in driver.text("body"), "VISIBLE_REQUEST")
    report.update(actual_preview_sha256=sha(raw), request_sha256=sha(request.encode("utf-8")),
                  visible_exact_request=True, unsent_label=True)


def visit(driver, installed, cwd, case, modules, report):
    edit_cli, file_personal, local_context = modules
    report["phase"] = case + "_LAUNCH"
    with workspace(installed / "preview/launch.py", cwd) as (child, url, code):
        report["phase"] = case + "_UNPAIRED"
        driver.call("POST","/url",{"url":url})
        roots = list(cwd.glob("df24-*"))
        need(len(roots) == 1 and roots[0].is_dir(), "SESSION_ROOT")
        home = roots[0]
        work, originals, target = home / "work", home / "source", home / "evidence/preview.json"

        def empty():
            need(not work.exists() and not target.exists() and not (originals / "main.py").exists(),
                 "EARLY_BUSINESS_EFFECT")
        empty()
        need(driver.call("GET","/url") == url and TASK_A not in driver.text("body")
             and not driver.call("POST","/elements",{"using":"css selector",
                                 "value":"#approve,#preview,#request,input[name=nonce]"}), "PAIR_ONLY")
        denied(url,"0"*48)
        empty()
        report["phase"] = case + "_PAIR"
        driver.call("POST",driver.element("#code") + "/value",{"text":code})
        driver.click("pair","配对")
        rendered = driver.text("body")
        need(all(x in rendered for x in (TASK_A,"main.py","30 B","bump",PROJECT,sha(SOURCE),"本地"))
             and code not in rendered, "FIRST_PANEL")
        empty()
        nonce = driver.prop("form[action='/approve'] input[name=nonce]", "value")
        need(re.fullmatch(r"[0-9a-f]{48}",nonce) and nonce not in rendered, "APPROVE_FORM")
        report["phase"] = case + "_APPROVE"
        driver.click("approve","批准本地快照")
        need(not target.exists() and driver.text("#preview") == "核对并预览", "APPROVAL_BOUNDARY")
        report["phase"] = case + "_FILE"
        spec, raw, catalog, intent, digest = actual_prepared(home,file_personal,local_context)
        report[case + "_file_receipt_sha256"] = digest
        previous = stamp(work), stamp(originals)
        denied(url,nonce)
        need(previous == (stamp(work),stamp(originals)) and not target.exists(), "REPLAY_MUTATION")
        if case == "B":
            replace_task(spec, raw)
            previous = stamp(work), stamp(originals)
        report["phase"] = case + "_PREVIEW"
        driver.click("preview","核对并预览")
        if case == "A":
            visible_request(driver, target, catalog, report)
            report["phase"] = "A_STOP"
            driver.click("stop","停止")
            need("已停止" in driver.text("body") and TASK_A not in driver.text("body"), "STOP_SCREEN")
            closed(child,url,0)
            report.update(visible_pair=True, visible_approvals=2, explicit_start=1,
                          unpaired_and_replay_denied=True, before_approval_no_snapshot=True,
                          handoffs_A={"spec_path":[1,0],"digests":[2,0]}, stopped_and_released=True)
        else:
            body = driver.text("body")
            need("HOLD" in body and TASK_A not in body and TASK_B not in body and not target.exists(),
                 "B_SCREEN_OR_OUTPUT")
            closed(child,url,2)
            report["phase"] = "B_GUARD"
            direct_guard(edit_cli, spec, catalog, intent, target)
            report.update(task_only_B=True, no_B_preview=True, separate_direct_B_guard_late_calls=0,
                          process_wide_file_telemetry="not_measured")
        need(previous == (stamp(work),stamp(originals)), "UNEXPECTED_STORE_CHANGE")


def main(stage, scratch, commit, pin, report):
    need(sys.platform == "win32" and sys.flags.isolated and sys.flags.no_site
         and sys.dont_write_bytecode and not ctypes.windll.shell32.IsUserAnAdmin(), "WINDOWS_USER")
    stage, scratch = Path(stage).resolve(strict=True), Path(scratch).resolve(strict=True)
    need(stage.name == PACKAGE and Path.cwd() == scratch and not scratch.is_relative_to(stage)
         and not any((p/".git").exists() for p in (scratch,*scratch.parents)), "FIXTURE_ROOT")
    info = exact((stage / "bundle-manifest.json").read_bytes())
    need(info["sha256"] == pin and info["workspace_relative_path"] == PACKAGE
         and info["status"] == "FILES_INSTALLED_NOT_EXECUTED"
         and exact((stage/"SOURCE-PROVENANCE.json").read_bytes())["candidate_commit"] == commit,
         "INSTALL_PIN")
    for name, digest in info["package"]["files"].items():
        path = stage / name
        need(path.resolve(strict=True) == path and sha(path.read_bytes()) == digest, "INSTALL_MEMBER")
    original = stamp(stage)
    sys.path.insert(0,str(stage))
    try:
        from distillflow import edit_cli, file_personal, local_context
    finally:
        sys.path.pop(0)
    modules = edit_cli, file_personal, local_context
    for module in modules:
        leaf = module.__name__.rsplit(".",1)[1] + ".py"
        need(Path(module.__file__).resolve(strict=True) == stage / "distillflow" / leaf, "IMPORT_MEMBER")
    report.update(candidate_commit=commit,bundle_sha256=pin,package=PACKAGE,source_sha256=sha(SOURCE))
    root = scratch / "UI"
    root.mkdir()
    with browser(root,report) as visual:
        visit(visual,stage,root/"A","A",modules,report)
        frozen = stamp(root/"A")
        visit(visual,stage,root/"B","B",modules,report)
        need(stamp(root/"A") == frozen, "A_MODIFIED")
    need(original == stamp(stage), "INSTALL_MODIFIED")
    report.update(status="INSTALLED_W12_BROWSER_PREVIEW_PASS",phase="COMPLETE")


if __name__ == "__main__":
    report = {"phase":"SETUP","status":"HOLD"}
    try:
        main(*sys.argv[1:], report)
    except Exception as exc:
        detail = str(exc) if isinstance(exc,Held) else type(exc).__name__.upper()
        report["reason"] = "WORKSPACE_" + report["phase"] + "_" + detail
    print(json.dumps(report,sort_keys=True))
    raise SystemExit(0 if report["status"] == "INSTALLED_W12_BROWSER_PREVIEW_PASS" else 2)
