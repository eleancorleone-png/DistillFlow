"""Trusted-side entry. Run only from the preconfigured protected code copy."""

from pathlib import Path
import sys


def main():
    if not (sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode):
        print("FOREGROUND_PROJECT_VIEW_HOLD",file=sys.stderr)
        return 2
    # This file and its adjacent package are the trusted coordinator copy,
    # not the ordinary install. Neither request nor environment selects it.
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0,str(root))
    from distillflow.foreground_project_reopen import trusted_main
    return trusted_main()


if __name__ == "__main__":
    raise SystemExit(main())
