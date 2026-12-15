"""Same process, temporary ordinary object. No change to ACLs or trust."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from native_original_handoff import FILE_GENERIC_READ, INVALID, close_handle, inspect_receiving_readonly_original
from held_acl_r20 import sample_held_windows_object, Hold, require
from role_rights_r21 import current_token_pin, measure_filesystem_rights, apis, bind
from held_policy_r24 import project_held_policy, veto_mutation, P, D, W


def reject(f, expected, *args):
    try:
        f(*args)
    except Hold as e:
        require(str(e)==expected,"TEST_UNEXPECTED_REFUSAL:"+str(e))
    else:
        raise AssertionError(expected)


def main():
    k,_=apis()
    create=bind(k,"CreateFileW",P,W.LPCWSTR,D,D,P,D,D,P)
    token=current_token_pin()
    with TemporaryDirectory(prefix="policy24-") as tmp:
        path=Path(tmp)/"ordinary.dat"
        original=b"isolation-only"
        path.write_bytes(original)
        h=create(str(path),FILE_GENERIC_READ,1,None,3,0x00200000,None)
        require(h and h!=INVALID,"CREATE")
        try:
            pin=sample_held_windows_object(h)
            ident=inspect_receiving_readonly_original(h)
            observed=measure_filesystem_rights(h,pin,token)
            projected=project_held_policy(h,pin,token)
            require(observed["write_data"]=="UNKNOWN" and projected["write_data"]=="WOULD_GRANT"
                    and projected["read_data"]=="WOULD_GRANT","SHARING_VS_POLICY")
            reject(veto_mutation,"POLICY_NOT_READONLY",h,pin,token)
            reject(project_held_policy,"ACTUAL_TOKEN_MISMATCH",h,pin,replace(token,elevated=not token.elevated))
            reject(project_held_policy,"DESCRIPTOR_PIN_MISMATCH",h,replace(pin,descriptor_sha256="0"*64),token)
            require(inspect_receiving_readonly_original(h)==ident,"LOAN_CHANGED")
        finally:
            require(close_handle(h),"CLOSE")
        require(path.read_bytes()==original,"CONTENT_CHANGED")
    print(json.dumps(dict(status="passed_synthetic_only",passed=[
        "actual_read_only_loan","sharing_unknown_not_denial","descriptor_would_grant_write",
        "veto_excess_rights","token_mismatch","descriptor_mismatch","object_unchanged"],
        qualified=False,accepted=False,production=False),sort_keys=True))


if __name__ == "__main__":
    main()
