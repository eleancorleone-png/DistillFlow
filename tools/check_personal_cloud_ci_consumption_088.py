"""Unshipped 088 protected Windows CI synthetic consumption witness."""
import ctypes as C
from ctypes import wintypes as W
from contextlib import ExitStack
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import threading

MARKER = "DF_CI_CONSUMPTION_WITNESS_088"
OWN = Path(__file__)
ANCHOR = OWN.parent.parent
STATE = ANCHOR / "consumption-088"
GROUPS = {"race": "a", "interruption": "b"}
prior = None
phase = "launch"
last_native_move_error = None


class ChildHold(Exception):
    def __init__(self, row, scenario, mode, milestone):
        self.detail = dict(pid=row["pid"], reason=row["reason"], winerror=row.get("winerror"),
                           phase=row.get("phase"), move_error=row.get("move_error"), scenario=scenario, mode=mode,
                           expected_milestone=list(milestone))


def emit(**result):
    print(json.dumps(dict(marker=MARKER, **result), sort_keys=True), flush=True)


def packed(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode("ascii")


def open_ident(f, stack, path, directory, *, share=1):
    h = stack.enter_context(prior.opened(f, path, share=share))
    return prior.identity(f, path, h, directory=directory), h


def context(f, stack, *, held_state=None):
    for path in (ANCHOR.parent, ANCHOR.parent / "scratch", ANCHOR / "tools",
                 ANCHOR / "admission-086"):
        open_ident(f, stack, path, True)
    for path in (OWN, OWN.with_name("check_personal_cloud_ci_admission_086.py")):
        open_ident(f, stack, path, False)
    anchor_id, _ = open_ident(f, stack, ANCHOR, True)
    # Permit destination-directory write opens for rename, but never share delete.
    state_id, state_handle = open_ident(f, stack, STATE, True, share=3)
    if held_state is not None:
        held_state.append(state_handle)
    plan, plan_sha = prior.document(f, stack, ANCHOR / "admission-086.json")
    launch, launch_sha = prior.document(f, stack, ANCHOR / "launch-086.json")
    observed = dict(token={"sid": launch["sid"]}, anchor_id=anchor_id, sets=[])
    prior.need(len(plan["sets"]) == 2, "WRONG_SET_COUNT")
    for name, entry in zip(("a", "b"), plan["sets"], strict=True):
        group = ANCHOR / "admission-086" / name
        root = ANCHOR.parent / "scratch" / ("admit-086-" + name)
        open_ident(f, stack, group, True)
        root_id, _ = open_ident(f, stack, root, True)
        prior.need(not any(root.iterdir()), "NONEMPTY_TARGET")
        data = []
        for leaf in prior.NAMES:
            native_id, handle = open_ident(f, stack, group / leaf, False)
            data.append(dict(name=leaf, id=native_id,
                             sha256=hashlib.sha256(prior.read(f, handle)).hexdigest()))
        observed["sets"].append(dict(name=name, root_path=str(root),
                                     root_id=root_id, inputs=data))
    prior.validate(plan, launch, observed)
    prior.need(observed["sets"][0]["root_id"] != observed["sets"][1]["root_id"],
               "DUPLICATE_TARGET")
    return dict(launch=launch, anchor_id=anchor_id, state_id=state_id,
                plan_sha256=plan_sha, launch_sha256=launch_sha,
                sets=[{k: v for k, v in s.items() if k != "root_path"}
                      for s in observed["sets"]])


def record(binding, scenario):
    return packed(dict(schema="DF.CI.CONSUMPTION.088/1", grant_id=scenario,
                       launch=binding["launch"], anchor_id=binding["anchor_id"],
                       state_id=binding["state_id"], plan_sha256=binding["plan_sha256"],
                       launch_sha256=binding["launch_sha256"],
                       target=next(s for s in binding["sets"] if s["name"] == GROUPS[scenario])))


def leaf(scenario, state):
    return STATE / (scenario + "." + state)


def snapshot(f, scenario, state):
    path = leaf(scenario, state)
    with ExitStack() as stack:
        try:
            h = stack.enter_context(prior.opened(f, path, share=7))
        except OSError as exc:
            if exc.winerror == 2:
                return None
            raise
        return prior.identity(f, path, h, directory=False), prior.read(f, h)


def security_hash(path):
    # Read owner and DACL metadata only; no security descriptor changes.
    get = prior.api(C.WinDLL("advapi32", use_last_error=True), "GetFileSecurityW",
                    W.BOOL, W.LPCWSTR, W.DWORD, C.c_void_p, W.DWORD,
                    C.POINTER(W.DWORD))
    required = W.DWORD()
    ok = get(str(path), 5, None, 0, C.byref(required))
    prior.need(not ok and C.get_last_error() == 122 and 0 < required.value <= 65536,
               "SECURITY_DESCRIPTOR_SIZE")
    buf = C.create_string_buffer(required.value)
    prior.wincheck(get(str(path), 5, buf, len(buf), C.byref(required)))
    return hashlib.sha256(buf.raw[:required.value]).hexdigest()


def exact(f, scenario, state, expected, pin):
    item = snapshot(f, scenario, state)
    prior.need(item is not None, "EXPECTED_" + state + "_MISSING")
    prior.need(item[0] == pin, "EXPECTED_" + state + "_WRONG_ID")
    prior.need(item[1] == expected, "STATE_ID_OR_CONTENT" if state == "READY"
               else "EXPECTED_SPENT_WRONG_CONTENT")
    prior.need(snapshot(f, scenario, "SPENT" if state == "READY" else "READY") is None,
               "AMBIGUOUS_STATE")
    return dict(identity=pin, sha256=hashlib.sha256(expected).hexdigest(),
                security_sha256=security_hash(leaf(scenario, state)))


def elevated_runner(f):
    handle = W.HANDLE()
    prior.wincheck(f["OpenProcessToken"](f["GetCurrentProcess"](), 8, C.byref(handle)))
    try:
        value, returned = W.DWORD(), W.DWORD()
        prior.wincheck(f["GetTokenInformation"](handle, 20, C.byref(value), 4,
                                                C.byref(returned)))
        prior.need(returned.value == 4 and value.value == 1, "NOT_ELEVATED_RUNNER")
    finally:
        f["CloseHandle"](handle)


def worker(f, scenario, mode, pin):
    global phase, last_native_move_error
    phase = "worker-binding"
    with ExitStack() as stack:
        held_state = []
        binding = context(f, stack, held_state=held_state)
        expected = record(binding, scenario)
        pid = os.getpid()
        if mode == "wrong":
            wrong = json.loads(expected)
            wrong["launch"]["sid"] += "-0"
            presented = packed(wrong)
        else:
            presented = expected
        if snapshot(f, scenario, "READY") is None:
            prior.need(mode == "fresh", "READY_REQUIRED")
            emit(status="DENY_SPENT", pid=pid, native_error=None,
                 state=exact(f, scenario, "SPENT", expected, pin))
            return
        phase = "worker-ready-gate"
        try:
            ready = exact(f, scenario, "READY", presented, pin)
        except prior.Reject as exc:
            if mode != "wrong" or str(exc) != "STATE_ID_OR_CONTENT":
                raise
            emit(status="DENY_BINDING", pid=pid, reason=str(exc),
                 state=exact(f, scenario, "READY", expected, pin))
            return
        prior.need(mode in ("race", "pause"), "UNEXPECTED_READY_ACCEPTANCE")
        phase = "worker-barrier"
        emit(status="STAGED", pid=pid, state=ready)
        prior.need(sys.stdin.readline() == "GO\n", "BARRIER_RELEASE")
        prior.need(prior.identity(f, STATE, held_state[0], directory=True) ==
                   binding["state_id"], "PRE_MOVE_STATE_DIRECTORY_CHANGED")
        move = prior.api(C.WinDLL("kernel32", use_last_error=True), "MoveFileExW",
                         W.BOOL, W.LPCWSTR, W.LPCWSTR, W.DWORD)
        phase = "worker-native-move"
        # No REPLACE_EXISTING, COPY_ALLOWED, or DELAY_UNTIL_REBOOT.
        C.set_last_error(0)
        moved = bool(move(str(leaf(scenario, "READY")), str(leaf(scenario, "SPENT")), 0))
        native_error = 0 if moved else C.get_last_error()
        last_native_move_error = native_error
        phase = "worker-spent-readback"
        prior.need(prior.identity(f, STATE, held_state[0], directory=True) ==
                   binding["state_id"], "POST_MOVE_STATE_DIRECTORY_CHANGED")
        state = exact(f, scenario, "SPENT", expected, pin)
        if not moved:
            prior.need(native_error in (2, 80, 183) and mode == "race", "AMBIGUOUS_NATIVE_MOVE")
            emit(status="DENY_SPENT", pid=pid, native_error=native_error, state=state)
        elif mode == "pause":
            emit(status="POST_TRANSITION", pid=pid, native_error=0, state=state)
            # No input can publish success: this process is deliberately terminated.
            threading.Event().wait(60)
            raise prior.Reject("TERMINATION_REQUIRED")
        else:
            emit(status="CONSUMED", pid=pid, native_error=0, state=state)


class Child:
    def __init__(self, stack, scenario, mode, pin):
        self.scenario, self.mode = scenario, mode
        self.proc = subprocess.Popen(
            [sys.executable, "-I", "-B", "-S", str(OWN), "--worker", scenario,
             mode, str(pin[0]), str(pin[1])],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, encoding="ascii", cwd=str(OWN.parent))
        stack.callback(self.cleanup)
        self.rows = queue.Queue()
        self.reader = threading.Thread(target=self.collect, daemon=True)
        self.reader.start()

    def collect(self):
        for line in self.proc.stdout:
            self.rows.put(line)
        self.rows.put(None)

    def row(self, *expected):
        raw = self.rows.get(timeout=30)
        prior.need(raw is not None, "CHILD_EOF")
        row = json.loads(raw)
        prior.need(row.get("marker") == MARKER and row.get("pid") == self.proc.pid,
                   "CHILD_IDENTITY")
        if row.get("status") == "HOLD":
            raise ChildHold(row, self.scenario, self.mode, expected)
        prior.need(row.get("status") in expected, "CHILD_VERDICT")
        return row

    def release(self):
        self.proc.stdin.write("GO\n")
        self.proc.stdin.flush()

    def finish(self):
        prior.need(self.proc.wait(30) == 0 and self.rows.get(timeout=30) is None,
                   "CHILD_EXIT_OR_EXTRA_OUTPUT")

    def cleanup(self):
        if self.proc.poll() is None:
            self.proc.kill()
        self.proc.wait(10)
        self.reader.join(10)
        self.proc.stdin.close()
        self.proc.stdout.close()


def orchestrate(f, stack):
    binding = context(f, stack)
    prior.need(not any(STATE.iterdir()), "NONEMPTY_CONSUMPTION_DIRECTORY")
    grants = {}
    for scenario in GROUPS:
        expected = record(binding, scenario)
        with leaf(scenario, "READY").open("xb") as output:
            output.write(expected)
        native_id, _ = snapshot(f, scenario, "READY")
        before = exact(f, scenario, "READY", expected, native_id)
        grants[scenario] = (expected, native_id, before)
    expected, pin, before = grants["race"]
    wrong = Child(stack, "race", "wrong", pin)
    rejected = wrong.row("DENY_BINDING")
    wrong.finish()
    prior.need(before == rejected["state"] == exact(f, "race", "READY", expected, pin),
               "WRONG_BINDING_TRANSITION")
    contenders = [Child(stack, "race", "race", pin) for _ in range(2)]
    staged = [c.row("STAGED") for c in contenders]
    prior.need(len({r["pid"] for r in staged}) == 2 and
               all(r["state"] == before for r in staged), "DISTINCT_BARRIER")
    for contender in contenders:
        contender.release()
    results = [c.row("CONSUMED", "DENY_SPENT") for c in contenders]
    for contender in contenders:
        contender.finish()
    prior.need(sorted(r["status"] for r in results) == ["CONSUMED", "DENY_SPENT"],
               "NOT_EXACTLY_ONCE")
    reopened = Child(stack, "race", "fresh", pin)
    race_restart = reopened.row("DENY_SPENT")
    reopened.finish()
    prior.need(all(r["state"] == before for r in [*results, race_restart])
               and exact(f, "race", "SPENT", expected, pin) == before, "RACE_END_STATE")
    expected, pin, before = grants["interruption"]
    paused = Child(stack, "interruption", "pause", pin)
    pause_staged = paused.row("STAGED")
    paused.release()
    pending = paused.row("POST_TRANSITION")
    prior.need(pending["native_error"] == 0 and paused.proc.poll() is None
               and pause_staged["state"] == pending["state"] == before,
               "INTERRUPTION_NOT_LIVE")
    paused.proc.kill()
    exit_code = paused.proc.wait(30)
    prior.need(exit_code != 0 and paused.rows.get(timeout=30) is None,
               "INTERRUPTION_NOT_TERMINATED")
    after_kill = exact(f, "interruption", "SPENT", expected, pin)
    restart = Child(stack, "interruption", "fresh", pin)
    after_restart = restart.row("DENY_SPENT")
    restart.finish()
    prior.need(after_kill == before == after_restart["state"]
               and exact(f, "interruption", "SPENT", expected, pin) == before,
               "INTERRUPTION_END_STATE")
    prior.need(context(f, stack) == binding, "PROTECTED_BINDING_CHANGED")
    emit(status="CONSUMPTION_PASS", admission=binding,
         wrong_binding=rejected,
         race=dict(staged=staged, outcomes=results, restart=race_restart,
                   success_count=1, exact_spent_denial_count=1),
         interruption=dict(staged=pause_staged, post_transition=pending,
                           exit_code=exit_code, state_after_kill=after_kill,
                           restart=after_restart, success_published=False),
         real_writer_invoked=False, formal_acceptance=False)


def ordinary(f):
    token = prior.token(f)
    paths = [OWN, STATE]
    directory_denials = 0
    # FILE_DELETE_CHILD on the directory independently of child DELETE grants.
    prior.prohibited_open(f, STATE, 0x40)
    directory_denials += 1
    for scenario in GROUPS:
        for state in ("READY", "SPENT"):
            path = leaf(scenario, state)
            if snapshot(f, scenario, state) is not None:
                paths.append(path)
    for path in paths:
        for access in (2, 4, 0x10000, 0x40000, 0x80000):
            prior.prohibited_open(f, path, access)
    emit(status="ACL_DENIED", token=token, denials=5 * len(paths) + directory_denials,
         spent_leaves_checked=len(paths) - 2)


def main():
    global prior
    try:
        if not (os.name == "nt" and sys.flags.isolated and sys.flags.dont_write_bytecode
                and sys.flags.no_site and OWN.is_absolute() and OWN.parent.name == "tools"
                and ANCHOR.name == "input"
                and OWN.name == "check_personal_cloud_ci_consumption_088.py"):
            raise ValueError("WINDOWS_PROTECTED_LAUNCH_ONLY")
        spec = importlib.util.spec_from_file_location(
            "_admission_086", OWN.with_name("check_personal_cloud_ci_admission_086.py"))
        prior = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(prior)
        f = prior.bind()
        args = sys.argv[1:]
        if args == ["--ordinary-acl"]:
            ordinary(f)
        elif args == ["--orchestrate"]:
            elevated_runner(f)
            with ExitStack() as stack:
                orchestrate(f, stack)
        elif len(args) == 5 and args[0] == "--worker":
            elevated_runner(f)
            _, scenario, mode, volume, index = args
            prior.need(scenario in GROUPS and mode in ("race", "pause", "wrong", "fresh"),
                       "WORKER_ARGUMENT")
            worker(f, scenario, mode, [int(volume), int(index)])
        else:
            raise ValueError("ARGUMENTS")
        return 0
    except ChildHold as exc:
        emit(status="HOLD", pid=os.getpid(), reason="CHILD_HOLD", child_hold=exc.detail)
        return 2
    except Exception as exc:
        cause = str(exc) if prior is not None and isinstance(exc, prior.Reject) else type(exc).__name__
        emit(status="HOLD", pid=os.getpid(), reason=cause, phase=phase,
             winerror=getattr(exc, "winerror", None), move_error=last_native_move_error)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
