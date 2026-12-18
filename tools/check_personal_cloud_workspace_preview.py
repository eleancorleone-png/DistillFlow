"""024 ordinary Windows installed witness: visible W3C controls, independent FILE readback.
Run only inside the credentialed disposable fixture. No Selenium downloads, JS
injection, browser/driver logs, profile reuse, external navigation or product hooks.
"""
from contextlib import ExitStack, contextmanager, redirect_stderr, redirect_stdout
import ctypes
from html.parser import HTMLParser
from hashlib import sha256
from http.client import HTTPConnection, HTTPException
import io
import json
import os
from pathlib import Path
from time import monotonic
from queue import Empty, Queue
import re
import socket
import subprocess
import sys
from threading import Thread
from unittest.mock import patch
from urllib.parse import urlencode, urlsplit

PACKAGE = "distillflow-personal-cloud@0.66.0"
PROJECT = "fixture-prepared-intent-022"
SOURCE = b"def bump(n):\n    return n - 1\n"
TASK_A = "Keep the public sample output unchanged."
TASK_B = "Increase the public sample output by one."
ELEMENT = "element-6066-11e4-a52e-4f735466cecf"
LOCAL = "127.0.0.1"
RUNTIME = {"SYSTEMROOT","WINDIR","SYSTEMDRIVE","TEMP","TMP","USERPROFILE","LOCALAPPDATA"}


class Held(Exception):
    pass



class TransportHeld(Held):
    def __init__(self, channel, probe, stage, exc):
        super().__init__(type(exc).__name__.upper())
        self.evidence = dict(channel=channel, probe=probe, stage=stage)
        for key in ("errno", "winerror"):
            code = getattr(exc, key, None)
            if type(code) is int and 0 <= code <= 65535:
                self.evidence[key] = code


def http_response(connection, channel, probe, method, endpoint, **kw):
    stage = "connect"
    try:
        connection.connect()
        stage = "write"
        connection.request(method, endpoint, **kw)
        stage = "read_head"
        return connection.getresponse()
    except (OSError, HTTPException) as exc:
        raise TransportHeld(channel, probe, stage, exc) from None


def http_body(response, limit, channel, probe):
    try:
        return response.read(limit)
    except (OSError, HTTPException) as exc:
        raise TransportHeld(channel, probe, "read_body", exc) from None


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
                    return
                queue.put(data.strip())
            # Prevent noisy child output from blocking a started process.
            # Never queue or print anything else.
            while stream.read(4096):
                pass
        except (OSError, ValueError):
            pass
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
    # Stop the known fixture-owned tree before terminating its root. A
    # new-session HTTP timeout can occur after the driver has spawned Firefox.
    tree_clean = True
    if child.poll() is None:
        taskkill = Path(os.environ["SystemRoot"]) / "System32" / "taskkill.exe"
        try:
            result = subprocess.run([str(taskkill), "/PID", str(child.pid), "/T", "/F"],
                                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL, timeout=5, check=False)
            tree_clean = result.returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            tree_clean = False
        if child.poll() is None:
            child.terminate()
        child.wait(timeout=6)
    child.stdout.close()
    return tree_clean


def webdriver_failure(payload):
    # Use only local driver startup replies to classify. Do not emit messages,
    # process arguments, profiles, URLs, port numbers or browser content.
    if not isinstance(payload, dict):
        return "UNCLASSIFIED_DRIVER_ERROR"
    message = payload.get("message")
    message = message.lower() if isinstance(message, str) else ""
    markers = (
        ("FIREFOX_NATIVE_LAUNCH_DENIED", ("access is denied","permission denied",
                                           "failed to start browser")),
        ("FIREFOX_EXITED_ON_START", ("process unexpectedly closed","browser process has stopped")),
        ("PROFILE_SETUP_FAILED", ("profile cannot","create profile","profile is in use")),
        ("DRIVER_STARTUP_TIMED_OUT", ("timed out","timeout")),
        ("MARIONETTE_UNAVAILABLE", ("marionette","failed to decode response")),
        ("REJECTED_BROWSER_CAPABILITIES", ("cannot parse capability","invalid argument")),
    )
    return next((reason for reason, fragments in markers if any(f in message for f in fragments)),
                "UNCLASSIFIED_DRIVER_ERROR")


