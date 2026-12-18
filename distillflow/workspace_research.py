"""One installed Windows research session over two fixed public tasks.

W04 gates the window, never grants W10 access. The synthetic project writer
exists only during setup. Only TaskReuse can spend a selected W03 read.
"""
from base64 import b64decode
from html import escape
from math import isfinite
import secrets
from time import monotonic

from . import task_reuse as reuse
from .control import Operation
from .execution import SyntheticBroker
from .intent import Source, Span, render_intent
from .lifecycle import Lifecycle
from .research import PIN, _read_witness
from .state import FixtureAuthority, Session, State, canonical, digest
from .workspace import read_workspace_summary
from .workspace_preview import LIFETIME, _MAX_RESPONSE, _Panel, _decode, _need, _page, _pair_page


_ACTOR = Session("fixture-operator", "fixture-w10")
_WINDOW = Session("fixture-window", "fixture-workspace")
_TASK = "fixture-prepare"
_CURRENT = b"Goal: run\r\nRequirement: Do not save backups\r\nRequirement: Keep logs\r\n"
_CASES = {"/discover": _CURRENT,
          "/unmatched": _CURRENT.replace(b"Do not save backups", b"Do not delete logs")}


def _seed(state, broker):
    """Create the reviewed 030 fixture before dropping project write access."""
    state.create_project(_ACTOR)
    reuse.register_examples(state, _ACTOR)
    p = broker.policy
    p.set_task(_ACTOR, "fixture-seed", 1)
    bodies = (b"Goal: run\nRequirement: Do not save backups",
              b"Goal: run\nSuggestion: Do save\nRequirement: Do not save")
    for example, raw in zip(reuse._EXAMPLES, bodies, strict=True):
        pin = example.pin
        _need(digest(raw) == pin.content_sha256 and len(raw) == pin.byte_count)
        op = Operation(_ACTOR, "fixture-seed", 1, "write", pin.resource, 0,
                       pin.classification, payload=raw, expected_digest=digest(b""))
        broker.perform(op, p.approve(op, owner_scope_ref="fixture-seed"))
    state.authority.set_grant(_ACTOR, read=True)


