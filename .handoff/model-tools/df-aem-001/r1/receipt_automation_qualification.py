"""Classify bounded AEM automation from trusted operational observations.

Use only after an authorized observer has checked native logs and storage.
This is not authentication and cannot certify task closure or outside custody.
Never parse approval decisions or authority metadata out of receipt prose.
"""
from dataclasses import dataclass
import re

_PLATFORM_NATIVE = {'dot_native','subagent_native','chat_native_tool'}
_SCOPES = _PLATFORM_NATIVE | {'local_worker','coordinator_relay','car_same_host'}
_PIN = re.compile(r'[0-9a-f]{64}\Z', re.ASCII)
_ID = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.:~-]{0,159}\Z', re.ASCII)


@dataclass(frozen=True)
class Observation:
    mode: str
    trigger: str
    task: str
    source_event: str
    target_event: str
    source_digest: str
    target_digest: str
    readback: bool
    private_store: bool
    live: bool
    source_identity_verified: bool
    restart_verified: bool
    durable_target_verified: bool
    human_actions_after_event: int
    approval_during_event: bool
    ack_verified: bool


def classify(obs):
    """Return the maximum supported claim for this particular observed run."""
    def result(status, reason):
        return dict(status=status,reason=reason,task_closed=False,
                    production_release_authorized=False)
    if (type(obs) is not Observation or type(obs.mode) is not str
            or obs.mode not in _SCOPES or type(obs.trigger) is not str
            or obs.trigger not in ('interactive','automatic','unverified')
            or any(type(x) is not str or not _ID.fullmatch(x)
                   for x in (obs.task,obs.source_event,obs.target_event))
            or any(type(x) is not str or not _PIN.fullmatch(x)
                   for x in (obs.source_digest,obs.target_digest))
            or any(type(x) is not bool for x in (obs.readback,obs.private_store,
                   obs.live,obs.source_identity_verified,obs.restart_verified,
                   obs.durable_target_verified,obs.approval_during_event,obs.ack_verified))
            or type(obs.human_actions_after_event) is not int or obs.human_actions_after_event < 0):
        return result('hold','invalid_observation')
    if not obs.private_store or not obs.readback:
        return result('hold','private_readback_required')
    if obs.source_event != obs.target_event or obs.source_digest != obs.target_digest:
        return result('hold','same_attempt_and_exact_bytes_required')
    if not obs.live:
        return result('synthetic_only','no_live_event')
    if obs.human_actions_after_event:
        return result('manual_handoff','human_action_after_event')
    if obs.mode == 'coordinator_relay':
        return result('coordinator_mediated','no_native_handler')
    if obs.trigger == 'unverified':
        return result('live_verified_limited','start_unverified')
    if not obs.ack_verified:
        return result('live_verified_limited','ack_not_verified')
    if obs.mode in ('local_worker','car_same_host'):
        return result('bounded_automatic','no_end_to_end_platform_proof')
    if not obs.source_identity_verified:
        return result('hold','native_source_identity_unverified')
    if not (obs.restart_verified and obs.durable_target_verified):
        return result('live_verified_limited','durability_or_recovery_unverified')
    if obs.approval_during_event or obs.trigger == 'interactive':
        return result('automatic_after_interactive_start','not_unattended_from_start')
    return result('unattended_observed','bounded_single_scope_not_release')
