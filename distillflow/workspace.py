"""Bounded W12 private metadata projection over synthetic W02 State.

A recorded command is not evidence it executed, succeeded, or is authorized
to run. No body, raw identifiers, general listing, or runtime action is exposed.
"""
from .state import FixtureAuthority, State, StateError


def read_workspace_summary(core, session, selected_command=None):
    """Return schema, revision and (when selected) exact own-command membership."""
    if type(core) is not State or type(core.authority) is not FixtureAuthority:
        raise StateError("workspace_scope")
    revision, own_record = core._workspace_metadata(session, selected_command)
    result = {"schema_version": "1", "revision": revision}
    if own_record is not None:
        result["command_recorded"] = own_record
    return result