class Browser:
    def __init__(self, port):
        self.port, self.prefix = port, ""

    def call(self, method, endpoint, data=None, *, timeout=32, startup=False):
        # Fresh direct loopback connection. Never use proxy environment,
        # follow redirects, dump browser responses or put secrets into paths.
        connection = HTTPConnection(LOCAL, self.port, timeout=timeout)
        try:
            result = http_response(connection, "DRIVER", "WEBDRIVER", method, self.prefix + endpoint,
                                   body=wire(data) if data is not None else None,
                                   headers={"Content-Type":"application/json; charset=utf-8"})
            if result.status == 200:
                return exact(http_body(result, 262144, "DRIVER", "WEBDRIVER"))["value"]
            if startup:
                try:
                    code = webdriver_failure(exact(result.read(32768)).get("value"))
                except (ValueError, AttributeError, Held):
                    code = "INVALID_DRIVER_STARTUP_REPLY"
                raise Held(code)
            raise Held("DRIVER_RESPONSE_" + str(result.status))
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
    firefox = next((drive / base / "Mozilla Firefox/firefox.exe"
                    for base in ("Program Files","Program Files (x86)")
                    if (drive / base / "Mozilla Firefox/firefox.exe").is_file()), None)
    home = drive / "SeleniumWebDrivers/GeckoDriver"
    path = Path(os.getenv("GECKOWEBDRIVER") or home)
    driver = path / "geckodriver.exe"
    need(firefox and firefox.resolve(strict=True) == firefox, "NO_PREINSTALLED_FIREFOX")
    need(driver.is_absolute() and driver.is_relative_to(drive) and driver.is_file()
         and driver.resolve(strict=True) == driver and not driver.is_relative_to(root)
         and not any((p / ".git").exists() for p in driver.parents), "NO_PREINSTALLED_DRIVER")
    probe = subprocess.run([str(driver),"--version"], cwd=root, stdin=subprocess.DEVNULL,
                           capture_output=True, timeout=5, check=False)
    banner = re.match(rb"geckodriver (\d+\.\d+\.\d+)(?: |[\r\n])", probe.stdout)
    need(probe.returncode == 0 and banner, "DRIVER_VERSION_UNAVAILABLE")
    adapter = banner[1].decode("ascii")
    need(tuple(map(int,adapter.split("."))) >= (0,37,1), "DRIVER_VERSION_UNSUPPORTED")
    report["driver_banner_version"] = adapter

    profile_parent = root / "browser"
    profile_parent.mkdir()
    browser_env = dict(os.environ, TEMP=str(profile_parent), TMP=str(profile_parent))
    report["phase"] = "DRIVER_START"
    child = subprocess.Popen([str(driver), "--host", LOCAL, "--port", "0",
                              "--marionette-host", LOCAL, "--profile-root", str(profile_parent)],
                             cwd=root, stdin=subprocess.DEVNULL, bufsize=0,
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=browser_env)
    browser = None
    try:
        read = lines(child.stdout)
        start_deadline = monotonic() + 18
        for _ in range(10):
            line = read()
            need(monotonic() <= start_deadline, "DRIVER_START_DEADLINE")
            found = re.search(r"(?:^|\s)Listening on 127\.0\.0\.1:(\d+)$", line)
            if found:
                break
        need(found and child.poll() is None and 1024 < int(found[1]) < 65536, "DRIVER_PORT")
        browser = Browser(int(found[1]))
        report["phase"] = "BROWSER_START"
        settings = {"binary":str(firefox), "args":["-headless"],
                    "prefs":{"network.proxy.type":1,"network.proxy.http":LOCAL,
                             "network.proxy.http_port":1,"network.proxy.ssl":LOCAL,
                             "network.proxy.ssl_port":1,"network.proxy.socks":LOCAL,
                             "network.proxy.socks_port":1,"network.proxy.socks_remote_dns":True,
                             "network.proxy.no_proxies_on":LOCAL,"network.trr.mode":5,
                             "network.dns.disablePrefetch":True,"network.prefetch-next":False,
                             "network.http.speculative-parallel-limit":0,
                             "network.captive-portal-service.enabled":False,
                             "network.connectivity-service.enabled":False}}
        created_at = monotonic()
        try:
            session = browser.call("POST", "/session", {"capabilities":{"alwaysMatch":{
                "browserName":"firefox","acceptInsecureCerts":False,"moz:firefoxOptions":settings,
                "timeouts":{"pageLoad":28000,"implicit":750,"script":2000}}}},
                timeout=68, startup=True)
        finally:
            report["startup_elapsed_s"] = round(monotonic() - created_at, 1)
        need(re.fullmatch(r"[a-zA-Z0-9-]{8,80}", session["sessionId"]), "DRIVER_SESSION")
        browser.prefix = "/session/" + session["sessionId"]
        caps = session["capabilities"]
        version = caps["browserVersion"]
        profile = Path(caps["moz:profile"]).resolve(strict=True)
        adapter_cap = caps["moz:geckodriverVersion"]
        need(caps["browserName"] == "firefox" and caps["acceptInsecureCerts"] is False
             and caps["moz:headless"] is True and adapter_cap.split()[0] == adapter
             and re.fullmatch(r"\d+(?:\.\d+){1,3}",version)
             and int(version.split(".")[0]) >= 115, "UNMATCHED_BROWSER_DRIVER")
        need(profile.is_relative_to(profile_parent) and profile != profile_parent, "PROFILE_OUTSIDE_FIXTURE")
        report.update(firefox=version, geckodriver=adapter, transport="W3C_FIREFOX_HEADLESS",
                      profile="PRIVATE_DRIVER_TEMP", browser_sandbox_options="not_relaxed")
        yield browser
    finally:
        deleted = False
        if browser is not None and browser.prefix:
            try:
                browser.call("DELETE", "", timeout=5)
                deleted = True
            except (Held, OSError, ValueError):
                pass
        try:
            tree_clean = stop_child(child)
        except (OSError, subprocess.TimeoutExpired):
            tree_clean = False
        report["driver_cleanup"] = ("SESSION_DELETED_TREE_STOPPED" if deleted else "TREE_STOPPED") \
            if tree_clean else "HOLD"