class ResearchPanel:
    research, half = True, False
    session, task = _ACTOR, _TASK
    _form = _Panel._form

    def __init__(self, home, deadline):
        self.deadline, self.until = deadline, min(deadline, monotonic() + 90)
        self.phase, self.code = "pair", secrets.token_hex(8)
        self.nonce = self.lane = self.receipt_sha256 = self._page_pin = None
        self._approval_seed = None
        self.observed = "NO_READ_REQUESTED"
        self.authority = FixtureAuthority()
        self.authority.set_grant(_ACTOR, read=True, write=True)
        self.state = State(home / "research.sqlite3", self.authority, create=True)
        self.window = None
        try:
            self.broker = SyntheticBroker(self.authority)
            self.policy = self.broker.policy
            _seed(self.state, self.broker)
            self.epoch = self.authority.acl_revision
            # Lifecycle.cancel writes its journal. Do not keep (or restore)
            # a project write grant for the sake of stopping the window.
            control = FixtureAuthority()
            control.set_grant(_WINDOW, read=True, write=True)
            self.window = State(home / "window.sqlite3", control, create=True)
            self.window.create_project(_WINDOW)
            self.life = Lifecycle(self.window)
            self.window_epoch = control.acl_revision
            self.life.configure(_WINDOW, global_limit=0, account_limits={"fixture": 0},
                                project_limits={_WINDOW.project_id: 0}, task_limit=0, attempt_limit=0,
                                verification_reserve=0, max_active=1, max_attempts=1, max_seconds=LIFETIME)
            self.life.task(_WINDOW, _TASK, 1, LIFETIME)
        except BaseException:
            self.state.close()
            if self.window is not None:
                self.window.close()
            raise

    def _gate(self):
        w, a = self.window, self.authority
        _need(self.life.state is w and self.life.a is w.authority
              and w.authority.acl_revision == self.window_epoch and not w._closed
              and w.authority._lease is w._lease and not w._db.in_transaction)
        w._assert_writer()
        w._check(_WINDOW, "read")
        w.authority.check_water(w._water())
        t = self.life._task(self.life._load(), _WINDOW, _TASK)
        _need(t["task"] == _TASK and t["project"] == _WINDOW.project_id
              and type(t["revision"]) is int and t["revision"] == 1 and t["stopped"] is False
              and type(t["deadline"]) is float and isfinite(t["deadline"]))
        _need(self.session == _ACTOR and self.task == _TASK
              and a is self.state.authority is self.policy.authority
              and self.broker.policy is self.policy and a.acl_revision == self.epoch
              and not a.permits(_ACTOR, "write") and a._lease is self.state._lease
              and not self.state._closed and not self.state._db.in_transaction
              and read_workspace_summary(self.state, _ACTOR) == {"schema_version": "1", "revision": 2})
        self.state._assert_writer()
        a.check_water(self.state._water())
        if self.lane is not None:
            _need(self.lane._broker is self.broker and self.lane._state is self.state
                  and self.lane._actor == _ACTOR and self.lane._revision == 1
                  and self.source.raw == _CASES[self.case])
            if self.case == "/discover":
                _need(self.lane._selected(self.source) == reuse._EXAMPLES[0]
                      and self.lane._selection == self.selection)
            else:
                _need(self.lane._current(self.source) is None)
        _need(monotonic() < min(self.deadline, self.until, t["deadline"]))

    def stop(self):
        self.phase, self.code, self.nonce, self._page_pin = "closed", None, None, None
        self._approval_seed = None
        if self.state._closed:
            return
        try:
            if self.lane is not None:
                self.lane._close()
                self.policy.stop(_ACTOR, _TASK)
        finally:
            try:
                self.life.cancel(_WINDOW, _TASK)
            finally:
                self.state.close()
                self.window.close()

    def _approval_nonce(self):
        _need(self._approval_seed is not None and self.case == "/discover")
        return digest(canonical(["READ_REFERENCE_AND_COMPILE_UNSENT", self._approval_seed,
                                 self.case, self.source.task_id, self.source.sha256,
                                 self.selection, self.lane._read(PIN).binding(), self.epoch]))[:48]

    def _discover(self, path):
        self.case = path
        self.source = Source.capture(_TASK, _CASES[path], (Span("literal", 6, 9),))
        self.lane = reuse.TaskReuse(self.state, self.broker, _ACTOR, self.source, 1)
        result = self.lane.discover(self.source)
        _need(result["read_observation"] == "NO_READ_REQUESTED"
              and result["formal_acceptance"] is False and not self.policy._tickets
              and len(self.broker.fixture_effects()) == 2)
        task = f'<pre id="current">{escape(self.source.raw.decode())}</pre>'
        notice = '<p>仅核对任务与登记信息，尚未请求历史正文。NO_READ_REQUESTED</p>'
        if result["status"] == "NO_MATCH":
            _need(path == "/unmatched" and result["reason"] == "GOAL_OR_CONSTRAINT_NOT_APPLICABLE")
            self.phase = "done"
            return ('<h1>没有适用的参考 · NO_MATCH</h1>' + task + notice +
                    '<p>目标或约束不符，证据不足。未批准读取。</p>')
        _need(path == "/discover" and result["status"] == "MATCH"
              and result["reason"] == reuse._EXAMPLES[0].purpose)
        self.selection = self.lane._selection
        self._approval_seed = secrets.token_hex(24)
        self.nonce = self._approval_nonce()
        self.phase = "approve"
        return ('<h1>找到一条参考 · MATCH</h1>' + task + notice +
                f'<p>运行且不保存备份 · {escape(result["reason"])}。</p>'
                '<p id="research-unsent-purpose" data-purpose="READ_REFERENCE_AND_COMPILE_UNSENT">'
                '是否批准一次读取这条本地公开样例（W06 第 67 行），并在本机配对页生成、预览 W06 离线指令？'
                '旧例独立，仅供参考。不发送、不执行、不保存预览。不同意请停止。</p>'
                + self._form("approve", "批准读取并预览离线指令"))

    def _verify_delivery(self):
        # The ticket is spent. Check live context, approval record and expiry,
        # not ticket availability. No second read of FixtureFile.content.
        self._gate()
        _need(self.lane._file(PIN) is self.asset and len(self.broker.fixture_effects()) == 3
              and not self.policy._tickets and self.observed == "RECORDED"
              and digest(canonical(self.authority._audit[self.sequence - 1])) == self.receipt_sha256)
        self.lane._check_approval(self.operation)

    def _report(self):
        lane = self.lane
        self.asset = lane._file(PIN)
        self.operation = lane._read(PIN)
        lane.approve(self.policy)
        self._gate()
        self.observed = "UNVERIFIED"
        out = lane.prepare(self.source)
        observed = out.get("read_observation")
        if observed in ("NO_READ_REQUESTED", "NO_ACCEPTED_READ", "RECORDED"):
            self.observed = observed
        _need(out["status"] == "PREPARED" and self.observed == "RECORDED")
        self.sequence = out["read_receipt_ref"]
        _need(type(self.sequence) is int and 0 < self.sequence <= len(self.authority._audit))
        receipt = self.authority._audit[self.sequence - 1]
        proof = _read_witness(self.operation, {"receipt": receipt})
        _need(proof and receipt["sequence"] == self.sequence and receipt["approval_ref"] == lane._approval
              and receipt["acl_epoch"] == self.epoch and receipt["before_digest"] == PIN.content_sha256)
        self.receipt_sha256 = digest(canonical(receipt))
        # Validate the complete canonical payload against the reviewed public
        # bytes and source before projecting only the allowed display fields.
        raw = out["candidate"].encode()
        doc = _decode(raw)
        ref = doc["history_reference"]
        old = b64decode(ref["original_b64"], validate=True)
        current = b64decode(doc["current_original_b64"], validate=True)
        _need(current == self.source.raw and raw == reuse._material(self.source, PIN, old))
        expected = dict(status="PREPARED", reason=reuse._EXAMPLES[0].purpose, read_observation="RECORDED",
                        candidate=raw.decode(), output_sha256=digest(raw), selection_sha256=self.selection,
                        formal_acceptance=False, **proof)
        _need(canonical(out) == canonical(expected))
        constraints = "\n".join(r["text"] for r in doc["current"]["records"] if r["role"] == "confirmed")
        source = ref["source"]
        locator = f'{source["history_commit"]}:{source["history_path"]}:{reuse._EXAMPLES[0].line}'
        packet = _unsent_packet(self.source, doc, PIN, _reference_metadata(PIN, reuse._EXAMPLES[0].line))
        request = packet["instruction_request"]
        instruction = b64decode(request["original_b64"], validate=True).decode("utf-8")
        self.phase = "done"
        return ('<h1>本地研究报告 · PREPARED</h1><p>待验证，未发送。合成读回执不代表正式验证。</p>'
                f'<h2>当前任务原文</h2><pre id="current">{escape(current.decode())}</pre>'
                f'<h2>硬约束</h2><pre id="constraints">{escape(constraints)}</pre>'
                f'<p>匹配理由：运行且不保存备份 · {escape(out["reason"])}</p>'
                f'<h2>旧例 · {escape(ref["role"])}</h2><p>只作参考，不是当前指令。</p>'
                f'<pre id="reference">{escape(old.decode())}</pre>'
                f'<p>公开来源</p><pre id="history">{escape(locator)}</pre>'
                f'<p>本次读取凭据摘要</p><code id="receipt">{self.receipt_sha256}</code>'
                '<details id="research-unsent"><summary>W06 离线指令预览 · UNSENT</summary>'
                f'<pre id="research-instruction" data-sha256="{request["sha256"]}" '
                f'data-source-sha256="{request["source_sha256"]}">{escape(instruction)}</pre></details>')

    def present(self, html):
        """Final one-shot gate before the transport sends; not an atomic send."""
        with self.authority._lock, self.life.a._lock:
            try:
                _need(self.phase != "closed" and digest(html.encode()) == self._page_pin)
                self._page_pin = None
                if self.receipt_sha256:
                    self._verify_delivery()
                    return min(self.until, self.lane._expires)
                self._gate()
                return self.until
            except Exception:
                self.phase = "closed"
                self.authority._record(_ACTOR, "workspace", "hold", read_observation=self.observed)
                raise

    def handle(self, method, path, body):
        with self.authority._lock, self.life.a._lock:
            if method == "GET":
                _need(self.phase == "pair" and path == "/" and not body)
                self._gate()
                html = _pair_page()
                self._page_pin = digest(html.encode())
                return html
            _need(method == "POST")
            if self.phase == "pair":
                _need(path == "/pair" and self.code and secrets.compare_digest(
                    body, b"code=" + self.code.encode()))
                self.code = None
            else:
                _need(self.nonce and secrets.compare_digest(body, b"nonce=" + self.nonce.encode())
                      and (path == "/stop" or (self.phase == "choose" and path in _CASES)
                           or (self.phase == "approve" and path == "/approve")))
                if path == "/approve":
                    _need(secrets.compare_digest(self.nonce, self._approval_nonce()))
                self.nonce = self._approval_seed = None
            self.phase = "closed"
            if path == "/stop":
                self.stop()
                return _page("<h1>已停止</h1><p>不撤回已经完成的读取。</p>")
            try:
                self._gate()
                self.nonce = secrets.token_hex(24)
                if path == "/pair":
                    self.phase = "choose"
                    content = ('<h1>本地研究 · 公开合成样例</h1>'
                               '<p>选择当前任务，先检查是否有适用参考。此步不批准读取历史正文。</p>'
                               f'<h2>任务 A</h2><pre>{escape(_CURRENT.decode())}</pre>'
                               + self._form("discover", "检查任务 A")
                               + f'<h2>任务 B</h2><pre>{escape(_CASES["/unmatched"].decode())}</pre>'
                               + self._form("unmatched", "检查任务 B"))
                elif path in _CASES:
                    content = self._discover(path)
                else:
                    content = self._report()
                html = _page(content + self._form("stop", "停止") +
                             '<p><small>单步最多 60 秒，合计 180 秒。停止不撤回已读内容。</small></p>')
                _need(len(html.encode("utf-8")) <= _MAX_RESPONSE)
                if self.receipt_sha256:
                    self._verify_delivery()
                else:
                    self._gate()
                self.until = min(self.deadline, monotonic() + 60)
                self._page_pin = digest(html.encode())
                return html
            except Exception:
                self.phase, self.nonce, self._page_pin, self._approval_seed = "closed", None, None, None
                if self.lane is not None:
                    self.lane._close()
                self.authority._record(_ACTOR, "workspace", "hold", read_observation=self.observed)
                raise


