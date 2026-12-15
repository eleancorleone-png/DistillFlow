"""FILE observer candidate: read-only join of the existing FILE and shared pins."""
from ctypes import c_void_p

from held_acl_r20 import Hold, Sample, compare_held_boundary
from native_original_handoff import inspect_original


def compare_file_observer_sample(handle, *, original_volume, original_file_id, approved_sample):
    """Borrow an already admitted original handle; compare, never confer authority.

    The installed FILE verifier supplies its out-of-band pins. This extra
    observation is not part of the frozen grant, receipt, or custody wire.
    """
    if type(handle) is not int or not 0 < handle < c_void_p(-1).value:
        raise Hold("HANDLE_REQUIRED")
    if (type(original_volume) is not int or not 0 < original_volume < 2**64
            or type(original_file_id) is not bytes or len(original_file_id) != 16
            or not any(original_file_id) or type(approved_sample) is not Sample):
        raise Hold("FILE_OBSERVER_PIN_REQUIRED")
    expected_file = (original_volume, original_file_id)
    expected_id = (original_volume.to_bytes(8, "big") + original_file_id).hex()
    if approved_sample.object_id != expected_id:
        raise Hold("FILE_OBSERVER_PIN_SCOPE")
    try:
        before = inspect_original(handle)
        if before != expected_file:
            raise Hold("FILE_OBSERVER_WRONG_ORIGINAL")
        sample = compare_held_boundary(handle, approved_sample)
        if inspect_original(handle) != before:
            raise Hold("FILE_OBSERVER_ORIGINAL_CHANGED")
    except Hold:
        raise
    except (OSError, ValueError, TypeError) as e:
        raise Hold("FILE_OBSERVER_SAMPLE_UNAVAILABLE") from e
    return sample
