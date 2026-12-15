"""R25 FILE/Q04 observer-side veto on the caller's retained Windows x64 handle.

The protected launcher, not the request or subject, supplies Sample and TokenPin.
True means *only* that this local supplemental veto did not fire at this cut.
It is not an authorization, independent identity proof, release, fresh grant,
privilege assessment, proof of parent protection or continuous role ownership.
Use before and after access; require independently ordered authorization as well.
The caller holds this handle exclusively against close/reassignment throughout.
No data read, pathname open, ACL edit, handle transfer or authorization caching.
"""
from held_acl_r20 import Hold, Sample, compare_held_boundary, require
from role_rights_r21 import TokenPin, current_token_pin
from held_policy_r24 import veto_mutation
from native_original_handoff import INVALID, inspect_receiving_readonly_original


def _exact_hex(value, width):
    return (type(value) is str and len(value) == width and
            all(c in "0123456789abcdef" for c in value))


def _luid(value):
    return (type(value) is tuple and len(value) == 2 and type(value[0]) is int and
            type(value[1]) is int and 0 <= value[0] < 2**32 and
            -(2**31) <= value[1] < 2**31)


def _pins(descriptor, token):
    # bool/float fields can compare equal to int in a dataclass. Never coerce.
    require(type(descriptor) is Sample and _exact_hex(descriptor.object_id, 48) and
            _exact_hex(descriptor.descriptor_sha256, 64), "READER_DESCRIPTOR_REQUIRED")
    require(type(token) is TokenPin and type(token.sid) is str and
            type(token.elevated) is bool and type(token.session) is int and
            type(token.integrity) is int and all(_luid(x) for x in
            (token.token_id, token.authentication_id, token.modified_id)),
            "READER_TOKEN_REQUIRED")


def _cut(handle, descriptor, token):
    require(current_token_pin() == token, "READER_TOKEN_CHANGED")
    volume, identifier = inspect_receiving_readonly_original(handle)
    # R20 descriptor object pin encodes volume as big-endian, not native layout.
    require((volume.to_bytes(8, "big") + identifier).hex() == descriptor.object_id,
            "READER_LOAN_OBJECT_MISMATCH")
    compare_held_boundary(handle, descriptor)


def require_protected_reader(handle, expected_descriptor, expected_token):
    """Both actual loan and Authz projection must pass. Exceptions veto."""
    require(type(handle) is int and 0 < handle < INVALID, "READER_HANDLE_REQUIRED")
    _pins(expected_descriptor, expected_token)
    try:
        _cut(handle, expected_descriptor, expected_token)
        # R24 returns None only on success; never accept a replacement False.
        require(veto_mutation(handle, expected_descriptor, expected_token) is None,
                "READER_POLICY_UNKNOWN")
        _cut(handle, expected_descriptor, expected_token)
        # R25 supports a non-elevated observer. A matching elevated token isn't
        # evidence of least privilege, even if a descriptor denied writes.
        require(expected_token.elevated is False, "READER_ELEVATED")
        require(current_token_pin() == expected_token, "READER_TOKEN_CHANGED")
        return True
    except Hold:
        raise
    except Exception as exc:
        raise Hold("READER_RIGHTS_UNKNOWN") from exc


def bind_reader_veto(expected_descriptor, expected_token):
    """Bind only external pins, never a precomputed successful check."""
    _pins(expected_descriptor, expected_token)
    def check_retained(handle):
        return require_protected_reader(handle, expected_descriptor, expected_token)
    return check_retained