# Fixed public inputs, not a locator for any historical body. The same existing
# TaskReuse selector decides which metadata (if any) matches all constraints.
_MACHINE_CASES = {
    "no-backups": b"Goal: run\nRequirement: Do not save backups\n",
    "no-save": b"Goal: run\nSuggestion: Do save\nRequirement: Do not save\n",
    "no-backups-variant": _CURRENT,
    "unmatched": b"Goal: inspect\nRequirement: Do not save backups\n",
    "unknown-constraint": _CURRENT + b"Requirement: Keep all notes\r\n",
}
_MACHINE_LEAF = "research.sqlite3"
_MACHINE_STATE_FILES = tuple(_MACHINE_LEAF + suffix for suffix in ("", "-wal", "-shm"))


def _machine_state_identity(home):
    """Pin the service's own SQLite objects without reading their content."""
    import stat

    identities = []
    for name in _MACHINE_STATE_FILES:
        item = (home / name).lstat()
        _need(stat.S_ISREG(item.st_mode) and item.st_nlink == 1
              and item.st_ino != 0
              and not getattr(item, "st_file_attributes", 0) & 0x400)
        identities.append((item.st_dev, item.st_ino))
    _need(len(set(identities)) == len(_MACHINE_STATE_FILES))
    return tuple(identities)