@contextmanager
def workspace(launch, cwd, *, half=False, research=False, keep=False, shadow=False, pinned_data=False, review=None, first_launch_cwd=None, integer_args=None, integer_pilot=False, selected_task_args=None):
    if first_launch_cwd is not None:
        need(cwd.is_dir() and not list(cwd.iterdir()) and first_launch_cwd.is_dir()
             and first_launch_cwd != cwd and half and pinned_data and review is None
             and not any((research, keep, shadow)), "FIRST_TASK_CLEAN_MODE")
    elif review is None and integer_args is None and selected_task_args is None:
        cwd.mkdir()
    else:
        need(cwd.is_dir() and not list(cwd.iterdir()) and not any((half, research, keep, shadow, pinned_data)),
             "RESULT_VIEW_CLEAN_MODE")
    need(not (half and research) and (not keep or half), "WORKSPACE_MODE")
    flags = ["--research"] if research else ["--half"] if half else []
    if shadow:
        flags.append("--shadow")
    if keep:
        flags.append("--keep-result")
    if pinned_data:
        need(half and not (keep or shadow or research), "PINNED_DATA_MODE")
        flags.append("--pinned-data")
    if integer_pilot:
        need(not any((half, research, keep, shadow, pinned_data, review, first_launch_cwd, integer_args)), "PILOT_074_MODE")
        flags = ["--integer-pilot-074"]
    if review is not None:
        file, pin = review
        flags = ["--review-result", "--file", str(file), "--sha256", pin]
    if integer_args is not None:
        need(review is None and first_launch_cwd is None, "INTEGER_REVIEW_MODE")
        flags = ["--review-integer-proposal", *integer_args]
    if selected_task_args is not None:
        need(not any((half, research, keep, shadow, pinned_data, review,
                      first_launch_cwd, integer_args, integer_pilot)), "SELECTED_TASK_075_SCOPE")
        flags = ["--preview-task", *selected_task_args]
    command = (["first-task", "--workdir", str(cwd)] if first_launch_cwd is not None
               else ["workspace", *flags])
    child = subprocess.Popen([sys.executable, "-I", "-B", "-S", str(launch), *command],
                             stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, bufsize=0,
                             stderr=subprocess.DEVNULL, cwd=first_launch_cwd or cwd,
                             env={k:v for k,v in os.environ.items() if k.upper() in RUNTIME})
    try:
        read = lines(child.stdout)
        url, pairing = read(), read()
        need(re.fullmatch(r"http://127\.0\.0\.1:\d{4,5}/",url)
             and 1024 < urlsplit(url).port < 65536
             and re.fullmatch(r"PAIR [0-9a-f]{16}", pairing), "LAUNCH_PROTOCOL")
        yield child, url, pairing[5:]
    finally:
        need(stop_child(child), "WORKSPACE_TREE_CLEANUP")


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


def actual_request(path, catalog):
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
    return request, sha(raw)


