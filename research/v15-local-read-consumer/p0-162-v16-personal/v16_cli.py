"""Bounded local CLI for the synthetic v16 continuation contract."""
import sys
from pathlib import Path
import sqlite3

sys.path.insert(0, str(Path(__file__).resolve().parent))
from storage import Hold
from v16 import execute, Unknown


def main():
    try:
        if len(sys.argv) != 3:
            raise Hold('INVALID_ARGS')
        raw = sys.stdin.buffer.read(262145)
        if len(raw) > 262144:
            raise Hold('INPUT_TOO_LARGE')
        rc, output = execute(sys.argv[1], sys.argv[2], raw)
    except Unknown:
        return 75
    except (Hold, OSError, sqlite3.Error, ValueError, TypeError, OverflowError, RecursionError):
        rc, output = 2, b'{"status":"DENIED"}\n'
    if output:
        try:
            sys.stdout.buffer.write(output)
            sys.stdout.buffer.flush()
        except (OSError, KeyboardInterrupt):
            # Incomplete delivery is not a new attempt or a denial.
            return 75
    return rc


if __name__ == '__main__':
    raise SystemExit(main())
