"""075 scoped witness for the installed selected-task preview, reusing the live Firefox session."""
from base64 import b64decode
from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
from http.client import HTTPConnection
import io
import json
import os
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch
from urllib.parse import urlsplit


MODE = "--preview-task"
HOLD = b"WORKSPACE_TASK_PREVIEW_HOLD"
CLARIFY = b"WORKSPACE_TASK_PREVIEW_CLARIFY"
CSP = ("default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; "
       "frame-ancestors 'none'; base-uri 'none'")
FLAGS = dict(dispatch=False, release=False, execution_eligible=False, formal_acceptance=False)
GOAL = "比对公开样本 <night> & day."
REQUIREMENT = "Keep /samples/shore and return 48 ms."
TASK = ("Goal: " + GOAL + "\r\nRequirement: " + REQUIREMENT + "\r\n").encode()
REF = ("Goal: only a quotation\r\nRequirement: Drop /samples/shore.\r\n"
       "Reference marker: 海湾 <span id=\"inert-075\">sample</span> & data.\r\n").encode()
MARKERS = (GOAL, REQUIREMENT, "only a quotation", "Drop /samples/shore.", "Reference marker:")

# Reuse the 062 audited-child shape. A distinct BaseException ensures the
# launcher's ordinary fail-closed catch cannot disguise an attempted action.
AUDIT = """import os,runpy,sys
class UnexpectedAction(BaseException): pass
selected = {os.path.normcase(os.path.abspath(sys.argv[i])) for i in (5,9)}
def guard(event,args):
    if event in ('socket.bind','subprocess.Popen','os.system','os.exec','os.posix_spawn'):
        raise UnexpectedAction('workspace attempted a bind or spawn')
    if event == 'open' and isinstance(args[0], (str, bytes)):
        if os.path.normcase(os.path.abspath(os.fsdecode(args[0]))) in selected:
            raise UnexpectedAction('workspace opened selected input')
sys.addaudithook(guard)
sys.argv=sys.argv[1:]
runpy.run_path(sys.argv[0],run_name='__main__')
"""


def need(ok, label):
    if not ok:
        raise RuntimeError("SELECTED_PREVIEW_075_" + label)


def digest(data):
    return sha256(data).hexdigest()


def options(task, ref, *, task_pin=None, ref_pin=None):
    return ["--file", str(task), "--sha256", digest(TASK) if task_pin is None else task_pin,
            "--reference-file", str(ref), "--reference-sha256", digest(REF) if ref_pin is None else ref_pin]


def invoke(launch, cwd, *args, audit=False):
    env = {"SYSTEMROOT": os.environ["SYSTEMROOT"]} if os.name == "nt" else {}
    return subprocess.run([sys.executable, "-I", "-B", "-S", *(["-c", AUDIT] if audit else []),
                           str(launch), *map(str, args)], cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                          capture_output=True, timeout=20, check=False)


def refusal(result, expected=HOLD):
    return (result.returncode == 2 and result.stdout == b""
            and result.stderr in (expected + b"\n", expected + b"\r\n"))


def fixture(root):
    root.mkdir(mode=0o700)
    cwd = root / "caller"
    cwd.mkdir(mode=0o700)
    task, ref, adjacent = (root / name for name in ("read-task-075.txt", "read-reference-075.txt", "adjacent-075.txt"))
    for path, body in ((task, TASK), (ref, REF), (adjacent, b"Unselected synthetic neighbor.\r\n")):
        path.write_bytes(body)
    return cwd, task, ref, adjacent


def linux_refusal(installation, root):
    need(sys.platform == "linux" and os.geteuid() != 0, "NONROOT")
    area = root / "preview-task-075"
    cwd, task, ref, adjacent = fixture(area)
    launch = installation / "preview" / "launch.py"
    before = stamp(area)
    args = ("workspace", MODE, *options(task, ref))
    need(refusal(invoke(launch, cwd, *args)) and refusal(invoke(launch, cwd, *args, audit=True)),
         "LINUX_PLATFORM_BEFORE_READ_BIND_OR_SPAWN")
    need(stamp(area) == before and not list(cwd.iterdir()), "LINUX_NO_WRITES")
    return dict(status="INSTALLED_LINUX_SELECTED_TASK_PREVIEW_REFUSED_075",
                audit_no_bind_or_spawn=True, audit_no_selected_read=True,
                nonroot=True, browser="not_run", observed_fixture_unchanged=True, **FLAGS)


