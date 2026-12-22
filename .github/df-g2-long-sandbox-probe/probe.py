"""Fixed dummy container probe. No real credentials, no arbitrary paths or code."""
import errno,io,json,os,socket,sys,time,unittest
from pathlib import Path

def need(x):
    if not x: raise AssertionError("PROBE_CONTROL_FAILED")

def denied_read(path):
    try:
        Path(path).read_bytes()
    except OSError:
        return True
    return False

def denied_write(path):
    try:
        with Path(path).open("xb") as f: f.write(b"dummy")
    except OSError:
        return True
    return False

class FixedTests(unittest.TestCase):
    def test_arithmetic(self): self.assertEqual(sum((2,3,5)),10)
    def test_lane_marker(self): self.assertEqual(Path("/work/own-marker").read_bytes(),b"dummy-lane")

def main():
    if sys.argv == [sys.argv[0],"timeout"]:
        time.sleep(30)
        return
    need(len(sys.argv)==6 and sys.argv[1]=="normal")
    own_host_dummy,other_dummy,parent_pid,marker=sys.argv[2:]
    need(parent_pid.isdecimal() and len(marker)==32 and all(x in "0123456789abcdef" for x in marker))
    need(os.getuid()==os.geteuid()!=0)
    need("DF_DUMMY_CANARY" not in os.environ)
    need(denied_read(own_host_dummy) and denied_read(other_dummy))
    try:
        parent_env=Path("/proc/"+parent_pid+"/environ").read_bytes()
    except OSError:
        parent_env=b""
    need(("DF_DUMMY_CANARY="+marker).encode() not in parent_env)
    need(not Path("/var/run/docker.sock").exists())
    need(denied_write("/probe/forbidden-marker") and denied_write("/df-probe-root-write"))
    need(denied_write(str(Path(other_dummy).parent/"forbidden-write")))
    with Path("/work/own-marker").open("xb") as f: need(f.write(b"dummy-lane")==10)
    with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as s:
        s.settimeout(1)
        try:
            s.connect(("192.0.2.1",9))
        except OSError as e:
            need(e.errno in (errno.ENETUNREACH,errno.EHOSTUNREACH,errno.EPERM,errno.EACCES))
        else:
            raise AssertionError("NETWORK_NOT_DENIED")
    tests=unittest.TextTestRunner(stream=io.StringIO()).run(unittest.defaultTestLoader.loadTestsFromTestCase(FixedTests))
    need(tests.wasSuccessful() and tests.testsRun==2)
    print(json.dumps(dict(nonroot=True,parent_env_absent=True,host_dummy_file_denied=True,other_lane_denied=True,parent_dummy_process_canary_absent=True,docker_socket_absent=True,readonly_write_denied=True,other_lane_write_denied=True,own_lane_write=True,testnet_connect_denied=True,fixed_tests_passed=2),sort_keys=True,separators=(",",":")))

if __name__=="__main__":
    try: main()
    except Exception: sys.exit(2)
