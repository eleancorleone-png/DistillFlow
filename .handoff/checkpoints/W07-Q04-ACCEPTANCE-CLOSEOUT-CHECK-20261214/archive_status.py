"""Pure Q04 archive-status projection for already verified facts.
No authority verdict, I/O, registration, or execution. Not an evidence verifier.
"""
from enum import Enum

class Fact(Enum):
    UNKNOWN="UNKNOWN"
    NOT_RUN="NOT_RUN"
    EXECUTED="EXECUTED"
    CONFLICT="CONFLICT"

class Raw(Enum):
    VERIFIED="VERIFIED"
    MISSING="MISSING"
    UNVERIFIED="UNVERIFIED"
    INACCESSIBLE="INACCESSIBLE"

class Index(Enum):
    BOUND="BOUND"
    BROKEN="BROKEN"
    UNKNOWN="UNKNOWN"

def archive_status(execution, raw, index, *, same_scope, trusted_execution_fact,
                   bound_raw_identity_and_bytes, target_readback):
    """Return evidence state only. Positive labels require exact-scope verification."""
    flags=(same_scope,trusted_execution_fact,bound_raw_identity_and_bytes,target_readback)
    if (type(execution) is not Fact or type(raw) is not Raw or type(index) is not Index
        or any(type(x) is not bool for x in flags) or not same_scope):
        return "UNKNOWN"
    if execution in (Fact.UNKNOWN, Fact.CONFLICT) or not trusted_execution_fact:
        return "UNKNOWN"
    if execution is Fact.NOT_RUN:
        return "UNKNOWN" if (bound_raw_identity_and_bytes or target_readback or raw is Raw.VERIFIED) else "NOT_RUN"
    if raw is Raw.MISSING:
        return "UNKNOWN" if (bound_raw_identity_and_bytes or target_readback) else "EXECUTED_RAW_MISSING"
    if raw is not Raw.VERIFIED or not bound_raw_identity_and_bytes or not target_readback:
        return "UNKNOWN"
    if index is Index.BROKEN:
        return "INDEX_BROKEN"
    if index is Index.BOUND:
        return "VERIFIED_FOR_SCOPE"
    return "UNKNOWN"
