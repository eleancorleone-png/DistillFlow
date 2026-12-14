"""Isolated source installation, health and rollback; never an OS service."""
from contextlib import contextmanager
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
MARKER = ".w07-r10-isolated.json"
MAX_INPUT = 1024 * 1024
MANIFEST_SHA = "a836dbb588c6dde4e53854dca00566f5bf09bd8e8c81468f10969761f57011dc"
LAUNCHER_SHA = "d8fac5ba9d22f52c305499b937e4fd3f18b930d964c3208c7db9c99b093c1103"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def plain(path, *, directory=False):
    meta = path.lstat()
    kind = stat.S_ISDIR if directory else stat.S_ISREG
    require(kind(meta.st_mode) and not stat.S_ISLNK(meta.st_mode)
            and not getattr(meta,"st_file_attributes",0) & getattr(stat,"FILE_ATTRIBUTE_REPARSE_POINT",0x400)
            and path.resolve() == path,"non-ordinary candidate path")


def read(path):
    plain(path)
    with path.open("rb") as source:
        data = source.read(MAX_INPUT+1)
    require(len(data)<=MAX_INPUT,"candidate object too large")
    return data


def fixed(name, expected):
    data=read(HERE/name).replace(b"\r\n",b"\n")
    require(sha256(data).hexdigest()==expected,"candidate fixed input drift")
    return data


def loader():
    path=HERE/"replay.py"
    source=fixed("replay.py",LAUNCHER_SHA)
    spec=importlib.util.spec_from_file_location("w07_r10_fixed_replay",path)
    module=importlib.util.module_from_spec(spec)
    exec(compile(source,str(path),"exec"),module.__dict__)
    return module


