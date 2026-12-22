"""Trusted Linux host sandbox adapter. Only use after hosted policy qualification.
No path, command, environment, or Docker option is supplied by the model.
Harness bytes and name allowlist are fixed by trusted host configuration.
"""
import json
from contextlib import contextmanager
import os
import re
import secrets
import selectors
import subprocess
import tempfile
import time
from pathlib import Path
from types import MappingProxyType

IMAGE = 'docker.io/library/python@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2'
DOCKER = '/usr/bin/docker'
SOCKET = 'unix:///var/run/docker.sock'
LABEL = 'org.distillflow.sandbox.nonce'
SUITES = ('unit', 'integration')
FILE_CAP = 65536
TOTAL_CAP = 524288
LOG_CAP = 8192
CONTROL_CAP = 65536
MEMORY = 256 * 1024 * 1024
TIMEOUT = 20
CONTROL_TIMEOUT = 10
ID = re.compile(r'^[a-f0-9]{64}$')
NAME = re.compile(r'^[A-Za-z0-9_][A-Za-z0-9_.-]{0,60}\.py$')

class Hold(Exception): pass
class StageHold(Hold):
    def __init__(self, stage, exception_type):
        self.stage=stage; self.exception_type=exception_type

ERRORS=(OSError,Hold,ValueError,KeyError,TypeError,subprocess.SubprocessError)

@contextmanager
def checked(stage):
    try: yield
    except StageHold: raise
    except ERRORS as exc: raise StageHold(stage,type(exc).__name__) from None

def diag(stage, exception_type=None, cleanup_stage=None, cleanup_exception_type=None):
    return {'stage':stage,'exception_type':exception_type,'cleanup_stage':cleanup_stage,'cleanup_exception_type':cleanup_exception_type}


def need(ok):
    if not ok:
        raise Hold()

def command(argv, env, timeout, cap):
    """Concurrent bounded capture. Never emit Docker/candidate output to host logs."""
    p = subprocess.Popen(argv, env=env, cwd=env['HOME'], stdin=subprocess.DEVNULL,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, close_fds=True,
                         start_new_session=True)
    sel = selectors.DefaultSelector()
    parts = [bytearray(), bytearray()]
    truncated = False
    timed_out = False
    try:
        for i, stream in enumerate((p.stdout, p.stderr)):
            os.set_blocking(stream.fileno(), False)
            sel.register(stream, selectors.EVENT_READ, i)
        deadline = time.monotonic() + timeout
        while sel.get_map():
            remain = deadline - time.monotonic()
            if remain <= 0:
                timed_out = True
                break
            for key, _ in sel.select(min(remain, 0.1)):
                try: block = os.read(key.fileobj.fileno(), 4096)
                except BlockingIOError: continue
                if not block:
                    sel.unregister(key.fileobj)
                else:
                    dst = parts[key.data]
                    n = max(0, cap-len(dst))
                    dst.extend(block[:n]); truncated |= len(block)>n
        if not timed_out:
            try: p.wait(timeout=max(0, deadline-time.monotonic()))
            except subprocess.TimeoutExpired: timed_out = True
    finally:
        if p.poll() is None:
            p.kill(); p.wait(timeout=CONTROL_TIMEOUT)
        sel.close()
        p.stdout.close(); p.stderr.close()
    return p.returncode, bytes(parts[0]), bytes(parts[1]), truncated, timed_out

def _json_one(raw):
    val = json.loads(raw)
    need(type(val) is list and len(val)==1 and type(val[0]) is dict)
    return val[0]

def _result(status, start, cleanup=False, rc=None, stdout=b'', stderr=b'', truncated=False, diagnostic=None):
    # 16KiB captured bytes total, worst JSON escape expansion < 100KiB.
    return json.dumps({'status':status,'exit_code':rc,'stdout':stdout.decode('utf-8','replace'),
                       'stderr':stderr.decode('utf-8','replace'), 'elapsed_ms':max(0,int((time.monotonic()-start)*1000)),
                       'truncated':truncated, 'cleanup_verified':cleanup, 'diagnostic':diagnostic or diag('COMPLETE')}, separators=(',',':'), ensure_ascii=False).encode('utf-8')