def stamp(root):
    return {p.relative_to(root): (digest(p.read_bytes()), p.stat().st_mtime_ns) if p.is_file() else None
            for p in root.rglob("*")}


def native_oracle(launch, cwd, args):
    def command(parts):
        run = invoke(launch, cwd, "task-intent-prepare", *parts)
        need(run.returncode == 0 and not run.stderr and len(run.stdout.splitlines()) == 1, "DIRECT_CLI")
        return json.loads(run.stdout)
    baseline = command(args[:4])
    attached = command(args)
    reference = attached.pop("reference_only")
    need(attached.pop("schema") == "DF-LOCAL-REFERENCE-INPUT/1" and baseline == attached
         and baseline["status"] == "UNSENT" and baseline["origin"] == "UNVERIFIED"
         and baseline["selected_sha256"] == digest(TASK) and baseline["representation"] == "structured"
         and all(baseline.get(key) is False for key in FLAGS), "056_060_ENVELOPE")
    need(reference == dict(role="reference_only", source="manually_selected_local_file",
                           origin="UNVERIFIED", original_b64=reference["original_b64"], sha256=digest(REF))
         and b64decode(reference["original_b64"], validate=True) == REF, "060_INERT_ORIGINAL")
    request = baseline["instruction_request"]
    native = b64decode(request["original_b64"], validate=True)
    need(request["sha256"] == digest(native) and request["source_sha256"] == digest(TASK)
         and not any(marker in native for marker in (b"only a quotation", b"Drop /samples/shore", b"Reference marker:")),
         "056_060_EXACT_REQUEST")
    doc = json.loads(native)
    expected = []
    for role, value in (("goal", GOAL), ("confirmed", REQUIREMENT)):
        raw = value.encode()
        start = TASK.index(raw)
        expected.append(dict(role=role, text=value, ranges=[[start, start + len(raw)]]))
    need(doc["schema_version"] == "1" and doc["task_id"] == "selected-local-task"
         and doc["source_sha256"] == digest(TASK) and doc["ambiguities"] == []
         and doc["records"] == expected, "056_ROLE_TEXT_AND_BYTE_RANGES")
    return digest(native)


def browser_run(ui, driver, launch, cwd, task, ref, request_pin):
    with ui.workspace(launch, cwd, selected_task_args=options(task, ref)) as (child, url, code):
        canaries = (*MARKERS, task.name, ref.name, digest(TASK), digest(REF), request_pin)
        connection = HTTPConnection(ui.LOCAL, urlsplit(url).port, timeout=12)
        try:
            response = ui.http_response(connection, "PRODUCT", "SELECTED_PREVIEW_INDEX", "GET", "/")
            raw = ui.http_body(response, 32769, "PRODUCT", "SELECTED_PREVIEW_INDEX")
            need(response.status == 200 and 0 < len(raw) <= 32768
                 and response.getheader("Cache-Control") == "no-store, max-age=0"
                 and response.getheader("Content-Security-Policy") == CSP, "HTTP_HEADERS")
            page = ui.Markup(raw)
            need(page.forms == {"/pair"} and {"selected-task-disclosure", "pair", "code"} <= page.ids
                 and "selected-task-preview" not in page.ids
                 and not any(s.encode() in raw for s in canaries), "NO_UNPAIRED_HTTP_DISCLOSURE")
        finally:
            connection.close()
        driver.call("POST", "/url", {"url": url})
        need(bool(driver.text("#selected-task-disclosure"))
             and not any(s in driver.prop("body", "textContent") for s in canaries),
             "NO_UNPAIRED_BROWSER_DISCLOSURE")
        driver.call("POST", driver.element("#code") + "/value", {"text": code})
        driver.click("pair", "配对")
        instruction = driver.prop("#task-instruction", "textContent")
        reference = driver.prop("#task-reference", "textContent")
        need(instruction == "Goal: " + GOAL + "\nRequirement: " + REQUIREMENT
             and reference == REF.decode().replace("\r\n", "\n")
             and driver.text("#task-instruction-status") == "UNSENT"
             and driver.text("#task-reference-status") == "UNVERIFIED"
             and driver.text("#task-source-sha256") == digest(TASK)
             and driver.text("#task-instruction-sha256") == request_pin
             and driver.text("#task-reference-sha256") == digest(REF), "PAIRED_DOM_BOUND_TO_NATIVE_ORACLE")
        body_text = driver.prop("body", "textContent")
        def elements(selector):
            return driver.call("POST", "/elements", {"using": "css selector", "value": selector})
        need(len(elements("form")) == len(elements("form[method='post'][action='/stop']")) == 1
             and len(elements("button")) == 1
             and not elements("#inert-075, a, script, iframe, object, embed, textarea, [contenteditable], [download]")
             and not any(leaf in body_text for leaf in (task.name, ref.name)),
             "INERT_TEXT_ONLY_PAIRED_SCOPE")
        driver.click("stop", "停止")
        ui.closed(child, url, 0)