class CandidateSandbox:
    """All mutating actions are beneath a locally owned, ordinary sandbox.

    This is a cooperative process lock for one isolation workspace; no
    directory, process ID or command is taken from a received manifest.
    """

    def __init__(self, root: Path):
        plain(root,directory=True)
        self.root=root
        self.live=root/"candidate-install"
        self.lock=root/".candidate-operation"
        self.quarantine=root/".candidate-removing"
        self.replay=loader()
        self.digest=MANIFEST_SHA
        self.pins=json.loads(fixed("sources.json",self.digest))
        require(set(self.pins)==set(self.replay.FILES),"candidate source labels")
        require(all(set(values["sha256"])==set(self.replay.FILES[label])
                    for label,values in self.pins.items()),"candidate fixed file list")
        self.entries={(label+"/"+k):digest for label,names in self.pins.items()
                      for k,digest in names["sha256"].items()}
        self.marker={"scope":"synthetic_only","manifest_lf_sha256":self.digest,
                     "inputs":len(self.entries)}
        self.dirs={str(p).replace(os.sep,"/") for k in self.entries for p in Path(k).parents if p!=Path(".")}

    @contextmanager
    def hold(self):
        plain(self.root,directory=True)
        self.lock.mkdir()
        try:
            yield
        finally:
            self.lock.rmdir()

    def _dependency(self):
        # Reuse the same explicit-path lookup as the unified replay.
        for tool in ("git","pwsh","node"):
            self.replay.program(tool)
        require(sys.version_info >= (3,10) and sys.maxsize==2**63-1,"x64 Python 3.10+ required")

    def _audit(self, base):
        plain(base,directory=True)
        require(json.loads(read(base/MARKER))==self.marker,"wrong candidate ownership marker")
        actual=set()
        dirs=set()
        for parent,children,files in os.walk(base,followlinks=False):
            for child in children:
                p=Path(parent)/child
                plain(p,directory=True)
                dirs.add(p.relative_to(base).as_posix())
            for child in files:
                p=Path(parent)/child
                name=p.relative_to(base).as_posix()
                if name==MARKER:
                    continue
                require(name in self.entries and sha256(read(p)).hexdigest()==self.entries[name],
                        "candidate source drift")
                actual.add(name)
        require(actual==self.entries.keys() and dirs==self.dirs,"candidate shape drift")

    def install(self):
        with self.hold():
            require(not os.path.lexists(self.quarantine),"quarantined candidate requires inspection")
            require(not os.path.lexists(self.live),"candidate install already exists")
            self._dependency()
            with tempfile.TemporaryDirectory(prefix="prepare-",dir=self.root) as tmp:
                stage=Path(tmp)/"image"
                report={}
                self.replay.verified_snapshot(stage,report)
                require(report["manifest_lf_sha256"]==self.digest,"candidate manifest drift")
                (stage/MARKER).write_bytes((json.dumps(self.marker,sort_keys=True)+"\n").encode("ascii"))
                self._audit(stage)
                stage.rename(self.live)
        return self.marker

    def status(self):
        with self.hold():
            if os.path.lexists(self.quarantine):
                return "QUARANTINED"
            if not os.path.lexists(self.live):
                return "ABSENT"
            self._audit(self.live)
            return "INSTALLED_VERIFIED"

    def _remove_verified(self):
        self._audit(self.live)
        # Remove only the known, audited install tree, never follow an
        # unexpected path and never remove a separate user's project root.
        require(not os.path.lexists(self.quarantine),"quarantined candidate requires inspection")
        self.live.rename(self.quarantine)
        for name in (*sorted(self.entries),MARKER):
            p=self.quarantine/name
            plain(p)
            p.unlink()
        for name in sorted(self.dirs,key=lambda p:p.count("/"),reverse=True):
            (self.quarantine/name).rmdir()
        self.quarantine.rmdir()

    def uninstall(self):
        with self.hold():
            if os.path.lexists(self.quarantine):
                return "QUARANTINED"
            if not os.path.lexists(self.live):
                return "ABSENT"
            self._remove_verified()
            return "ABSENT"

    def _fixed_run(self, entry):
        with self.hold():
            require(not os.path.lexists(self.quarantine),"quarantined candidate requires inspection")
            self._dependency()
            self._audit(self.live)
            require(entry in self.entries,"candidate fixture not fixed")
            env={k:v for k,v in os.environ.items() if not k.upper().startswith(("PYTHON","NODE_"))}
            env.update(TMP=str(self.root),TEMP=str(self.root),TMPDIR=str(self.root))
            run=subprocess.run([sys.executable,"-B","-I","-S",str(self.live/entry),"--run-once"],cwd=self.root,
                               env=env,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE,check=True,timeout=90)
            self._audit(self.live)
            return json.loads(run.stdout.decode("utf-8-sig"))

    def start(self):
        result=self._fixed_run("file/"+self.replay.FILE+"/test_file_supervisor_r10.py")
        require(result.get("accepted") is False and result.get("scope")=="synthetic_only"
                and result.get("status")=="HOLD_UNCOMMISSIONED"
                and result.get("protected_provider_bound") is False
                and result.get("verified_signatures")==12
                and all(result.get(flag) is True for flag in ("supervised","health","stopped","reaped")),
                "file supervisor verdict")
        return result

    def source_health(self):
        result=self._fixed_run("dev/"+self.replay.PRE+"/test_origin_lifecycle.py")
        require(result.get("scope")=="synthetic_only" and result.get("history")=="UNKNOWN"
                and result.get("decision")=="HOLD"
                and all(result.get(x) is False for x in ("registered","accepted","retry"))
                and all(result.get(x) is True for x in ("ed25519_verified","lifecycle_verified"))
                and type(result.get("passed")) is int and result["passed"]>0,"Q04 lifecycle verdict")
        return result


