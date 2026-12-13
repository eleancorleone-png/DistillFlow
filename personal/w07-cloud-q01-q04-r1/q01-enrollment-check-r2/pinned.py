"""Offline-only R2 policy wrapper around the unchanged Q01 R1 fixture verifier."""
from hashlib import sha256
from hmac import compare_digest
from typing import NamedTuple
import enrollment as r1

R1_SHA256 = "d1687ef0816f10dba9a87b4119a473aed820741a6128b8e5dcb14d852d1821f3"
PROJECT = b"DistillFlow/W07/Q01/FIXTURE-R2"
MATCH = "FIXTURE_SIGNATURES_AND_BINDING_MATCH"


def keyset(project, issuer, ledger):
    # Fixture projection only; this does not define an actual W07 keyset.
    r1.require(type(project) is bytes and 1 <= len(project) <= 128, "project")
    r1.point(issuer)
    r1.point(ledger)
    r1.require(issuer[1:33] != ledger[1:33], "key_alias")
    return sha256(b"fixture/keyset-r2\0"+bytes([len(project)])+project+
                  b"issuer\0"+issuer+b"ledger\0"+ledger).digest()


class TrustedConfig(NamedTuple):
    project: bytes
    issuer: bytes
    ledger: bytes
    keyset_id: bytes


def denied(reason):
    return dict(binding=reason, decision="HOLD_NO_LINK", authorized=False,
                freshness_proven=False, dispatch=False, retry=False)


class Verifier(tuple):
    """Construct once before any candidate; no config or pin overrides on check()."""
    __slots__ = ()

    def __new__(cls, config, reference, challenge):
        r1.require(type(config) is TrustedConfig and type(config.project) is bytes
                   and config.project == PROJECT and type(config.keyset_id) is bytes,
                   "trusted_config")
        digest = keyset(config.project, config.issuer, config.ledger)
        r1.require(compare_digest(digest, config.keyset_id), "config_keyset")
        r1.require(type(reference) is dict and all(type(k) is str for k in reference), "pin")
        fields = reference.copy()
        r1.projection(fields)
        r1.require(compare_digest(fields["keyset_id"], digest), "reference_keyset")
        r1.require(fields["observer_point"][1:33] not in (config.issuer[1:33], config.ledger[1:33]),
                   "observer_alias")
        r1.require(type(challenge) is bytes and len(challenge)==32 and any(challenge), "challenge")
        return tuple.__new__(cls, (config, tuple(sorted(fields.items())), challenge))

    def check(self, *, project, observed, issuer_key, ledger_key, registration_sig,
              current_sig, prior, before, after, status, warrant, enrollment):
        cfg, reference, challenge = self
        for proposed, trusted, field in ((project,cfg.project,"project"),
                                         (issuer_key,cfg.issuer,"issuer"),
                                         (ledger_key,cfg.ledger,"ledger")):
            if type(proposed) is not bytes or not compare_digest(proposed, trusted):
                return denied("unregistered_"+field)
        if type(observed) is not dict or not all(type(k) is str for k in observed):
            return denied("invalid_observation")
        obs = observed.copy()
        if type(obs.get("keyset_id")) is not bytes or not compare_digest(
                obs["keyset_id"], cfg.keyset_id):
            return denied("unregistered_keyset")
        # Only pre-registered keys are handed to R1. The signer cannot supply
        # the pinned projection, expected challenge or a replacement policy.
        return r1.verify(pinned=dict(reference), observed=obs,
                         issuer_key=cfg.issuer, ledger_key=cfg.ledger,
                         challenge=challenge, registration_sig=registration_sig,
                         current_sig=current_sig, prior=prior, before=before, after=after,
                         status=status, warrant=warrant, enrollment=enrollment)