def _machine_hold(reason, observed="NO_READ_REQUESTED"):
    return dict(status="HOLD", reason=reason, read_observation=observed, formal_acceptance=False)


def _reference_metadata(pin, line):
    return dict({key: getattr(pin, key) for key in
                 ("resource", "version", "content_sha256", "history_commit", "history_path")},
                line=line)


def _unsent_packet(source, doc, pin, reference):
    from base64 import b64encode
    original = b64decode(doc["current_original_b64"], validate=True)
    _need(original == source.raw and digest(original) == source.sha256)
    proposed = canonical(doc["current"])
    rendered = render_intent(source, representation="json", limit=reuse.RENDER_LIMIT,
                             proposed_json=proposed, allow_raw_fallback=False)
    _need(rendered.mode == "json" and rendered.payload == proposed
          and rendered.source_sha256 == source.sha256)
    ref = doc["history_reference"]
    history = b64decode(ref["original_b64"], validate=True)
    sha = digest(history)
    _need(ref["role"] == "reference_only" and sha == pin.content_sha256
          and sha == reference["content_sha256"] and len(history) == pin.byte_count)
    packet = dict(status="UNSENT", read_observation="RECORDED", formal_acceptance=False,
                  dispatch=False, release=False,
                  instruction_request=dict(original_b64=b64encode(rendered.payload).decode("ascii"),
                                           sha256=digest(rendered.payload), source_sha256=source.sha256),
                  reference_only=dict(role="reference_only", original_b64=ref["original_b64"],
                                      sha256=sha, source=reference))
    _need(len(canonical(packet)) <= 65536)
    return packet