def exercise():
    with tempfile.TemporaryDirectory(prefix="w07-r10-") as work:
        root=Path(work).resolve()
        c=CandidateSandbox(root)
        require(c.status()=="ABSENT","candidate present")
        # A missing dependency must not leave an installed image or lock.
        original=c._dependency
        def refused():
            raise ValueError("missing test dependency")
        c._dependency=refused
        try:
            c.install()
        except ValueError as err:
            require(str(err)=="missing test dependency" and not any(root.iterdir()),"pre-install rollback")
        else:
            raise ValueError("did not reject missing dependency")
        finally:
            c._dependency=original
        # Corrupt an actual staged copy after normal verified checkout.
        # The original checkout is untouched; audit must fail before publish.
        checked=c.replay.verified_snapshot
        def drift(stage, report):
            checked(stage,report)
            first=(stage/next(iter(c.entries)))
            first.write_bytes(first.read_bytes()+b"\n# deliberate stage fault\n")
        c.replay.verified_snapshot=drift
        try:
            c.install()
        except ValueError as err:
            require(str(err)=="candidate source drift" and not any(root.iterdir()),"partial-stage rollback")
        else:
            raise ValueError("corrupt stage published")
        finally:
            c.replay.verified_snapshot=checked
        installed=c.install()
        require(c.status()=="INSTALLED_VERIFIED","candidate health failure")
        try:
            c.install()
        except ValueError as err:
            require(str(err)=="candidate install already exists","wrong no-overwrite verdict")
        else:
            raise ValueError("candidate overwritten")

        # The installation and cold health check are real. So is a child
        # fixture crash: the supervisor owns recovery, not the install path.
        result=c.start()
        source_health=c.source_health()


        extra=c.live/"UNMANAGED_SENTINEL"
        extra.write_bytes(b"must not be removed")
        try:
            c.uninstall()
        except ValueError:
            require(extra.read_bytes()==b"must not be removed" and c.live.is_dir(),"unmanaged file removed")
        else:
            raise ValueError("unmanaged install was removed")
        extra.unlink()
        require(c.uninstall()=="ABSENT" and not any(root.iterdir()),"candidate uninstall incomplete")
        # Test an interrupted delete *after* actual atomic isolation. The
        # disposable test workspace owns cleanup; operational uninstall never
        # guesses that a partially removed candidate is safe to delete again.
        from unittest.mock import patch
        c.install()
        first=c.quarantine/sorted(c.entries)[0]
        original_unlink=Path.unlink
        def denied(path,*args,**kwargs):
            if path==first:
                raise PermissionError("test-only post-quarantine injected failure")
            return original_unlink(path,*args,**kwargs)
        with patch.object(Path,"unlink",denied):
            try:
                c.uninstall()
            except PermissionError:
                require(c.status()=="QUARANTINED" and not c.live.exists() and first.is_file(),
                        "interrupted delete was not quarantined")
            else:
                raise ValueError("interruption did not stop uninstall")
        require(c.uninstall()=="QUARANTINED" and first.is_file(),"blind uninstall retry")

        return {"scope":"synthetic_only","platform":sys.platform,"accepted":False,
                "real_install":False,"isolated_install":True,"uninstalled":True,
                "no_overwrite":True,"missing_dependency_rollback":True,"unmanaged_preserved":True,
                "partial_stage_rollback":True,"quarantine_verified":True,
                "manifest_lf_sha256":installed["manifest_lf_sha256"],
                "installed_inputs":installed["inputs"],"file_supervision":result,
                "q04_source_lifecycle":source_health}


def cli(action):
    if action=="--exercise":
        return exercise()
    root=HERE.parent/"r10-isolated-workspace"
    commands={"--install":"install","--status":"status","--start":"start","--health":"source_health","--uninstall":"uninstall"}
    require(action in commands,"unsupported isolated action")
    if action=="--install" and not os.path.lexists(root):
        root.mkdir()
        try:
            return CandidateSandbox(root).install()
        except BaseException:
            if not any(root.iterdir()):
                root.rmdir()
            raise
    if action in ("--status","--uninstall") and not os.path.lexists(root):
        return "ABSENT"
    if action=="--status":
        plain(root,directory=True)
        if (root/".candidate-operation").is_dir():
            return "BUSY"
    return getattr(CandidateSandbox(root),commands[action])()


if __name__=="__main__":
    try:
        require(len(sys.argv)==2,"one fixed candidate action required")
        print(json.dumps(cli(sys.argv[1]),sort_keys=True))
    except (subprocess.CalledProcessError,subprocess.TimeoutExpired) as e:
        print(json.dumps({"scope":"synthetic_only","status":"held","accepted":False,
              "error":type(e).__name__,"code":getattr(e,"returncode",None),
              "stderr_sha256":sha256(e.stderr or b"").hexdigest()}))
        raise SystemExit(1)
    except Exception as e:
        print(json.dumps({"scope":"synthetic_only","status":"held","accepted":False,
                          "error":type(e).__name__}))
        raise SystemExit(1)