def visible_request(driver, path, catalog, report):
    request, digest = actual_request(path,catalog)
    need(driver.prop("#request","textContent") == request and driver.text("#request") == request
         and "未发送" in driver.text("body"), "VISIBLE_REQUEST")
    report.update(actual_preview_sha256=digest, request_sha256=sha(request.encode("utf-8")),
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


class Markup(HTMLParser):
    """Collect minimal assertions from returned HTML, never browser evidence."""
    def __init__(self, raw):
        super().__init__(convert_charrefs=True)
        self.ids, self.forms, self.nonces = set(), set(), {}
        self.form = None
        self.request = None
        self.in_request = False
        self.feed(raw.decode("utf-8","strict"))
        self.close()

    def handle_starttag(self, tag, fields):
        attrs = dict(fields)
        if "id" in attrs:
            need(attrs["id"] not in self.ids, "HTTP_DUPLICATE_ID")
            self.ids.add(attrs["id"])
        if tag == "form":
            self.form = attrs.get("action")
            need(attrs.get("method") == "post" and self.form in {
                "/pair","/approve","/preview","/apply","/test","/stop","/discover","/unmatched"}, "HTTP_FORM_SCOPE")
            self.forms.add(self.form)
        if tag == "input" and attrs.get("name") == "nonce":
            val = attrs.get("value","")
            need(attrs.get("type") == "hidden" and self.form not in self.nonces
                 and re.fullmatch(r"[0-9a-f]{48}",val), "HTTP_NONCE_MARKUP")
            self.nonces[self.form] = val
        if tag == "pre" and attrs.get("id") == "request":
            self.request, self.in_request = "", True

    def handle_endtag(self, tag):
        if tag == "form":
            self.form = None
        if tag == "pre":
            self.in_request = False

    def handle_data(self, text_value):
        if self.in_request:
            self.request += text_value


def fetch_markup(url, path, status, values=None):
    need((path == "/" and values is None) or (path in ("/pair","/approve","/preview","/apply","/test","/stop","/discover","/unmatched","/retain-result")
         and type(values) is dict), "HTTP_LOCAL_FIXED_ROUTE")
    connection = HTTPConnection(LOCAL, urlsplit(url).port, timeout=25)
    try:
        probe = "INDEX" if path == "/" else path[1:].upper()
        if values is None:
            response = http_response(connection, "PRODUCT", probe, "GET", path)
        else:
            response = http_response(connection, "PRODUCT", probe, "POST", path,
                                     body=urlencode(values), headers={
                                         "Origin":url[:-1],
                                         "Content-Type":"application/x-www-form-urlencoded"})
        raw = http_body(response, 32769, "PRODUCT", probe)
        need(response.status == status and 0 < len(raw) <= 32768
             and response.getheader("Cache-Control") == "no-store, max-age=0"
             and response.getheader("Content-Type") == "text/html; charset=utf-8",
             "HTTP_FIXED_SCOPE_OR_STATUS")
        return raw, Markup(raw)
    finally:
        connection.close()


def supplemental_http(installed, cwd, modules, report):
    evidence = {"status":"HOLD","scope":"RAW_HTTP_ACTUAL_INSTALLED_SERVER_NOT_BROWSER","phase":"start"}
    report["supplemental_http"] = evidence
    cwd.mkdir()
    edit_cli, file_personal, local_context = modules
    for case in ("A","B"):
        evidence["phase"] = case + "_start"
        with workspace(installed / "preview/launch.py", cwd/case) as (child,url,code):
            roots = list((cwd/case).glob("df24-*"))
            need(len(roots) == 1 and roots[0].is_dir(), "HTTP_SESSION_ROOT")
            home = roots[0]
            work, source, target = home/"work", home/"source", home/"evidence/preview.json"

            def empty():
                need(not work.exists() and not source.exists() and not target.exists(),
                     "HTTP_EARLY_BUSINESS_EFFECT")

            evidence["phase"] = case + "_pair"
            empty()
            raw, html = fetch_markup(url,"/",200)
            need(TASK_A.encode() not in raw and html.forms == {"/pair"}
                 and {"code","pair"} <= html.ids and not html.nonces, "HTTP_PAIR_ONLY")
            denied(url,"0"*48)
            empty()
            raw, html = fetch_markup(url,"/pair",200,{"code":code})
            need(all(x.encode() in raw for x in (TASK_A,"main.py","30 B","bump",PROJECT,sha(SOURCE),"本地"))
                 and code.encode() not in raw and {"approve","stop"} <= html.ids,
                 "HTTP_PUBLIC_FIRST_PANEL")
            empty()

            evidence["phase"] = case + "_approve"
            nonce = html.nonces["/approve"]
            _, html = fetch_markup(url,"/approve",200,{"nonce":nonce})
            need("preview" in html.ids and not target.exists(), "HTTP_APPROVAL_BOUNDARY")
            spec, raw, catalog, intent, digest = actual_prepared(home,file_personal,local_context)
            evidence[case+"_file_receipt_sha256"] = digest
            old = stamp(work), stamp(source)
            denied(url,nonce)
            need(old == (stamp(work),stamp(source)) and not target.exists(), "HTTP_REPLAY_MUTATION")

            evidence["phase"] = case + "_preview"
            if case == "A":
                raw, end = fetch_markup(url,"/preview",200,{"nonce":html.nonces["/preview"]})
                request, artifact = actual_request(target,catalog)
                need(end.request == request and "未发送".encode() in raw, "HTTP_ACTUAL_REQUEST")
                raw, stop = fetch_markup(url,"/stop",200,{"nonce":end.nonces["/stop"]})
                need("已停止".encode() in raw and TASK_A.encode() not in raw and not stop.forms,
                     "HTTP_STOP_RESPONSE")
                closed(child,url,0)
                evidence.update(artifact_sha256=artifact,request_sha256=sha(request.encode()),
                                markup_matches_artifact=True,stopped=True)
            else:
                replace_task(spec,raw)
                old = stamp(work), stamp(source)
                body, end = fetch_markup(url,"/preview",403,{"nonce":html.nonces["/preview"]})
                need(b"HOLD" in body and all(task.encode() not in body for task in (TASK_A,TASK_B))
                     and not end.forms and end.request is None and not target.exists(), "HTTP_B_PREVIEW")
                closed(child,url,2)
                direct_guard(edit_cli,spec,catalog,intent,target)
                evidence.update(task_only_B_no_preview=True,separate_direct_B_guard_late_calls=0)
            need(old == (stamp(work),stamp(source)), "HTTP_UNEXPECTED_STORE_CHANGE")
        if case == "A":
            frozen = stamp(cwd/"A")
        else:
            need(stamp(cwd/"A") == frozen, "HTTP_A_MUTATED_BY_B")
    evidence.update(status="INSTALLED_W12_RAW_HTTP_A_B_PASS",phase="complete",
                    product_server_ordinary_user=True,browser_controls="not_exercised")


def main(stage, scratch, commit, pin, report, *, half=False, research=False, shadow=False, pinned_data=False, review_result=False, resume=False, first_task=False, integer_inputs=None, retain_064=False, integer_pilot_074=False, first_keep_072=False, selected_task_075=False):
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
    try:
        with browser(root,report) as visual:
            if selected_task_075:
                need(integer_pilot_074 and retain_064 and first_task and not first_keep_072,
                     "SELECTED_TASK_075_REGRESSION_SCOPE")
                sys.path.insert(0, str(Path(__file__).resolve(strict=True).parent))
                try:
                    from check_personal_cloud_selected_task_preview_075 import verify as verify_075
                finally:
                    sys.path.pop(0)
                verify_075(sys.modules[__name__], visual, stage, root, report)
            if retain_064:
                need(pinned_data and first_task, "KEEP_064_HISTORICAL_SCOPE")
                sys.path.insert(0, str(Path(__file__).resolve(strict=True).parent))
                try:
                    import check_personal_cloud_pinned_data as early_064
                finally:
                    sys.path.pop(0)
                early_064.verify(sys.modules[__name__], visual, stage, root, modules, report,
                                 retain_064=True)
                if integer_pilot_074:
                    early_064.verify_pilot_074(sys.modules[__name__], visual, stage, root, report)
            if integer_inputs is not None:
                sys.path.insert(0, str(Path(__file__).resolve(strict=True).parent))
                try:
                    from check_personal_cloud_integer_workbench_062 import windows
                finally:
                    sys.path.pop(0)
                windows(sys.modules[__name__], visual, stage, root, *integer_inputs, report)
            visit(visual,stage,root/"A","A",modules,report)
            frozen = stamp(root/"A")
            visit(visual,stage,root/"B","B",modules,report)
            need(stamp(root/"A") == frozen, "A_MODIFIED")
            if half:
                report["phase"] = "HALF_START"
                # Only these read-only CI siblings, never the checkout or scratch.
                sys.path.insert(0, str(Path(__file__).resolve(strict=True).parent))
                try:
                    import check_personal_cloud_workspace_half as witness
                    if pinned_data:
                        import check_personal_cloud_pinned_data as bounded
                    if research:
                        import check_personal_cloud_workspace_research as study
                    if review_result:
                        import check_personal_cloud_result_view as receiver
                    if resume:
                        import check_personal_cloud_workspace_resume as recovery
                    if first_task:
                        import check_personal_cloud_first_task as onboarding
                finally:
                    sys.path.pop(0)
                bump = stamp(root/"A"), stamp(root/"B")
                witness.verify(sys.modules[__name__], visual, stage, root, modules, report, shadow=shadow,
                               receiver=receiver if review_result else None)
                if research:
                    stored = [stamp(root / key) for key in "CDEJK"]
                    study.verify(sys.modules[__name__], visual, stage, root, report)
                    need(stored == [stamp(root / key) for key in "CDEJK"], "HALF_MODIFIED")
                if pinned_data and not retain_064:
                    bounded.verify(sys.modules[__name__], visual, stage, root, modules, report)
                if resume:
                    recovery.verify(sys.modules[__name__], visual, stage, root, modules, report)
                if first_task:
                    onboarding.verify(sys.modules[__name__], visual, stage, root, modules, report, keep_072=first_keep_072)
                need(bump == (stamp(root/"A"), stamp(root/"B")), "BUMP_MODIFIED")
    except Exception:
        if not half and report["phase"] in {"BROWSER_AVAILABILITY","DRIVER_START","BROWSER_START"} \
                and report.get("driver_cleanup") != "HOLD":
            # Separate process sessions over exactly this install/token. Never
            # turn a browser finding into PASS, even if the actual server works.
            try:
                supplemental_http(stage,root/"http-evidence",modules,report)
            except Exception as e:
                report["supplemental_http"]["reason"] = str(e) if isinstance(e,Held) else type(e).__name__
            need(original == stamp(stage), "INSTALL_MODIFIED")
        raise
    need(report["driver_cleanup"] != "HOLD", "DRIVER_TREE_CLEANUP")
    need(original == stamp(stage), "INSTALL_MODIFIED")
    report.update(status="INSTALLED_W12_BROWSER_PREVIEW_PASS",phase="COMPLETE")


if __name__ == "__main__":
    report = {"phase":"SETUP","status":"HOLD"}
    try:
        integer_inputs = None
        options = sys.argv[5:]
        selected_task_075 = options[-1:] == ["preview-task-075"]
        if selected_task_075:
            options = options[:-1]
        first_keep_072 = options[:1] == ["first-task-keep-072"]
        if first_keep_072:
            options = options[1:]
        integer_pilot_074 = options[:1] == ["integer-pilot-074"]
        if integer_pilot_074:
            options = options[1:]
        retain_064 = options[:1] == ["pinned-result-064"]
        if retain_064:
            options = options[1:]
        if options[-3:-2] == ["integer-workbench-062"]:
            integer_inputs = tuple(Path(path).resolve(strict=True) for path in options[-2:])
            options = options[:-3]
        need(len(sys.argv) >= 5 and options in ([], ["half"], ["research"], ["shadow"], ["pinned-data"], ["review-result"], ["resume-recovery"], ["first-task"]), "WITNESS_ARGUMENTS")
        main(*sys.argv[1:5], report, half=bool(options), research=options in (["research"], ["shadow"], ["pinned-data"], ["review-result"], ["resume-recovery"], ["first-task"]),
             shadow=options in (["shadow"], ["pinned-data"], ["review-result"], ["resume-recovery"], ["first-task"]), pinned_data=options in (["pinned-data"], ["review-result"], ["resume-recovery"], ["first-task"]),
             review_result=options in (["review-result"], ["resume-recovery"], ["first-task"]), resume=options in (["resume-recovery"], ["first-task"]), first_task=options == ["first-task"], integer_inputs=integer_inputs, retain_064=retain_064, integer_pilot_074=integer_pilot_074, first_keep_072=first_keep_072, selected_task_075=selected_task_075)
    except Exception as exc:
        detail = str(exc) if isinstance(exc,Held) else type(exc).__name__.upper()
        report["reason"] = "WORKSPACE_" + report["phase"] + "_" + detail
        if isinstance(exc, TransportHeld):
            report["http_failure"] = exc.evidence
    print(json.dumps(report,sort_keys=True))
    raise SystemExit(0 if report["status"] == "INSTALLED_W12_BROWSER_PREVIEW_PASS" else 2)