def scoped_reads(installed, task, ref, conflict, invalid, render_limit, page_limit):
    sys.path.insert(0, str(installed))
    try:
        from distillflow import selected_task_intent as selected, workspace_preview as panel
    finally:
        sys.path.pop(0)
    for module, name in ((selected, "selected_task_intent"), (panel, "workspace_preview")):
        need(Path(module.__file__).resolve(strict=True) == installed / "distillflow" / (name + ".py"),
             "SCOPED_INSTALLED_ORIGIN")
    original = selected._read_stable
    original_path = selected._selected_path
    original_limit = selected._MAX_PACKET
    reads, looked_up = [], []

    class UnexpectedAction(BaseException):
        pass

    def trap(*args, **kwargs):
        raise UnexpectedAction("075 bounded refusal reached listener, worker or workspace creation")

    def monitored(path, limit, **kwargs):
        reads.append(path)
        return original(path, limit, **kwargs)

    def monitored_path(value, *args, **kwargs):
        looked_up.append(Path(value))
        return original_path(value, *args, **kwargs)

    def run(label, source, reference, expected, paths, limit=None):
        reads.clear()
        looked_up.clear()
        args = options(source, reference, task_pin=digest(source.read_bytes()), ref_pin=digest(reference.read_bytes()))
        with patch.object(selected, "_read_stable", monitored), patch.object(selected, "_selected_path", monitored_path), \
                patch.object(selected, "_MAX_PACKET", original_limit if limit is None else limit), \
                patch.object(panel, "_private_home", trap), patch.object(panel, "_runner", trap), \
                patch.object(panel.socket, "socket", trap), patch.object(panel.subprocess, "run", trap), \
                redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
            code = panel.main([MODE, *args], installed_root=installed)
        need(code == 2 and not out.getvalue() and err.getvalue() == expected.decode() + "\n"
             and reads == paths and looked_up == paths, "PRE_BIND_" + label)
        return len(reads)

    # The controlled task-packet cap mirrors the established 060 witness.
    result = dict(clarify_reference=0, invalid_task_reference=0, render_cap_reference=0, task_cap_reference=0)
    run("CLARIFY", conflict, ref, CLARIFY, [conflict])
    run("INVALID_TASK", invalid, ref, HOLD, [invalid])
    run("RENDER_CAP", render_limit, ref, HOLD, [render_limit])
    run("TASK_ENVELOPE", task, ref, HOLD, [task], limit=1)
    args = options(task, ref)
    # Keep precisely one byte too little including the platform line terminator.
    plain, merged = (invoke(installed / "preview" / "launch.py", task.parent / "caller",
                            "task-intent-prepare", *part) for part in (args[:4], args))
    need(plain.returncode == merged.returncode == 0 and not plain.stderr and not merged.stderr
         and len(plain.stdout) < len(merged.stdout) - 1 and merged.stdout.endswith(os.linesep.encode()),
         "COMBINED_CAP_ORACLE")
    result["combined_cap_reads"] = run("COMBINED_ENVELOPE_ENDING", task, ref, HOLD, [task, ref],
                                       limit=len(merged.stdout) - 1)
    result["escaped_page_cap_reads"] = run("ESCAPED_PAGE", page_limit, ref, HOLD, [page_limit, ref])
    return result


