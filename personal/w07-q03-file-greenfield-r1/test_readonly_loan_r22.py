"""Native FILE handoff safety on ordinary disposable files, not role qualification."""
import json
import msvcrt
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0,str(Path(__file__).resolve().parent))
CHECKPOINTS=Path(__file__).resolve().parents[2]/".handoff"/"checkpoints"
sys.path[:0]=[str(CHECKPOINTS/n) for n in (
    "DF6-W07-BLOCKER-RESOLUTION-003","DF6-W07-BLOCKER-RESOLUTION-004",
    "DF6-W07-Q03-FILE-SAME-RUN-HANDOFF-R1","DF6-W07-Q03-FILE-SPRINT-R1/custody")]
from native_original_handoff import inspect_original, inspect_receiving_readonly_original
from file_original_custody import _native_identity

def clean(condition, label):
    if not condition:
        raise AssertionError(label)

def refused(label, f, *items):
    try:
        f(*items)
    except ValueError as err:
        clean(str(err)==label, "wrong refusal: "+str(err))
    else:
        raise AssertionError("unexpected eligibility")

def main():
    with TemporaryDirectory(prefix="loan22_") as directory:
        leaf=Path(directory)/"synthetic.bin"
        leaf.write_bytes(b"ordinary contents\n")
        read=os.open(leaf,os.O_RDONLY|os.O_BINARY)
        broad=None
        try:
            broad=os.open(leaf,os.O_RDWR|os.O_BINARY)
            rh, wh=msvcrt.get_osfhandle(read),msvcrt.get_osfhandle(broad)
            clean(inspect_original(rh)==inspect_original(wh),"ordinary file identity")
            os.lseek(read,3,os.SEEK_SET)
            clean(inspect_receiving_readonly_original(rh)==inspect_original(rh),"verified actual grant")
            clean(_native_identity(read)==inspect_original(rh),"production assembler identity seam")
            clean(os.lseek(read,0,os.SEEK_CUR)==3,"inspection changed cursor")
            refused("ORIGINAL_LOAN_NOT_READONLY",_native_identity,broad)
            os.set_handle_inheritable(rh,True)
            try:
                refused("ORIGINAL_LOAN_NOT_READONLY",_native_identity,read)
            finally:
                os.set_handle_inheritable(rh,False)
            clean(leaf.read_bytes()==b"ordinary contents\n","unexpected payload change")
        finally:
            if broad is not None:
                os.close(broad)
            os.close(read)
    print(json.dumps({"status":"PASS","runtime":"WINDOWS","fixture":"ORDINARY_SYNTHETIC",
        "passed":["same_object","actual_read_grant","assembler_seam","cursor_unchanged",
                  "read_write_loan_refused","inheritable_loan_refused","payload_unchanged"],
        "protective_roles_qualified":False,"accepted":False},sort_keys=True))

if __name__=="__main__":
    main()
