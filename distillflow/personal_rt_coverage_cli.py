"""Review an already exported R46 packet offline (trusted staging only)."""
import argparse
import json
import stat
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


def _emit(report):
    # Separate paths and matching digests are not proof of independent custody.
    report["pin_provenance"] = "NOT_VERIFIED"
    print(json.dumps(report, sort_keys=True, allow_nan=False))


def main(argv=None):
    parser = _Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--bundle-dir", required=True, type=Path)
    parser.add_argument("--pins", required=True, type=Path)
    args = parser.parse_args(argv)
    report = assess_occurrence({}, {})
    try:
        _plain(args.bundle_dir.lstat(), directory=True)
        _plain(args.pins.lstat())
        bundle = args.bundle_dir.resolve(strict=True)
        pins = args.pins.resolve(strict=True)
        if pins == bundle or bundle in pins.parents:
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
