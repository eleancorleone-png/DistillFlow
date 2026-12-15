"""Protected FILE launcher entry. Never dispatch R26 directly as a fallback.

Only the protected launcher supplies config, profile and the live loan. A job
must never control those arguments, Python imports, or the process image.
"""
from contextlib import ExitStack
from io import FileIO

from channel_r27 import (COMMISSION, INSPECT, Profile, client_exchange,
                         close_authority, require)
import state_continuity_r26 as r26


class Hold(Exception):
    """Unknown effect, including after any interrupted exchange. No retry."""


def _bind(config, profile, live, operations):
    # A missing live capability fails before importing FILE's dependency graph.
    exchange = client_exchange(profile, live, operations)
    import file_commission_r26 as file
    require(type(config) is file.Installation and type(profile) is Profile)
    project, ticket, binding, floor = config.scope()
    require(all(map(r26._pin, (project, ticket, binding))) and type(floor) is int
            and r26._pin(config.public_key, 64))
    require((project, ticket, binding, floor, config.public_key) ==
            (profile.project, profile.ticket, profile.binding, profile.floor, profile.public_key))
    return file, exchange


def _close_loan(stream):
    if isinstance(stream, FileIO) and not stream.closed and stream.closefd:
        stream.close()


def _close_peer(peer):
    if getattr(peer, "closed", False) is not True:
        peer.close()


def commission_once(owned_stream, peer, *, config=None, profile=None, live=None, **inputs):
    """Consume the original loan, FILE peer and TLS session even on preflight veto."""
    try:
        with ExitStack() as stack:
            stack.callback(_close_loan, owned_stream)
            stack.callback(close_authority, live)
            stack.callback(_close_peer, peer)
            require(type(owned_stream) is FileIO and not owned_stream.closed and owned_stream.closefd)
            require(inputs.keys() == {"launch", "secret", "now", "handoff", "ref", "artifact",
                                      "raw", "writer_sig", "observer_sig", "reader_sig"})
            file, exchange = _bind(config, profile, live, COMMISSION)
            # R26 owns both loans from here. The stack also covers dispatch errors.
            return file.commission_once(owned_stream, peer, config=config,
                                        exchange=exchange, **inputs)
    except Exception as exc:
        raise Hold("R27_HOLD_UNKNOWN_NO_RETRY") from exc


def reconcile(config, original, frame, *, profile=None, live=None, **unexpected):
    """R26 local recomputation and external inspect only. Never a retry permit."""
    try:
        with ExitStack() as stack:
            stack.callback(close_authority, live)
            require(not unexpected)
            file, exchange = _bind(config, profile, live, INSPECT)
            return file.reconcile(config, original, frame, exchange)
    except Exception:
        return "UNKNOWN_NO_RETRY"
