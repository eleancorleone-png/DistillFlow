from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic_ns
from unittest.mock import patch
import json
import sys

sys.path[:0]=[str(Path(__file__).resolve().parent),sys.argv[1]]
from distillflow.state import State, Session, FixtureAuthority, StateError
from distillflow.contracts import Command
from personal_read_r19 import NativeRead, Plan, digest
from held_acl_r20 import sample_held_windows_object
from selected_native_context_r22 import Selection, fixture_project_scope, take_selected_bytes
from context_state_r23 import attach_selected_context

def must(value, label):
    if not value:
        raise AssertionError(label)

def main():
    with TemporaryDirectory(prefix="context-state23_") as folder:
        root=Path(folder)
        raw=bytes(range(256))*16
        chosen=root/"approved-snippet.txt"
        chosen.write_bytes(raw)
        auth=FixtureAuthority()
        p=Session("fixture","project");q=Session("fixture","other")
        for s in (p,q):
            auth.set_grant(s,read=True,write=True)
        db=State(root/"state.sqlite",auth,create=True)
        try:
            db.create_project(p);db.create_project(q)
            existing=b"existing whole W06 artifact"
            db.submit(p,Command("1","whole-cmd",p.principal_id,p.project_id,"0","put_artifact",
                dict(id="whole",bytes_hex=existing.hex(),content_type="application/octet-stream",
                     source="existing-owned-fixture",retention_class="synthetic_local_only")))
            source=NativeRead(chosen)
            pin=sample_held_windows_object(source.h)
            plan=Plan("a"*32,pin.object_id,3072,8192,9728,monotonic_ns()+9_000_000_000)
            sel=Selection(fixture_project_scope(p),plan,pin)
            wrong=NativeRead(chosen)
            must(attach_selected_context(db,q,workspace=root,selected=sel,owned_source=wrong)["status"]==
                 "HOLD_PROJECT_SCOPE" and not wrong.spent and not wrong.h,"wrong project no source read")
            uncertain=NativeRead(chosen)
            close=NativeRead.__exit__
            def unknown_close(src,*exc):
                close(src,*exc)
                raise ValueError("fixture close return unknown")
            with patch.object(NativeRead,"__exit__",unknown_close):
                must(attach_selected_context(db,q,workspace=root,selected=sel,owned_source=uncertain)["status"]==
                     "HOLD_SOURCE_CLOSE_UNKNOWN" and not uncertain.spent,"early refusal close uncertain stays held")
            cancelled=NativeRead(chosen)
            with patch.object(NativeRead,"__exit__",unknown_close), patch.object(db,"revision",side_effect=KeyboardInterrupt):
                try:
                    attach_selected_context(db,p,workspace=root,selected=sel,owned_source=cancelled)
                except KeyboardInterrupt:
                    must(not cancelled.spent,"cancelled selection did not read")
                else:
                    raise AssertionError("cancellation swallowed")
            result=attach_selected_context(db,p,workspace=root,selected=sel,owned_source=source)
            must(result["status"]=="ATTACHED_SELECTED_CONTEXT_FIXTURE_ONLY" and
                 db.read_artifact(p,result["artifact_id"])==raw[3072:] and
                 db.read_artifact(p,"whole")==existing,"actual authorized state consumer")
            duplicate=NativeRead(chosen)
            must(attach_selected_context(db,p,workspace=root,selected=sel,owned_source=duplicate)["status"]==
                 "HOLD_SELECTED_READ_OR_TERMINAL" and not duplicate.spent,"no source retry")
            late=NativeRead(chosen)
            changed=replace(sel,plan=replace(plan,nonce="b"*32,until_ns=monotonic_ns()+9_000_000_000))
            def revoke_after(*args,**kw):
                value=take_selected_bytes(*args,**kw)
                auth.set_grant(p,read=True,write=False)
                return value
            with patch("context_state_r23.take_selected_bytes",side_effect=revoke_after):
                must(attach_selected_context(db,p,workspace=root,selected=changed,owned_source=late)["status"]==
                     "HOLD_STALE_PROJECT" and late.spent,"revoked post-read withholds attachment")
            try:
                db.read_artifact(p,"q02-fragment-"+changed.plan.nonce)
            except StateError:
                pass
            else:
                raise AssertionError("revoked attachment stored")
        finally:
            db.close()
        must(chosen.read_bytes()==raw,"original overwritten")
    print(json.dumps({"fixture_only":True,"runtime":"WINDOWS","coverage_elsewhere":"UNKNOWN",
        "passed":["different_project_no_read","actual_w06_cas_artifact_consumer","early_close_unknown_structured_hold","cancellation_not_swallowed",
                  "existing_whole_object_preserved","duplicate_no_source_retry","revoked_attachment_withheld"],
        "authorized_live_file":False,"production":False,"old_q02_accepted":False,"accepted":False},sort_keys=True))

if __name__=="__main__":
    main()
