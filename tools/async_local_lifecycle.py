"""Async local consent candidate: dedicated UI thread and one stdio-owner commit."""
from contextlib import asynccontextmanager
import math
from queue import Empty, Full, Queue
import re
from threading import Lock, Thread, get_ident
from time import monotonic

import anyio

from local_lifecycle import Challenge, VisibleDecision, Registered, _SingleReply, _matches, _valid
from production_read_session import NO_GRANT, create_session
from windows_pipe_writer import Control


class _UiLane:
    """Only trusted preparation and confirmation. No rule port or write callback."""
    def __init__(self, prepare, ask):
        self.jobs, self.results = Queue(1), Queue(1)
        self.lock = Lock()
        self.closed = self.busy = False
        self.thread = Thread(target=self._run, args=(prepare, ask),
                             name="distillflow-trusted-local-ui", daemon=True)
        self.thread.start()

    def _run(self, prepare, ask):
        while True:
            job = self.jobs.get()
            with self.lock:
                if job is None or self.closed:
                    return
                self.busy = True
            sequence, challenge = job
            try:
                value = prepare() if sequence == 1 else ask(challenge)
            except (Exception, KeyboardInterrupt):
                value = None
            with self.lock:
                self.busy = False
                if self.closed:
                    return
                self.results.put_nowait((sequence, value))

    async def get(self, sequence, challenge, *, alive, until):
        if not alive(until):
            return None
        self.jobs.put_nowait((sequence, challenge))
        while alive(until):
            try:
                actual, value = self.results.get_nowait()
            except Empty:
                await anyio.sleep(.02)
                continue
            if actual != sequence or not alive(until):
                return None
            return value
        return None

    def retire(self):
        with self.lock:
            self.closed = True
            pending = self.busy
            try:
                self.jobs.put_nowait(None)
            except Full:
                pass
            try:
                self.results.get_nowait()
            except Empty:
                pass
            return pending


def create_async_local_lifecycle(*, verified_reader, trusted_prepare, ask_native,
                                 verified_registration, drain_control, stopping,
                                 report=None, startup_seconds=120, consent_seconds=45,
                                 session_seconds=120, clock=monotonic):
    """Bind a trusted internal async registration backend, not the old sync CM.

    Both UI callbacks run on one dedicated thread, using their own native
    apartment/same-thread UI handling if required. They must never register,
    write, retain a guard for serving, or bind a session. Only this owner may
    enter the async register context, consume the confirmed reply and bind
    the returned verified kit. The backend must await cancellable/bounded I/O
    while waiting on the product, and take+write at one owner boundary.
    """
    owner = get_ident()
    if (not all(callable(x) for x in (verified_reader, trusted_prepare, ask_native,
                                       verified_registration, drain_control, clock))
            or not all(type(x) in (float, int) and 0 < x <= 900
                       for x in (startup_seconds, consent_seconds, session_seconds))
            or consent_seconds > 45):
        raise ValueError("TRUSTED_UI_CONFIGURATION_REQUIRED")

    def owned():
        if get_ident() != owner:
            raise RuntimeError("TRANSPORT_OWNER_REQUIRED")

    def now():
        tick = clock()
        if type(tick) not in (int, float) or not math.isfinite(tick):
            raise ValueError("HOLD_CLOCK")
        return tick

    startup_deadline = now() + startup_seconds
    editor, local = create_session(verified_reader=verified_reader,
        startup_timeout=startup_seconds, session_timeout=session_seconds, clock=clock)
    begun = False
    registration_claimed = False

    def alive(until):
        owned()
        return (not stopping.is_set() and now() < min(startup_deadline, until)
                and local.poll_phase() == NO_GRANT
                and drain_control(None) is Control.CLEAR)

    @asynccontextmanager
    async def lifespan():
        nonlocal begun, registration_claimed
        owned()
        if begun or not alive(startup_deadline):
            local.decline()
            yield False
            return
        begun = True
        lane = _UiLane(trusted_prepare, ask_native)
        permitted = None
        asked = repeated = False

        async def permit(challenge):
            nonlocal asked, permitted, repeated
            owned()
            if asked:
                repeated = True
                local.decline()
                return None
            asked = True
            if (type(challenge) is not Challenge or challenge.selection != selection
                    or type(challenge.nonce) is not str or not re.fullmatch(r"[a-f0-9]{32}", challenge.nonce)
                    or type(challenge.confirmation_id) is not str
                    or not re.fullmatch(r"[a-f0-9]{32}", challenge.confirmation_id)
                    or type(challenge.deadline) not in (int,float)
                    or not math.isfinite(challenge.deadline)):
                return None
            start = now()
            if not start < challenge.deadline <= start + 45:
                return None
            deadline = min(challenge.deadline, start + consent_seconds)
            decision = await lane.get(2, challenge, alive=alive, until=deadline)
            if (type(decision) is not VisibleDecision or decision.accepted is not True
                    or decision.challenge != challenge or not alive(deadline)):
                return None

            def claim(observed):
                nonlocal permitted, registration_claimed
                owned()
                if observed != challenge or repeated or not alive(deadline):
                    return None
                permitted = challenge
                registration_claimed = True  # A private write may now take effect.
                return ("CONFIRM REGISTER " + challenge.confirmation_id + "\n").encode("ascii")
            return _SingleReply(claim)

        try:
            selection = await lane.get(1, None, alive=alive, until=startup_deadline)
            if not _valid(selection) or not alive(startup_deadline):
                local.decline()
                yield False
                return
            registration = verified_registration(selection, permit)
            if not (hasattr(registration,"__aenter__") and hasattr(registration,"__aexit__")):
                raise RuntimeError("ASYNC_REGISTRATION_REQUIRED")
            async with registration as completed:
                if completed is None:
                    if permitted is not None or repeated:
                        raise RuntimeError("HOLD_REGISTRATION_OUTCOME_UNKNOWN")
                    local.decline()
                    yield False
                    return
                kit, directory, result = completed
                if (permitted is None or repeated or type(result) is not Registered
                        or result.challenge != permitted or type(result.descriptor_sha256) is not str
                        or not re.fullmatch(r"[a-f0-9]{64}", result.descriptor_sha256)
                        or not _matches(kit, selection)):
                    raise RuntimeError("HOLD_REGISTRATION_RECEIPT_UNVERIFIED")
                if not alive(startup_deadline):
                    raise RuntimeError("REGISTERED_SERVE_HOLD_75")
                with local.bind_confirmed(kit, directory=directory) as ready:
                    if not ready:
                        raise RuntimeError("REGISTERED_SERVE_HOLD_75")
                    yield True
        finally:
            local.decline()
            pending = lane.retire()
            if report is not None:
                report("UI_PENDING_EXTERNAL_CLEANUP" if pending else "UI_WORKER_IDLE_OR_EXITED")

    lifespan.registration_claimed = lambda: registration_claimed
    return editor, local, lifespan
