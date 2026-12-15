"""Integration only: generate the manifest from reviewed, committed sibling sources."""
import importlib.util
import json
from pathlib import Path
import sys

if __name__ == "__main__":
    if sys.argv[1:]:
        raise SystemExit("No options accepted.")
    spec = importlib.util.spec_from_file_location("replay", Path(__file__).with_name("replay.py"))
    replay = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(replay)
    try:
        data = replay.snapshot()
    except Exception:
        print(replay.STAGE, file=sys.stderr)
        raise
    # Keep the published digest identical across Windows and Linux generators.
    replay.PINS.write_bytes((json.dumps(data, indent=2, sort_keys=True) + "\n").encode("utf-8"))