_MACHINE_PAIR = ("no-backups", "no-save")


def _machine_turn(lane, source, home, *, authority, broker, policy, epoch, state_identity,
                  before, deadline, recheck, emit, read, unsent, marker):
    from hmac import compare_digest

    observed = "NO_READ_REQUESTED"
    try:
        with authority._lock:
            found = lane.discover(source)
            _need(not policy._tickets and len(broker.fixture_effects()) == before)
            if found["status"] != "MATCH":
                return found
            example = lane._selected(source)
            pin, selection = example.pin, lane._selection
            if marker:
                _need(pin == reuse._EXAMPLES[marker['turn'] - 1].pin)
            asset = lane._file(pin)
            operation = lane._read(pin)
            reference = _reference_metadata(pin, example.line)

        def gate():
            _need(monotonic() < deadline and recheck(_MACHINE_STATE_FILES)
                  and _machine_state_identity(home) == state_identity
                  and authority.acl_revision == epoch
                  and not authority.permits(_ACTOR, "write")
                  and lane._selected(source) == example and lane._selection == selection
                  and lane._file(pin) is asset)

        prefix = "CONFIRM UNSENT REFERENCE REQUEST " if unsent else "CONFIRM REFERENCE PREPARE "
        domain = "DF.052.UNSENT_REFERENCE_REQUEST" if unsent else "DF.051.REFERENCE_ONLY"
        challenge = prefix + digest(canonical([
            domain, secrets.token_hex(32), source.sha256, selection, epoch, deadline,
            *([marker] if marker else [])]))
        with authority._lock:
            gate()
            emit(dict(found, task_original=source.raw.decode(), task_sha256=source.sha256,
                      reference=reference, confirm=challenge, timeout_seconds=30, **marker,
                      **({"purpose": "READ_REFERENCE_AND_COMPILE_UNSENT"} if unsent else {})))
        try:
            answer = read(deadline - monotonic())
        except (OSError, ValueError, TimeoutError):
            answer = None
        if type(answer) is not bytes or not compare_digest(answer, challenge.encode("ascii")):
            return _machine_hold("NOT_CONFIRMED")
        with authority._lock:
            gate()
            lane.approve(policy, ttl_seconds=max(1, min(30, int(deadline - monotonic()))))
            gate()
            observed = "UNVERIFIED"
            out = lane.prepare(source)
            if out.get("read_observation") in ("NO_READ_REQUESTED", "NO_ACCEPTED_READ",
                                               "RECORDED", "UNVERIFIED"):
                observed = out["read_observation"]
            effects = broker.fixture_effects()
            if (len(effects) == before + 1 and
                    (not marker or effects[before].get("operation_digest") == operation.binding())):
                observed = "RECORDED"
            _need(out["status"] == "PREPARED" and observed == "RECORDED"
                  and len(broker.fixture_effects()) == before + 1 and not policy._tickets)
            gate()
            lane._check_approval(operation)
            raw = out["candidate"].encode("utf-8")
            doc = _decode(raw)
            history = b64decode(doc["history_reference"]["original_b64"], validate=True)
            _need(raw == reuse._material(source, pin, history)
                  and out["output_sha256"] == digest(raw)
                  and out["selection_sha256"] == selection)
            packet = (_unsent_packet(source, doc, pin, reference) if unsent else
                      {k: out[k] for k in ("status", "reason", "read_observation",
                                           "formal_acceptance", "candidate", "output_sha256")})
            gate()
            packet.update(marker)
            _need(not marker or len(canonical(packet)) <= 65536)
            lane._check_approval(operation)
            emit(packet)
            return None
    except (Exception, KeyboardInterrupt):
        return _machine_hold("REFERENCE_UNAVAILABLE", observed)


