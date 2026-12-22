"""Private register-v2 adapter. No CLI, synthetic consent option, or trust anchor."""
from contextlib import asynccontextmanager
from threading import Event, get_ident
from time import monotonic

import anyio

from native_register_v2 import _commit_reply, _registration_core


def _async_context(core, selected, permit, *, clock):
    """Keep blocking native preparation/guards on one worker; send only on owner."""
    @asynccontextmanager
    async def hold():
        owner = get_ident()
        challenge_ready, result_ready = anyio.Event(), anyio.Event()
        replied, release = Event(), Event()
        challenge_data = None
        reply = False
        write_error = None
        result = None
        error = None

        def exchange(fd, challenge):
            # On worker: expose a borrowed fd; never grant or write here.
            nonlocal challenge_data
            if challenge_data is not None:
                raise RuntimeError("REPEATED_NATIVE_CHALLENGE")
            challenge_data = (fd, challenge)
            anyio.from_thread.run_sync(challenge_ready.set)
            replied.wait()
            if write_error is not None:
                raise write_error
            return reply

        def worker():
            nonlocal result, error
            try:
                with core(exchange)(selected) as registered:
                    result = registered
                    anyio.from_thread.run_sync(result_ready.set)
                    release.wait()
            except Exception as exc:
                error = exc
            finally:
                anyio.from_thread.run_sync(challenge_ready.set)
                anyio.from_thread.run_sync(result_ready.set)

        async def run():
            await anyio.to_thread.run_sync(worker)

        async with anyio.create_task_group() as nursery:
            nursery.start_soon(run)
            try:
                await challenge_ready.wait()
                if challenge_data is not None:
                    fd, challenge = challenge_data
                    grant = None
                    with anyio.move_on_after(max(0, challenge.deadline - clock())):
                        grant = await permit(challenge)
                        await anyio.lowlevel.checkpoint_if_cancelled()
                    if get_ident() != owner:
                        raise RuntimeError("REGISTER_V2_WRITE_OWNER")
                    # The live grant rechecks cancellation/EOF as part of take().
                    # No yield or retry from claim to this single native write.
                    if clock() < challenge.deadline:
                        try:
                            reply = _commit_reply(fd, grant, challenge)
                        except Exception as exc:
                            write_error = exc
                    replied.set()
                await result_ready.wait()
                if error is None:
                    if result is None:
                        raise RuntimeError("MISSING_REGISTER_V2_RESULT")
                    yield result
            finally:
                replied.set()
                release.set()
        if error is not None:
            raise error
    return hold()


def async_native_registration(entry, request, *, clock=monotonic):
    """Return native async CM factory (selection, awaitable permit)."""
    def register(selected, permit):
        def core(exchange):
            return _registration_core(entry, request, exchange=exchange, clock=clock)
        return _async_context(core, selected, permit, clock=clock)
    return register
