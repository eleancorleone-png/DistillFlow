"""Freeze a single 140 selection pin rotation from the reviewed 129 source.

Build-side verification only, never a runtime choice or candidate release.
Use a commit, archive digest and launcher digest established independently.
"""
from hashlib import sha256
import re


BASE_CANDIDATE = "f093d91864749e90d5b3dc18db8f66a81e12070f"
BASE_LABEL = "distillflow-personal-cloud@0.91.0"
BASE_LAUNCH = "6f5ef8fd094e1eacefee3c577bc127bee7644f7444dd16d8ff85024039f9123e"
BASE_ADAPTER = "b1d1a3d2fabe1c38b6ba5f42e0f684e667529b556531219284e2513a15801e4d"
LABEL = "distillflow-personal-cloud@0.92.0"


def freeze(source, *, candidate, label, archive_sha256, launcher_sha256):
    if (type(source) is not bytes or sha256(source).hexdigest() != BASE_ADAPTER
            or type(candidate) is not str or not re.fullmatch(r"[0-9a-f]{40}", candidate)
            or candidate == BASE_CANDIDATE or label != LABEL
            or type(archive_sha256) is not str or not re.fullmatch(r"[0-9a-f]{64}", archive_sha256)
            or launcher_sha256 != BASE_LAUNCH):
        raise ValueError("DF140_FIXED_HOST_INPUT")
    # No predicate edits, new branches, generic override or legacy fallback.
    # The archive pin is carried in witness metadata, not a runtime setting.
    pins = ((BASE_CANDIDATE, candidate), (BASE_LABEL, label))
    for before, after in pins:
        old, new = before.encode("ascii"), after.encode("ascii")
        if source.count(old) != 1 or new in source:
            raise ValueError("DF140_FIXED_HOST_ROTATION")
        source = source.replace(old, new)
    return source
