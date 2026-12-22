"""Trusted host transport for one disposable no-credential sandbox occurrence.
Container create/inspect/lifetime/removal are caller-owned; use the P136 policy +
RO /work and /harness, 64MiB /tmp tmpfs, fixed nonroot PID1 sleep. No candidate
source or hidden assertions in the independent oracle container. No auto retry.
"""
import base64
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import selectors
import subprocess
import time

CAP=4*1024*1024
REQ=262144
OUT=262144
ERR=8192
OPS=('commit','commit-before','commit-after','read','verify')
PY=['/usr/local/bin/python','-I','-S','-B']
class Hold(Exception): pass

def need(x):
    if not x: raise Hold('HOLD_CASE')

def capture(argv,data,env,timeout,out_cap,err_cap):
    """Bounded full-duplex pipe capture; never log child output. On timeout caller
    MUST remove owned container. Killing Docker CLI does not kill exec process."""
    p=subprocess.Popen(argv,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env,cwd=env['HOME'],close_fds=True,start_new_session=True)
    sel=selectors.DefaultSelector();parts=[bytearray(),bytearray()];off=0;deadline=time.monotonic()+timeout
    try:
        for i,stream in enumerate((p.stdout,p.stderr)):
            os.set_blocking(stream.fileno(),False);sel.register(stream,selectors.EVENT_READ,i)
        os.set_blocking(p.stdin.fileno(),False)
        if data: sel.register(p.stdin,selectors.EVENT_WRITE,2)
        else:p.stdin.close()
        while sel.get_map():
            remaining=deadline-time.monotonic();need(remaining>0)
            for key,_ in sel.select(min(remaining,0.1)):
                if key.data==2:
                    try:n=os.write(key.fileobj.fileno(),data[off:off+4096]);off+=n
                    except BlockingIOError:continue
                    except BrokenPipeError: raise Hold('HOLD_STDIN') from None
                    if off==len(data):sel.unregister(key.fileobj);key.fileobj.close()
                else:
                    try:b=os.read(key.fileobj.fileno(),4096)
                    except BlockingIOError:continue
                    if not b:sel.unregister(key.fileobj);continue
                    dst=parts[key.data];cap=(out_cap,err_cap)[key.data];need(len(dst)+len(b)<=cap);dst.extend(b)
        try:rc=p.wait(timeout=max(0,deadline-time.monotonic()))
        except subprocess.TimeoutExpired: raise Hold('HOLD_TIMEOUT') from None
        return rc,bytes(parts[0]),bytes(parts[1])
    finally:
        if p.poll() is None:p.kill();p.wait(timeout=5)
        sel.close()
        for stream in (p.stdin,p.stdout,p.stderr):stream.close()

class DockerExec:
    """Fixed command transport, injected fake for unit tests. Before construction
    trusted caller verifies exact ID/name/nonce, immutable image, config and mounts;
    on any failure no reuse: force-remove exact owned IDs and verify empty label list.
    """
    def __init__(self,cid,uid,gid,private_dir,*,_capture=capture):
        need(type(cid) is str and re.fullmatch('[a-f0-9]{64}',cid))
        need(type(uid) is int and type(gid) is int and uid>0 and gid>0)
        p=Path(private_dir);need(p.is_absolute() and p.is_dir() and p.stat().st_uid==os.getuid() and p.stat().st_mode&0o077==0)
        self.base=['/usr/bin/docker','--config',str(p),'--host','unix:///var/run/docker.sock','exec','--interactive','--user',f'{uid}:{gid}','--workdir','/work',cid]
        self.env={'PATH':'/usr/bin:/bin','HOME':str(p),'DOCKER_CONFIG':str(p),'LC_ALL':'C'};self._capture=_capture
    def worker(self,op):
        need(op in ('init','snapshot','quiescent','checkpoint'))
        return self._capture(self.base+PY+['/harness/case_worker.py',op],b'',self.env,10,CAP if op=='snapshot' else 4096,ERR)
    def candidate(self,op,raw):
        need(type(op) is str and op in OPS and type(raw) is bytes and len(raw)<=REQ)
        return self._capture(self.base+PY+['/work/v16_cli.py',op,'/tmp/store'],raw,self.env,8,OUT,ERR)

def b64(raw):return base64.b64encode(raw).decode('ascii')
def reply(raw):
    rc,out,err=raw;need(type(rc) is int and 0<=rc<=255 and type(out) is bytes and len(out)<=OUT and type(err) is bytes and len(err)<=ERR)
    # Docker CLI exit codes 125/126/127 not valid contract responses. Treat unknown
    # process/transport failures as HOLD, not candidate denial/committed evidence.
    need(rc in (0,2,73,74));return {'rc':rc,'stdout':b64(out),'stderr':b64(err)}

class Session:
    """Single trusted host caller (sequential steps); `race` only controlled concurrency.
    Any failed plumbing call permanently poisons session, caller must clean it up.
    Candidate outputs never used as control input. Oracle payload inputs come from
    trusted test logic, not candidate response assertions.
    """
    def __init__(self,transport,observe=lambda stage:None):self.t=transport;self.ready=False;self.poisoned=False;self.observe=observe
    def _worker(self,op):
        rc,out,err=self.t.worker(op);need(rc==0 and err==b'' and type(out) is bytes and len(out)<=(CAP if op=='snapshot' else 4096));return out
    def init(self):
        self.observe("TRACE_INIT")
        need(not self.ready and not self.poisoned)
        try:
            cp=json.loads(self._worker('init'));need(type(cp) is dict and set(cp)=={'store','generation','head'});self.ready=True;return cp
        except Exception:self.poisoned=True;raise Hold('HOLD_INIT') from None
    def checkpoint(self):
        self.observe("CHECKPOINT")
        need(self.ready and not self.poisoned)
        try:
            cp=json.loads(self._worker('checkpoint'));need(type(cp) is dict and set(cp)=={'store','generation','head'});return cp
        except Exception:self.poisoned=True;raise Hold('HOLD_CHECKPOINT') from None
    def step(self,kind,op,requests,commit_request=None):
        self.observe("REQUEST_VALIDATION")
        need(self.ready and not self.poisoned)
        try:
            need(kind in ('commit','after','before','denied','read','verify','race'))
            need(type(requests) is list and len(requests)==(2 if kind=='race' else 1))
            need(op in OPS and (kind!='race' or op=='commit'))
            # `requests` are trusted JSON objects; malformed raw inputs can use a
            # separate explicit test with oracle kind denied, not via this helper.
            bodies=[json.dumps(q,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()+b'\n' for q in requests]
            need(all(len(q)<=REQ for q in bodies))
            self.observe("BEFORE_SNAPSHOT")
            before=self._worker('snapshot');need(0<len(before)<=CAP)
            self.observe("CANDIDATE_TRANSPORT")
            if kind=='race':
                with ThreadPoolExecutor(max_workers=2) as pool:
                    f=[pool.submit(self.t.candidate,op,q) for q in bodies]; responses=[reply(x.result()) for x in f]
            else:responses=reply(self.t.candidate(op,bodies[0]))
            # Snapshot worker checks process quiescence before and after export.
            self.observe("AFTER_SNAPSHOT")
            after=self._worker('snapshot');need(0<len(after)<=CAP)
            self.observe("PAYLOAD_BINDING")
            payload={'kind':kind,'before':b64(before),'after':b64(after),'request':requests if kind=='race' else requests[0], 'response':responses,'commit_request':commit_request}
            blob=json.dumps(payload,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode();need(len(blob)<=12*1024*1024)
            return blob
        except Exception:self.poisoned=True;raise Hold('HOLD_STEP') from None
