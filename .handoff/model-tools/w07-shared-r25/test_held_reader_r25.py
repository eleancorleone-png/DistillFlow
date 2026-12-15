"""R25 actual Windows veto; test subject is not an independent role."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import ctypes as C
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from held_acl_r20 import Hold, sample_held_windows_object, require
from held_reader_r25 import bind_reader_veto, require_protected_reader
from held_policy_r24 import P, W, D
from role_rights_r21 import apis, bind, current_token_pin
from native_original_handoff import (FILE_GENERIC_READ, INVALID, close_handle,
                                     inspect_receiving_readonly_original)


def main():
    k, _ = apis()
    create = bind(k, "CreateFileW", P, W.LPCWSTR, D, D, P, D, D, P)
    cursor = bind(k, "SetFilePointerEx", W.BOOL, P, C.c_int64, C.POINTER(C.c_int64), D)
    token = current_token_pin()
    passed = []
    def reject(name, expected, check, *args):
        try:
            check(*args)
        except Hold as exc:
            require(str(exc) == expected, "UNEXPECTED_VETO:"+str(exc))
            passed.append(name)
            return
        raise AssertionError("veto failed:"+name)

    with TemporaryDirectory(prefix="reader25-") as tmp:
        path = Path(tmp).resolve(strict=True) / "original.bin"
        data = b"R25 synthetic, retained"
        path.write_bytes(data)
        for writable in (False, True):
            handle = create(str(path), FILE_GENERIC_READ | (2 if writable else 0),
                            1, None, 3, 0x00200000, None)
            require(handle and handle != INVALID, "FIXTURE_OPEN")
            try:
                expected = sample_held_windows_object(handle)
                check = bind_reader_veto(expected, token)
                if writable:
                    reject("writable_loan", "READER_RIGHTS_UNKNOWN", check, handle)
                else:
                    original_id = inspect_receiving_readonly_original(handle)
                    reject("invalid_handle", "READER_HANDLE_REQUIRED", check, True)
                    reject("token_type_confusion", "READER_TOKEN_REQUIRED", bind_reader_veto,
                           expected, replace(token, elevated=int(token.elevated)))
                    reject("other_primary", "READER_TOKEN_CHANGED", require_protected_reader,
                           handle, expected, replace(token, elevated=not token.elevated))
                    reject("other_object", "READER_LOAN_OBJECT_MISMATCH", require_protected_reader,
                           handle, replace(expected, object_id="0"*48), token)
                    reject("changed_descriptor", "DESCRIPTOR_PIN_MISMATCH", require_protected_reader,
                           handle, replace(expected, descriptor_sha256="0"*64), token)
                    # Actual x64 read-only loan: this same account can still write
                    # by descriptor. A sharing conflict must not cancel the veto.
                    reject("owner_can_still_write", "POLICY_NOT_READONLY", check, handle)
                    require(inspect_receiving_readonly_original(handle) == original_id,
                            "LOAN_OR_ID_CHANGED")
                pos = C.c_int64(-1)
                require(cursor(handle, 0, C.byref(pos), 1) and pos.value == 0, "CURSOR_MOVED")
            finally:
                require(close_handle(handle), "CLOSE_UNKNOWN")
        require(path.read_bytes() == data, "BYTES_CHANGED")
        passed.append("cursor_and_contents_unchanged")
    print(json.dumps(dict(status="passed_synthetic_only", passed=passed, accepted=False,
                          qualified=False, production=False, policy_positive_observed=False),
                     sort_keys=True))


if __name__ == "__main__":
    main()