def _machine_prepare(case, home, *, recheck, emit, read, unsent=False, pair=False):
    from contextlib import closing

    marker = dict(turn=1, sequence_sha256=secrets.token_hex(32)) if pair else {}
    deadline = monotonic() + 30
    observed = "NO_READ_REQUESTED"
    try:
        _need((case is None if pair else case in _MACHINE_CASES)
              and recheck(()) and not any(home.iterdir()))
        cases = _MACHINE_PAIR if pair else (case,)
        authority = FixtureAuthority()
        authority.set_grant(_ACTOR, read=True, write=True)
        with closing(State(home / _MACHINE_LEAF, authority, create=True)) as state:
            broker = SyntheticBroker(authority)
            _seed(state, broker)
            # One live WAL connection, one keeper lease and one seeded catalogue.
            _need(recheck(_MACHINE_STATE_FILES))
            state_identity = _machine_state_identity(home)
            policy = broker.policy
            epoch = authority.acl_revision
            for ordinal, fixed_case in enumerate(cases, 1):
                observed = "NO_READ_REQUESTED"
                if pair:
                    marker = dict(turn=ordinal, sequence_sha256=marker["sequence_sha256"])
                    deadline = monotonic() + 30
                source = Source.capture(_TASK, _MACHINE_CASES[fixed_case])
                lane = reuse.TaskReuse(state, broker, _ACTOR, source, ordinal)
                try:
                    result = _machine_turn(
                        lane, source, home, authority=authority, broker=broker,
                        policy=policy, epoch=epoch, state_identity=state_identity,
                        before=len(_MACHINE_PAIR) + ordinal - 1, deadline=deadline,
                        recheck=recheck, emit=emit, read=read, unsent=unsent or pair,
                        marker=marker)
                finally:
                    lane._close()
                if result is not None:
                    if pair and result["status"] != "HOLD":
                        result = _machine_hold("REFERENCE_UNAVAILABLE", result["read_observation"])
                    return dict(result, **marker)
                observed = "RECORDED"
                if pair:
                    _need(not policy._tickets)
                    # Only opaque sequence metadata passes to the next new lane.
                    del source, lane, result
        return None
    except (Exception, KeyboardInterrupt):
        return dict(_machine_hold("REFERENCE_UNAVAILABLE", observed), **marker)


def machine_main(case, raw_work, *, recheck, unsent=False, pair=False):
    from pathlib import Path
    from .handoff_review_cli import _emit, _read_line

    work = Path(raw_work)
    result = _machine_prepare(case, work, recheck=recheck, emit=_emit, read=_read_line,
                              unsent=unsent, pair=pair)
    if result is None:
        return 0
    _emit(result)
    return 0 if result["status"] == "NO_MATCH" else 2