class Runner:
    def __init__(self, allowed_names, public_harness, *, _command=command):
        # Config trusted, snapshot untrusted. public_harness only two fixed script byte strings.
        need(type(allowed_names) in (set,frozenset) and 0<len(allowed_names)<=16 and all(type(n) is str and NAME.fullmatch(n) for n in allowed_names))
        need(type(public_harness) is dict and set(public_harness)==set(SUITES))
        need(all(type(v) is bytes and 0<len(v)<=FILE_CAP for v in public_harness.values()))
        self.names=frozenset(allowed_names); self.harness=dict(public_harness); self._command=_command
        self.uid=os.getuid(); self.gid=os.getgid(); need(self.uid!=0 and self.gid!=0)

    def __call__(self, suite_enum, immutable_snapshot):
        start=time.monotonic()
        try:
            need(type(suite_enum) is str and suite_enum in SUITES)
            need(type(immutable_snapshot) is MappingProxyType)
            snap=dict(immutable_snapshot)
            need(0<len(snap)<=16 and set(snap)<=self.names)
            need(all(type(b) is bytes and len(b)<=FILE_CAP for b in snap.values()) and sum(map(len,snap.values()))<=TOTAL_CAP)
        except (Hold, ValueError, TypeError) as exc: return _result('REJECTED',start,diagnostic=diag('SNAPSHOT',type(exc).__name__))
        try:
            with tempfile.TemporaryDirectory(prefix='df-run-') as raw:
                return self._run(Path(raw),suite_enum,snap,start)
        except StageHold as exc:
            return _result('INFRA_ERROR',start,diagnostic=diag(exc.stage,exc.exception_type))
        except ERRORS as exc:
            return _result('INFRA_ERROR',start,diagnostic=diag('TEMP_SETUP_OR_REMOVE',type(exc).__name__))

    def _run(self, root, suite, snap, start):
        work=root/'work'; harness=root/'harness'; private=root/'private'
        for p in (work,harness,private): p.mkdir(mode=0o700)
        for n,b in snap.items():
            p=work/n; p.write_bytes(b); p.chmod(0o600)
        script=harness/(suite+'.py'); script.write_bytes(self.harness[suite]); script.chmod(0o400)
        # All host command processes have a fresh, empty config/home and explicit socket.
        env={'PATH':'/usr/bin:/bin','HOME':str(private),'DOCKER_CONFIG':str(private),'LC_ALL':'C'}
        base=[DOCKER,'--config',str(private),'--host',SOCKET]
        def invoke(args, timeout=CONTROL_TIMEOUT, cap=CONTROL_CAP):
            return self._command(base+args, env, timeout, cap)
        def control(args):
            rc,out,err,trunc,to=invoke(args)
            need(rc==0 and not trunc and not to)
            return out
        with checked('IMAGE_INSPECT'):
            image=_json_one(control(['image','inspect',IMAGE]))
            image_id=image['Id']; need(type(image_id) is str and image_id.startswith('sha256:') and ID.fullmatch(image_id[7:]))
            digests={q.split('@',1)[1] for q in image['RepoDigests'] if re.fullmatch(r'(?:docker\.io/library/|library/)?python@sha256:[0-9a-f]{64}',q)}
            need(digests=={IMAGE.split('@',1)[1]} and image['Os']=='linux')
            # No host-supplied secrets in container env; only fixed image defaults + these overrides.
            expected_env=dict(x.split('=',1) for x in (image['Config']['Env'] or []))
            expected_env.update(HOME='/tmp',TMPDIR='/tmp')
        nonce=secrets.token_hex(16); name='df-run-'+nonce; tag=LABEL+'='+nonce
        uidgid=f'{self.uid}:{self.gid}'
        create=['create','--pull','never','--name',name,'--label',tag,'--network','none','--read-only',
                '--cap-drop','ALL','--security-opt','no-new-privileges','--user',uidgid,'--workdir','/work',
                '--pids-limit','64','--memory',str(MEMORY),'--memory-swap',str(MEMORY),'--cpus','1',
                '--ipc','private','--shm-size','16777216','--ulimit','nofile=64:64','--ulimit','fsize=4194304:4194304',
                '--log-driver','none','--env','HOME=/tmp','--env','TMPDIR=/tmp',
                '--tmpfs','/tmp:rw,nosuid,nodev,noexec,size=64m',
                '--mount',f'type=bind,src={work},dst=/work,readonly,bind-propagation=rprivate',
                '--mount',f'type=bind,src={harness},dst=/harness,readonly,bind-propagation=rprivate',
                '--entrypoint','/usr/local/bin/python',IMAGE,'-I','-S','-B',f'/harness/{suite}.py']
        status='INFRA_ERROR'; rc=None; stdout=stderr=b''; truncated=False; cid=None; create_uncertain=True
        diagnostic=diag('COMPLETE')
        try:
            phase='CREATE'
            create_out=control(create).decode('ascii').strip(); need(ID.fullmatch(create_out)); cid=create_out
            create_uncertain=False
            phase='INSPECT_READ'
            item=_json_one(control(['container','inspect',cid]))
            self._inspect(item,cid,name,nonce,image_id,uidgid,expected_env,work,harness,suite)
            phase='ATTACH'
            attach_rc,stdout,stderr,truncated,timed_out=invoke(['start','--attach',cid],TIMEOUT,LOG_CAP)
            if timed_out:
                status='TIMEOUT'; diagnostic=diag('ATTACH_TIMEOUT')
            else:
                phase='EXIT_INSPECT_READ'
                end=_json_one(control(['container','inspect',cid]))
                self._inspect(end,cid,name,nonce,image_id,uidgid,expected_env,work,harness,suite)
                phase='EXIT_STATE'
                state=end['State']; need(state['Status']=='exited' and not state['Running'] and not state['OOMKilled'] and not state['Error'])
                rc=state['ExitCode']; need(type(rc) is int and 0<=rc<=255 and attach_rc==rc)
                status='INFRA_ERROR' if truncated else ('PASS' if rc==0 else 'FAIL')
                if truncated: diagnostic=diag('ATTACH_TRUNCATED')
        except ERRORS as exc:
            diagnostic=diag(exc.stage,exc.exception_type) if isinstance(exc,StageHold) else diag(phase,type(exc).__name__)
            status='INFRA_ERROR'; rc=None
        finally:
            cleanup=False
            try:
                def owned():
                    lines=control(['container','ls','-aq','--no-trunc','--filter','label='+tag]).decode('ascii').splitlines()
                    need(len(lines)<=1 and all(ID.fullmatch(x) for x in lines)); return lines
                cleanup_phase='CLEANUP_LIST'
                owned_ids=owned()
                if cid is not None: need(owned_ids==[cid])
                for ident in owned_ids:
                    cleanup_phase='CLEANUP_OWNERSHIP'
                    item=_json_one(control(['container','inspect',ident]))
                    need(item['Id']==ident and item['Name']=='/'+name and item['Config']['Labels'].get(LABEL)==nonce and (cid is None or ident==cid))
                    cleanup_phase='CLEANUP_REMOVE'
                    control(['container','rm','-f',ident])
                cleanup_phase='CLEANUP_EMPTY'
                empty=not owned()
                cleanup=empty and not create_uncertain
                if not cleanup: diagnostic['cleanup_stage']='CLEANUP_CREATE_UNCERTAIN' if empty else cleanup_phase
            except ERRORS as exc:
                diagnostic['cleanup_stage']=cleanup_phase; diagnostic['cleanup_exception_type']=type(exc).__name__
        if not cleanup: status='INFRA_ERROR'; rc=None
        return _result(status,start,cleanup,rc,stdout,stderr,truncated,diagnostic)

    @staticmethod
    def _inspect(x,cid,name,nonce,image_id,uidgid,env,work,harness,suite):
        with checked('INSPECT_CONFIG'):
            need(x['Id']==cid and x['Name']=='/'+name and x['Image']==image_id)
            c=x['Config']; h=x['HostConfig']
            need(c['Labels'].get(LABEL)==nonce and c['User']==uidgid and c['WorkingDir']=='/work' and c['Image']==IMAGE)
            need(c['Entrypoint']==['/usr/local/bin/python'] and c['Cmd']==['-I','-S','-B',f'/harness/{suite}.py'] and not c['Tty'] and not c['OpenStdin'])
        with checked('INSPECT_ENV'):
            need(dict(v.split('=',1) for v in c['Env'])==env and len(c['Env'])==len(env))
        with checked('INSPECT_NETWORK_CAP'):
            need(h['NetworkMode']=='none' and h['ReadonlyRootfs'] is True and h['Privileged'] is False and h['CapDrop']==['ALL'] and not h['CapAdd'])
            need(h['SecurityOpt'] in (['no-new-privileges'],['no-new-privileges:true']))
        with checked('INSPECT_RESOURCES'):
            need(h['PidsLimit']==64 and h['Memory']==MEMORY and h['MemorySwap']==MEMORY and h['NanoCpus']==1000000000 and h['ShmSize']==16777216)
        with checked('INSPECT_DEVICE'):
            need(h['LogConfig']['Type']=='none' and not h['Devices'] and not h['DeviceRequests'] and not h['DeviceCgroupRules'])
        with checked('INSPECT_NAMESPACES'):
            need(h['PidMode'] in ('','private') and h['IpcMode'] in ('','private') and h['UTSMode'] in ('','private') and not h['VolumesFrom'] and not h['Binds'])
        with checked('INSPECT_TMPFS'):
            need(h['Tmpfs']=={'/tmp':'rw,nosuid,nodev,noexec,size=64m'})
        with checked('INSPECT_LIFECYCLE'):
            need(h['RestartPolicy']['Name'] in ('','no') and not h['AutoRemove'] and not h['PublishAllPorts'] and not h['PortBindings'] and not h['Links'] and not h['ExtraHosts'])
        with checked('INSPECT_ULIMIT'):
            need({(v['Name'],v['Soft'],v['Hard']) for v in h['Ulimits']}=={('nofile',64,64),('fsize',4194304,4194304)})
        with checked('INSPECT_MOUNTS'):
            mounts=x['Mounts']; binds=[m for m in mounts if m['Type']=='bind']; others=[m for m in mounts if m['Type']!='bind']
            need(len(binds)==2 and {(m['Type'],m['Source'],m['Destination'],m['RW'],m['Propagation']) for m in binds}=={
                ('bind',str(work),'/work',False,'rprivate'),('bind',str(harness),'/harness',False,'rprivate')})
            need(not others or (len(others)==1 and others[0]['Type']=='tmpfs' and others[0]['Destination']=='/tmp' and others[0]['RW'] is True))