def verify(ui, driver, installed, root, report):
    receipt = report["selected_task_preview_075"] = dict(status="HOLD")
    report["phase"] = "SELECTED_TASK_075_NATIVE"
    area = root / "preview-task-075"
    cwd, task, ref, adjacent = fixture(area)
    launch = installed / "preview" / "launch.py"
    args = options(task, ref)
    conflict, invalid, size, render, huge_page, large_ref = (area / (name + ".txt") for name in
        ("conflict", "invalid-utf8", "input-limit", "render-limit", "escaped-page", "reference-limit"))
    for path, raw in ((conflict, b"Goal: Check shore.\r\nConflict: Which shore?\r\n"),
                      (invalid, b"Goal: \xff\r\n"), (size, b"x" * 8193),
                      (render, b"1 " * 4096), (huge_page, b"&" * 8192), (large_ref, b"r" * 4097)):
        path.write_bytes(raw)
    before = stamp(area)
    request = native_oracle(launch, cwd, args)
    alternate = task.with_name(task.name.upper())
    need(alternate.is_file(), "CASE_ALIAS_FIXTURE")
    refusals = {
        "DUPLICATE_MODE": [MODE, *args],
        "DUPLICATE_FILE": [*args, *args[:2]],
        "DUPLICATE_REFERENCE_PIN": [*args, *args[-2:]],
        "MISSING_PIN": args[:-2],
        "MIXED_MODE": [*args, "--half"],
        "TASK_RELATIVE": ["--file", task.name, *args[2:]],
        "REFERENCE_RELATIVE": [*args[:5], ref.name, *args[6:]],
        "TASK_PIN": options(task, ref, task_pin="0" * 64),
        "REFERENCE_PIN": options(task, ref, ref_pin="0" * 64),
        "SAME_FILE": options(task, task, ref_pin=digest(TASK)),
        "SAME_WINDOWS_OBJECT": options(task, alternate, ref_pin=digest(TASK)),
        "TASK_INPUT_LIMIT": options(size, ref, task_pin=digest(size.read_bytes())),
        "REFERENCE_INPUT_LIMIT": options(task, large_ref, ref_pin=digest(large_ref.read_bytes())),
    }
    for label, parts in refusals.items():
        need(refusal(invoke(launch, cwd, "workspace", MODE, *parts)), label)
    alias = area / "read-hardlink-075.txt"
    os.link(ref, alias)
    try:
        need(refusal(invoke(launch, cwd, "workspace", MODE, *options(task, alias))), "HARDLINK")
    finally:
        alias.unlink()
    need(refusal(invoke(launch, cwd, "workspace", MODE,
                        *options(conflict, ref, task_pin=digest(conflict.read_bytes()))), CLARIFY),
         "NATIVE_CLARIFY")
    invalid_page = options(huge_page, ref, task_pin=digest(huge_page.read_bytes()))
    # Native 060 accepts the same documents; the browser's escaping alone
    # makes the final HTML too large. No truncation or listener is acceptable.
    plain_page = invoke(launch, cwd, "task-intent-prepare", *invalid_page)
    need(plain_page.returncode == 0 and not plain_page.stderr
         and json.loads(plain_page.stdout)["status"] == "UNSENT"
         and refusal(invoke(launch, cwd, "workspace", MODE, *invalid_page)), "NATIVE_ESCAPED_PAGE_BOUND")
    scopes = scoped_reads(installed, task, ref, conflict, invalid, render, huge_page)
    report["phase"] = "SELECTED_TASK_075_FIREFOX"
    browser_run(ui, driver, launch, cwd, task, ref, request)
    need(stamp(area) == before and not list(cwd.iterdir()), "OBSERVED_SCOPE_UNCHANGED")
    receipt.update(status="INSTALLED_SELECTED_TASK_PREVIEW_PASS_075", task_sha256=digest(TASK),
                   native_request_sha256=request, reference_sha256=digest(REF),
                   exact_056_060_instruction_bytes=True, native_refusals=len(refusals) + 3,
                   scoped_reads=scopes, prepair_no_disclosure=True, paired_dom_separate_inert_text=True,
                   retained_listener_closed=True, observed_fixture_unchanged=True,
                   audit_os_wide=False, **FLAGS)


if __name__ == "__main__":
    print(json.dumps(linux_refusal(*(Path(arg).resolve(strict=True) for arg in sys.argv[1:])), sort_keys=True))
