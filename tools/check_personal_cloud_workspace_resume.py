"""046 installed isolated fixed recovery witness; no production fault hook."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
from time import monotonic

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve(strict=True).parent))
import check_personal_cloud_workspace_half as half
import check_personal_cloud_pinned_data as bounded
import check_personal_cloud_half_transaction as oracle
if __name__ == "__main__":
    sys.path.pop(0)

VERB = "fixture-resume-recovery"
FAULT = b"DF046_FIXED_APPLY_CHILD_EXIT_74\r\n"
CHALLENGE = re.compile(r"CONFIRM ISOLATED RECOVERY [0-9a-f]{64}")
ANCHOR = "if Path(selected.__file__).resolve() != root / expected:\n"
AFTER_VERIFY = r'''
if action == "workspace":
    import subprocess as _witness_subprocess
    _witness_run = _witness_subprocess.run
    def _witness_observe(argv, *pos, **kw):
        reply = _witness_run(argv, *pos, **kw)
        if argv[7:9] == ["fixture-execute", "--workspace-pinned-data"] and reply.returncode == 74:
            print("DF046_FIXED_APPLY_CHILD_EXIT_74", file=sys.stderr, flush=True)
        return reply
    _witness_subprocess.run = _witness_observe
if action == "fixture-execute" and args[1:2] == ["--workspace-pinned-data"]:
    from distillflow import patch_transaction as _witness_tx
    from distillflow import patch_test_policy as _witness_policy
    import os as _witness_os
    import json as _witness_json
    from hashlib import sha256 as _witness_sha
    _witness_persist = _witness_tx._persist
    def _witness_forbidden_worker(*a, **k):
        _witness_os._exit(75)
    _witness_tx.run_policy = _witness_policy.run_policy = _witness_forbidden_worker
    def _witness_after_write(folder, name, data, **kwargs):
        result = _witness_persist(folder, name, data, **kwargs)
        if name == "work.py" and _witness_sha(data).hexdigest() == FIXED_CANDIDATE_PIN:
            state = _witness_json.loads((folder / "state.json").read_bytes())[0]
            if (state["phase"] == "APPLYING" and state["result"] is None
                    and (folder / name).read_bytes() == data
                    and _witness_sha((folder / "before.bin").read_bytes()).hexdigest() == FIXED_ORIGINAL_PIN):
                _witness_os._exit(74)
            _witness_os._exit(76)
        return result
    _witness_tx._persist = _witness_after_write
'''


def _fault_wrapper(launcher):
    """Replace only the separate in-memory CI bootstrap, after real manifest verification."""
    old = subprocess.run
    guard = ANCHOR + '    raise SystemExit("Unexpected packaged DistillFlow module location")\n'
    hook = AFTER_VERIFY.replace("FIXED_CANDIDATE_PIN", repr(oracle.pin(oracle.CHANGED))).replace(
        "FIXED_ORIGINAL_PIN", repr(oracle.pin(oracle.ORIGINAL)))

    def launch(argv, *args, **kwargs):
        if (argv[1:5] != ["-I", "-B", "-S", "-c"] or argv[6:] != [str(launcher.parent.parent),
                                                    "workspace", "--half", "--pinned-data"]):
            raise RuntimeError("V46_UNEXPECTED_WITNESS_LAUNCH")
        before = argv[5]
        if before.count(guard) != 1:
            raise RuntimeError("V46_UNEXPECTED_WITNESS_BOOTSTRAP")
        return old([*argv[:5], before.replace(guard, guard + hook), *argv[6:]], *args, **kwargs)
    subprocess.run = launch
    sys.argv[:] = [str(launcher), "workspace", "--half", "--pinned-data"]
    runpy.run_path(str(launcher), run_name="__main__")


@contextmanager
def _interrupted_workspace(ui, launcher, cwd):
    cwd.mkdir()
    process = subprocess.Popen([sys.executable, "-I", "-B", "-S",
                                str(Path(__file__).resolve(strict=True)),
                                "--fault-wrapper", str(launcher)], cwd=cwd,
                               env={k:v for k,v in os.environ.items() if k.upper() in oracle.RUNTIME},
                               stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               bufsize=0)
    try:
        read = ui.lines(process.stdout)
        url, pairing = read(), read()
        ui.need(re.fullmatch(r"http://127\.0\.0\.1:\d{4,5}/", url)
                and re.fullmatch(r"PAIR [0-9a-f]{16}", pairing), "RESUME_START")
        yield process, url, pairing[5:]
    finally:
        ui.need(ui.stop_child(process), "RESUME_TREE_CLEANUP")
        process.stdout.close()
        process.stderr.close()


def _create(ui, browser, installed, cwd, modules):
    launch = installed / "preview/launch.py"
    with _interrupted_workspace(ui, launch, cwd) as (child, url, code):
        home, = cwd.glob("df24-*")
        browser.call("POST", "/url", {"url": url})
        ui.need(not browser.call("POST", "/elements", {"using":"css selector", "value":"#resume-root"}),
                "RESUME_LOCATOR_UNPAIRED")
        browser.call("POST", browser.element("#code") + "/value", {"text": code})
        browser.click("pair", "配对")
        browser.click("approve", "批准本地快照")
        manifest, _, _ = half._prepared(ui, home, modules)
        fixed = ui.stamp(home / "source"), ui.stamp(home / "work")
        browser.click("preview", "核对并预览")
        txid = browser.text("#txid")
        _, expected, _, _, _ = half._pins(ui, home, manifest, txid)
        expected, intent, apply, test = bounded.bind(expected)

        def confirm(stage, value, label):
            field = "#" + stage + "-input"
            ui.need(browser.prop(field, "value") == "", "RESUME_NO_PREFILL")
            browser.call("POST", browser.element(field) + "/value", {"text": value})
            browser.click(stage, label)
        confirm("apply", apply, "确认隔离应用意愿")
        if not browser.prop("details", "open"):
            browser.call("POST", browser.element("details > summary") + "/click", {})
        root = home / "transactions"
        locator = tuple(browser.text("#resume-" + k) for k in ("root", "transaction-id", "intent-sha256"))
        ui.need(locator == (str(root), txid, intent), "RESUME_EXACT_BROWSER_LOCATOR")
        half._empty(ui, home)
        confirm("test", test, "批准测试并执行一次")
        ui.need("HOLD" in browser.text("body"), "RESUME_BROWSER_NO_TERMINAL_PASS")
        ui.closed(child, url, 2)
        ui.need(child.stderr.read().strip() == FAULT.strip(), "RESUME_REAL_HARD_EXIT")
    folder = root / ("tx-" + txid)
    journal, checksum = ui.exact((folder / "state.json").read_bytes())
    ui.need(checksum == oracle.sha(journal) and oracle.wire(journal["intent"]) == oracle.wire(expected)
            and journal["phase"] == "APPLYING" and journal["result"] is None
            and journal["restored"] is False
            and (folder / "work.py").read_bytes() == oracle.CHANGED
            and (folder / "before.bin").read_bytes() == oracle.ORIGINAL
            and fixed == (ui.stamp(home / "source"), ui.stamp(home / "work")), "RESUME_DURABLE_APPLYING")
    return home, folder, ("--root", *locator[:1], "--transaction-id", locator[1],
                          "--intent-sha256", locator[2])


def _finish(ui, launch, cwd, home, folder, args, answer, *, drift=False, expiry=False):
    before = ui.stamp(home)
    with subprocess.Popen([sys.executable, "-I", "-B", "-S", str(launch), VERB, *args],
                          cwd=cwd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE) as child:
        with ThreadPoolExecutor(1) as pool:
            try:
                first = ui.exact(pool.submit(child.stdout.readline).result(timeout=15))
                challenge = first.get("challenge")
                ui.need(first["status"] == "CONFIRM" and CHALLENGE.fullmatch(challenge)
                        and first["release"] is False and first["scope"] == "RESTORE_ONE_FIXED_PINNED_ISOLATED_COPY"
                        and ui.stamp(home) == before,
                        "RESUME_FRESH_READ_ONLY_CONFIRM")
                if drift:
                    # Only witness touches time metadata of this synthetic candidate copy.
                    leaf = folder / "work.py"
                    stamp = leaf.stat()
                    os.utime(leaf, ns=(stamp.st_atime_ns, stamp.st_mtime_ns - 5_000_000_000))
                    changed = ui.stamp(home)
                if expiry:
                    budget = first["timeout_seconds"]
                    ui.need(type(budget) is int and 1 <= budget <= 60, "RESUME_DEADLINE_BOUNDED")
                    start = monotonic()
                    expired = pool.submit(child.stdout.readline).result(timeout=budget + 12)
                    out, err = child.communicate(timeout=8)
                    ui.need(monotonic() - start >= budget - 4, "RESUME_PREMATURE_EXPIRY")
                    out = expired + out
                else:
                    value = answer(challenge)
                    out, err = child.communicate(input=None if value is None else
                                                 value.encode("ascii") + b"\n", timeout=18)
                ui.need(child.returncode == 2 and not err, "RESUME_TERMINAL_EXIT")
                if drift:
                    ui.need(ui.stamp(home) == changed, "RESUME_DRIFT_REFUSAL_NO_WRITE")
                    os.utime(leaf, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
                return first, ui.exact(out)
            finally:
                if child.poll() is None:
                    child.kill()
                    child.wait(timeout=6)


def verify(ui, browser, installed, under, modules, report):
    report["phase"] = "RESUME_SAME_BROWSER"
    home, folder, args = _create(ui, browser, installed, under/"R46", modules)
    other_home, other_folder, other_args = _create(ui, browser, installed, under/"O46", modules)
    launch = installed / "preview/launch.py"
    cwd = under / "C46"
    cwd.mkdir()
    baseline = ui.stamp(home)
    orig = ui.stamp(home / "source"), ui.stamp(home / "work")

    def refusal(row, name):
        ui.need(row["status"] == "HOLD" and row["restored"] is False
                and row["release"] is False and ui.stamp(home) == baseline,
                "RESUME_REFUSED_" + name)

    def direct(names):
        proc = oracle.run(launch, cwd, VERB, *names)
        ui.need(proc.returncode == 2 and not (proc.stdout and proc.stderr), "RESUME_REFUSED_WIRE")
        return ui.exact(proc.stdout or proc.stderr)

    report["phase"] = "RESUME_NEGATIVES"
    refusal(direct((*args[:-1], oracle.wrong(args[-1]))), "WRONG_INTENT")
    wrong_id = "0" * 32 if args[3] != "0" * 32 else "1" * 32
    refusal(direct((*args[:3], wrong_id, *args[4:])), "OTHER_TRANSACTION")
    first, cancel = _finish(ui, launch, cwd, home, folder, args, lambda _: "CANCEL")
    refusal(cancel, "CANCEL")
    _, stale = _finish(ui, launch, cwd, home, folder, args, lambda _: first["challenge"])
    refusal(stale, "STALE")
    other_before = ui.stamp(other_home)
    foreign, foreign_denied = _finish(ui, launch, cwd, other_home, other_folder, other_args, lambda _: "CANCEL")
    ui.need(foreign_denied["status"] == "HOLD" and foreign_denied["restored"] is False
            and ui.stamp(other_home) == other_before, "RESUME_OTHER_CANCEL_NO_WRITE")
    _, other_ticket = _finish(ui, launch, cwd, home, folder, args, lambda _: foreign["challenge"])
    refusal(other_ticket, "OTHER_TRANSACTION_TICKET")
    _, eof = _finish(ui, launch, cwd, home, folder, args, lambda _: None)
    refusal(eof, "EOF")
    _, expired = _finish(ui, launch, cwd, home, folder, args, None, expiry=True)
    refusal(expired, "EXPIRED")
    _, drift = _finish(ui, launch, cwd, home, folder, args, lambda token: token, drift=True)
    refusal(drift, "DRIFT")
    rejected = folder / "rejected.bin"
    rejected.write_bytes(oracle.CHANGED)
    conflict = ui.stamp(home)
    row = direct(args)
    ui.need(row["status"] == "HOLD" and row["restored"] is False
            and row["release"] is False and conflict == ui.stamp(home), "RESUME_OCCUPIED")
    rejected.unlink()
    ui.need(ui.stamp(home) == baseline, "RESUME_CONTROL_CLEANUP")

    report["phase"] = "RESUME_ACTUAL_RESTORE"
    _, recovered = _finish(ui, launch, cwd, home, folder, args, lambda token: token)
    ui.need(recovered["status"] == "HOLD" and recovered["reason"] == "INTERRUPTED_APPLYING"
            and recovered["restored"] is True and recovered["release"] is False
            and (folder / "work.py").read_bytes() == oracle.ORIGINAL
            and orig == (ui.stamp(home / "source"), ui.stamp(home / "work")), "RESUME_RESTORED_BYTES")
    baseline = ui.stamp(home)
    readback = bounded.status(launch, cwd, args, "HOLD")
    ui.need(readback["reason"] == "INTERRUPTED_APPLYING" and readback["restored"] is True
            and readback["release"] is False and baseline == ui.stamp(home), "RESUME_FRESH_STATUS")
    refusal(direct(args), "REPEAT")
    report["resume_046"] = dict(status="INSTALLED_WORKSPACE_RESUME_PASS_046",
        same_browser_locator_and_recovery=True, pinned_execution_child_hard_exit=74,
        journal_before="APPLYING", confirmation="FRESH_LOCAL_SCRIPTED_NOT_HUMAN_OR_EXTERNAL",
        recovered="HOLD_RESTORED", isolated_bytes_restored=True,
        source_and_neighboring_snapshot_unchanged=True, no_resume_rerun=True,
        negative=["wrong_intent", "other_transaction", "cancel", "stale", "eof",
                  "other_transaction_ticket", "expiry", "controlled_mtime_drift", "occupied_rejected_leaf", "repeat"],
        no_system_wide_telemetry=True, release=False, formal_acceptance=False)


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "--fault-wrapper":
        raise SystemExit(2)
    _fault_wrapper(Path(sys.argv[2]).resolve(strict=True))
