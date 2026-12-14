import ctypes as c
from ctypes import wintypes as w
import hashlib,json,msvcrt,os,subprocess,sys,tempfile
from pathlib import Path
from native_original_handoff import api,inspect_original,lend_original_readonly,current_process,close_handle

def child():
    d=json.loads(sys.stdin.readline())
    h=d["handle"]
    assert inspect_original(h)==(d["volume"],bytes.fromhex(d["file_id"]))
    write=api("WriteFile",w.BOOL,w.HANDLE,w.LPCVOID,w.DWORD,c.POINTER(w.DWORD),w.LPVOID)
    n=w.DWORD()
    assert not write(h,b"x",1,c.byref(n),None) and c.get_last_error()==5 and n.value==0
    fd=msvcrt.open_osfhandle(h,os.O_RDONLY|os.O_BINARY)
    with os.fdopen(fd,"rb") as f:
        assert f.tell()==0
        raw=f.read(128)
        assert len(raw)==d["size"] and hashlib.sha256(raw).hexdigest()==d["sha256"]
        assert f.read(1)==b""
    print(json.dumps({"same_object":True,"fresh_cursor":True,"read_only":True,"digest_matches":True}))

def parent():
    raw=b"Q03 FILE ordinary held original"
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)/"ordinary.dat"
        p.write_bytes(raw)
        q=Path(tmp)/"replacement.dat"
        q.write_bytes(raw)
        with p.open("rb") as anchor,q.open("rb") as wrong:
            a=msvcrt.get_osfhandle(anchor.fileno())
            wrong_id=inspect_original(msvcrt.get_osfhandle(wrong.fileno()))
            exact=inspect_original(a)
            assert exact!=wrong_id
            assert os.lseek(anchor.fileno(),5,os.SEEK_SET)==5
            with subprocess.Popen([sys.executable,"-B","-E","-s","-S",__file__,"--child"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                   stderr=subprocess.PIPE,text=True,creationflags=subprocess.CREATE_NO_WINDOW) as proc:
                try: lend_original_readonly(a,int(proc._handle),wrong_id)
                except ValueError: pass
                else: raise AssertionError("a different same-content object was accepted")
                try: lend_original_readonly(a,current_process(),exact)
                except ValueError: pass
                else: raise AssertionError("same process accepted")
                h=lend_original_readonly(a,int(proc._handle),exact)
                message={"handle":h,"volume":exact[0],"file_id":exact[1].hex(),"size":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
                out,err=proc.communicate(json.dumps(message)+"\n",timeout=8)
                assert proc.returncode==0,err
            assert os.lseek(anchor.fileno(),0,os.SEEK_CUR)==5
            result=json.loads(out)
            assert all(result.values())
            print(json.dumps({**result,"different_same_content_object_rejected":True,"producer_cursor_unchanged":True,
                              "same_process_rejected":True,"ordinary_file_only":True,"observer_enrolled":False,"etw_started":False}))

if __name__=="__main__":
    if sys.argv[1:]==["--child"]: child()
    elif not sys.argv[1:]: parent()
    else: raise SystemExit(2)
