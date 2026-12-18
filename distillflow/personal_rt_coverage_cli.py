"""Review an already exported R46 packet offline (trusted staging only)."""
import argparse
import json
import os
import re
import stat
import sys
from pathlib import Path

from .personal_rt_coverage import _FILES, _MAX, _read, assess_occurrence


def _plain(info, *, directory=False):
    expected = stat.S_ISDIR if directory else stat.S_ISREG
    if not expected(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError("unsupported staging path")


def _bounded(path, limit):
    _plain(path.lstat())
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    if not 0 < len(raw) <= limit:
        raise ValueError("invalid length")
    return raw


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        _emit(assess_occurrence({}, {}))
        self.exit(2)


class _Once(argparse.Action):
    def __call__(self, parser, namespace, values, option_string=None):
        if getattr(namespace, self.dest, None) is not None:
            parser.error("duplicate staging input")
        setattr(namespace, self.dest, values)


def _emit(report):
    # Separate paths and matching digests are not proof of independent custody.
    report["pin_provenance"] = "NOT_VERIFIED"
    print(json.dumps(report, sort_keys=True, allow_nan=False))


def _inside(path, root):
    return path == root or root in path.parents


def _linux_local_paths(paths):
    # Conservatively support ordinary local Linux filesystems only; reject
    # unknown mounts instead of trying to probe or read their contents.
    with open("/proc/self/mountinfo", "rb") as stream:
        raw = stream.read(1024 * 1024 + 1)
    if not 0 < len(raw) <= 1024 * 1024 or not raw.endswith(b"\n"):
        raise ValueError("unsupported mount table")
    local = {b"ext2", b"ext3", b"ext4", b"xfs", b"btrfs", b"tmpfs", b"ramfs"}
    mounts = []
    for line in raw.splitlines():
        left, right = line.split(b" - ", 1)
        escaped = left.split()[4]
        mount = Path(os.fsdecode(re.sub(rb"\\(040|011|012|134)",
                                        lambda m: bytes([int(m[1], 8)]), escaped)))
        mounts.append((mount, right.split()[0]))
    for path in paths:
        found = [(len(mount.parts), kind) for mount, kind in mounts if _inside(path, mount)]
        if not found:
            raise ValueError("unknown staging filesystem")
        depth = max(d for d, _ in found)
        if any(kind not in local for d, kind in found if d == depth):
            raise ValueError("nonlocal or unsupported staging filesystem")


def _local_stage_path(value):
    path = Path(value)
    if not path.is_absolute() or ".." in path.parts:
        raise ValueError("staging requires an absolute path without dot-dot")
    if os.name == "nt":
        # No UNC/device namespaces, mapped drives, DOS alias spellings or ADS.
        if (re.fullmatch(r"[A-Za-z]:\\", path.anchor) is None
                or any(part.endswith((".", " ")) or "~" in part
                       or any(ord(c) < 32 or c in '<>:"|?*' for c in part)
                       or re.fullmatch(r"(?:CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])(?:\..*)?",
                                       part, re.IGNORECASE)
                       for part in path.parts[1:])):
            raise ValueError("unsupported Windows staging syntax")
        import ctypes
        from ctypes import wintypes
        drive_type = ctypes.WinDLL("kernel32", use_last_error=True).GetDriveTypeW
        drive_type.argtypes = [wintypes.LPCWSTR]
        drive_type.restype = wintypes.UINT
        if drive_type(path.anchor) != 3:  # DRIVE_FIXED, never a mapped remote drive.
            raise ValueError("staging drive must be local and fixed")
    elif sys.platform.startswith("linux"):
        if path.anchor != "/":
            raise ValueError("unsupported Linux staging syntax")
    else:
        raise ValueError("unsupported installed platform")
    return path


def _path_components(path, *, directory, allow_missing_leaf=False):
    # Inspect every component before resolving/opening the supplied leaf. This
    # is for trusted stable staging, not a race-proof open-at or handle sandbox.
    for ancestor in reversed(path.parents):
        _plain(ancestor.lstat(), directory=True)
    try:
        meta = path.lstat()
    except FileNotFoundError:
        if allow_missing_leaf:
            return
        raise
    _plain(meta, directory=directory)
    if not directory and meta.st_nlink != 1:
        raise ValueError("unsupported linked staging file")
    if path.resolve(strict=True) != path:
        raise ValueError("noncanonical staging path")


def _installed_inputs(bundle_arg, pins_arg, installed_root, *, files=_FILES):
    bundle, pins = _local_stage_path(bundle_arg), _local_stage_path(pins_arg)
    leaves = tuple(bundle / name for name in files)
    if (_inside(pins, bundle) or _inside(bundle, installed_root)
            or _inside(installed_root, bundle) or _inside(pins, installed_root)):
        raise ValueError("packet or pins overlap a protected root")
    if sys.platform.startswith("linux"):
        paths = (bundle, pins, *leaves)
        _linux_local_paths({p for path in paths for p in (path, *path.parents)})
    _path_components(bundle, directory=True)
    _path_components(pins, directory=False)
    for leaf in leaves:
        _path_components(leaf, directory=False, allow_missing_leaf=True)
    return bundle, pins


def main(argv=None, *, installed_root=None):
    parser = _Parser(description=__doc__, allow_abbrev=False)
    option_type = Path if installed_root is None else str
    option_action = "store" if installed_root is None else _Once
    parser.add_argument("--bundle-dir", required=True, type=option_type, action=option_action)
    parser.add_argument("--pins", required=True, type=option_type, action=option_action)
    args = parser.parse_args(argv)
    report = assess_occurrence({}, {})
    if installed_root is not None:
        try:
            bundle, pins = _installed_inputs(args.bundle_dir, args.pins, installed_root)
        except FileNotFoundError:
            _emit(report)
            return 1
        except (OSError, ValueError, RuntimeError, TypeError, AttributeError, IndexError):
            _emit(report)
            return 2
    try:
        if installed_root is None:
            _plain(args.bundle_dir.lstat(), directory=True)
            _plain(args.pins.lstat())
            bundle = args.bundle_dir.resolve(strict=True)
            pins = args.pins.resolve(strict=True)
            if _inside(pins, bundle):
                raise ValueError("pins inside packet")
        pin_map = _read(_bounded(pins, 4096))
        if set(pin_map) == set(_FILES):
            files = {name: _bounded(bundle / name, _MAX) for name in _FILES}
            report = assess_occurrence(files, pin_map)
    except (OSError, ValueError, RuntimeError):
        pass
    _emit(report)
    return {"OBSERVED_TERMINAL_STOP": 0, "OBSERVED_TERMINAL_LIMITED": 3}.get(report["status"], 1)


if __name__ == "__main__":
    raise SystemExit(main())
