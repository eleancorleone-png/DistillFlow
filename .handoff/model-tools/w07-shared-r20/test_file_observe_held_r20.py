"""Original Windows comparison against existing immutable FILE reader source."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_held_acl_r20 import held, close, rejects, check
from held_acl_r20 import sample_held_windows_object
from native_original_handoff import inspect_original
from file_observe_held_r20 import compare_file_observer_sample


def main():
    with TemporaryDirectory(prefix="fil20_") as root:
        a = Path(root) / "candidate.bin"
        b = Path(root) / "outside.bin"
        a.write_bytes(b"ordinary FILE example")
        b.write_bytes(b"ordinary FILE example")
        h, j = held(a, 0x20080), None
        try:
            j = held(b, 0x20080)
            v, f = inspect_original(h)
            pin = sample_held_windows_object(h)
            expected = dict(original_volume=v, original_file_id=f, approved_sample=pin)
            check(compare_file_observer_sample(h, **expected) == pin, "same retained FILE object")
            rejects("FILE_OBSERVER_WRONG_ORIGINAL", lambda: compare_file_observer_sample(j, **expected))
            other = sample_held_windows_object(j)
            rejects("FILE_OBSERVER_PIN_SCOPE",
                    lambda: compare_file_observer_sample(h, **(expected | {"approved_sample":other})))
            rejects("HANDLE_REQUIRED", lambda: compare_file_observer_sample(0, **expected))
            check(inspect_original(h) == (v, f), "borrowed handle closed or wrong")
        finally:
            if j:
                close(j)
            close(h)
    print(json.dumps({"status":"PASS","host":"ORIGINAL_WINDOWS","fixture":"ORDINARY_SYNTHETIC",
         "passed":["retained_FILE_identity_join","different_original_denied",
                   "cross_object_descriptor_pin_denied","invalid_handle_denied","borrowed_handle_remains_owned"],
         "formal_ports_deployed":False,"etw_started":False,"accepted":False},sort_keys=True))


if __name__ == "__main__":
    main()
