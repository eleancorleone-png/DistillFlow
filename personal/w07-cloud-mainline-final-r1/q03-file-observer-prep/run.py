"""Single hosted synthetic Windows run; no ETW, account change or private data."""
from pathlib import Path
import hashlib, json, re, subprocess, sys, tempfile

HERE=Path(__file__).resolve().parent
def run():
    if len(sys.argv)!=1 or sys.platform!="win32":
        raise SystemExit("isolated Windows fixture only")
    src=HERE/"q03_file_observer.cpp"
    with tempfile.TemporaryDirectory(prefix="df-q03-file-observer-build-") as temp:
        temp=Path(temp)
        binary=temp/"probe.exe"
        subprocess.run(["cl","/nologo","/std:c++17","/W4","/EHsc",
            "/DDF_Q03_FILE_OBSERVER_HOSTED_FIXTURE","/Fe:probe.exe",str(src),
            "/link","bcrypt.lib","advapi32.lib"],cwd=temp,check=True,timeout=45)
        digest=hashlib.sha256(binary.read_bytes()).hexdigest()
        with tempfile.TemporaryDirectory(prefix="df-q03-file-observer-",dir=temp) as session:
            p=subprocess.run([str(binary)],cwd=session,capture_output=True,timeout=20)
            line=p.stdout.decode("ascii").strip()
            expected="DF_Q03_FILE_OBSERVER_RESULT fixture_only=1 checks=5 read_write_denied=1 separate_reader_process=1 same_held_fileid_bytes_sha_eof=1 identical_bytes_different_object_denied=1 missing_role_denied=1 cursor_reuse_denied=1 separate_identity=0 trusted_custody=0 starts_etw=0 positive_loss=0 qualified=0"
            if p.returncode or line!=expected or any(Path(session).iterdir()):
                print("DF_Q03_FILE_OBSERVER_FAILURE",p.returncode,line[:250])
                raise SystemExit(2)
            print(line)
    print("DF_Q03_FILE_OBSERVER_RECEIPT "+json.dumps(dict(source_sha256=hashlib.sha256(src.read_bytes()).hexdigest(),binary_sha256=digest,cleanup="temp_absent",decision="HOLD"),sort_keys=True))
if __name__=="__main__":
    run()
