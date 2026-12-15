"""Original Windows test, ordinary synthetic inputs only."""
from dataclasses import replace
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import monotonic_ns
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from held_acl_r20 import Hold, sample_held_windows_object
import held_read_r20 as q
from personal_read_r19 import MARKER, NativeRead, Plan, digest

def want(result, state):
    if result.get("status") != state or any(result[k] for k in ("authority","accepted","retry")):
        raise AssertionError((result, state))

def main():
    with TemporaryDirectory(prefix="heldq20_") as scratch:
        root = Path(scratch)
        payload = bytes(range(256))*16
        (root/MARKER).write_bytes(payload)
        with NativeRead(root/MARKER) as preview:
            pin = sample_held_windows_object(preview.h)
        plan=Plan("1"*32,pin.object_id,3072,8192,9728,monotonic_ns()+8_000_000_000)
        actual=digest(payload[3072:])
        good=q.run_held(root,plan,pin)
        want(good,"HELD_BOUNDARY_CANDIDATE_ONLY")
        if good["returned"]!=1024 or good["bytes_sha256"]!=actual:
            raise AssertionError("actual short read mismatch")
        want(q.inspect_held(root,plan,pin,1024,actual),"MATCHED_HELD_DRAFT_ONLY")
        want(q.inspect_held(root,plan,pin,1024,"0"*64),"HOLD_UNVERIFIED_TERMINAL")
        want(q.run_held(root,plan,pin),"HOLD_EXISTS_OR_INACCESSIBLE")
        wrong=replace(pin,descriptor_sha256="a"*64 if pin.descriptor_sha256!="a"*64 else "b"*64)
        bp=replace(plan,nonce="2"*32)
        want(q.run_held(root,bp,wrong),"HOLD_RECONCILE_ONLY")
        if (root/bp.nonce/"terminal.json").exists():
            raise AssertionError("wrong descriptor produced terminal")
        post=replace(plan,nonce="3"*32)
        real=q.compare_held_boundary
        checked=[]
        def veto_second(h, p):
            checked.append(h)
            if len(checked)==2:
                raise Hold("fixture post-sample refusal")
            return real(h,p)
        with patch.object(q,"compare_held_boundary",veto_second):
            want(q.run_held(root,post,pin),"HOLD_RECONCILE_ONLY")
        if len(checked)!=2 or checked[0]!=checked[1] or (root/post.nonce/"terminal.json").exists():
            raise AssertionError("post refusal did not retain expected evidence boundary")
        want(q.run_held(root,post,pin),"HOLD_EXISTS_OR_INACCESSIBLE")
    print(json.dumps({"status":"PASS","host":"ORIGINAL_WINDOWS","fixture":"ORDINARY_SYNTHETIC",
          "passed":["held_same_object_short_read","completed_terminal_compare","wrong_digest_denied",
                    "retained_attempt_no_reissue","wrong_descriptor_no_terminal",
                    "injected_post_veto_same_handle_no_terminal","post_veto_no_reissue"],
          "scope_adopted":False,"independent_protection_proved":False,"accepted":False},sort_keys=True))

if __name__=="__main__":
    main()
