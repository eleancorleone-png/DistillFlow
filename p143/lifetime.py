"""Persistent Docker lifetime, trusted PID1 only, strict P139 inspect policy.
Caller provides private *fresh* roots, no model-selected paths/options. Pull fixed
image outside beforehand in separate no-secret job; this module never pulls.
"""
import json,os,re,secrets,subprocess
from pathlib import Path
from contextlib import contextmanager
from supervisor import capture,Hold,need
IMAGE='docker.io/library/python@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2'
DOCKER='/usr/bin/docker';SOCKET='unix:///var/run/docker.sock';LABEL='org.distillflow.sandbox.nonce'
MEMORY=256*1024*1024;ID=re.compile(r'^[a-f0-9]{64}$')
PID1=['-I','-S','-B','-c','import time;time.sleep(1800)']

@contextmanager
def checked(stage):
    try:yield
    except Exception:raise Hold(stage) from None

def one(raw):
    x=json.loads(raw);need(type(x) is list and len(x)==1 and type(x[0]) is dict);return x[0]

class Lifetime:
    def __init__(self,root,*,_capture=capture):
        self.root=Path(root); self.uid=os.getuid();self.gid=os.getgid();need(self.uid>0 and self.gid>0)
        self.work=self.root/'work';self.harness=self.root/'harness';self.private=self.root/'private'
        for p in (self.work,self.harness,self.private):p.mkdir(mode=0o700)
        self.nonce=secrets.token_hex(16);self.name='df-grade-'+self.nonce;self.tag=LABEL+'='+self.nonce
        self.base=[DOCKER,'--config',str(self.private),'--host',SOCKET];self.env={'PATH':'/usr/bin:/bin','HOME':str(self.private),'DOCKER_CONFIG':str(self.private),'LC_ALL':'C'}
        self._capture=_capture;self.cid=None;self.create_attempted=False;self.cleanup_verified=False
    def control(self,args):
        rc,out,err=self._capture(self.base+args,b'',self.env,10,65536,8192)
        need(rc==0);return out
    def start(self):
        need(not self.create_attempted)
        with checked('IMAGE_INSPECT'):
            image=one(self.control(['image','inspect',IMAGE]));self.image_id=image['Id'];need(re.fullmatch('sha256:[a-f0-9]{64}',self.image_id))
            digests={q.split('@',1)[1] for q in image['RepoDigests'] if re.fullmatch(r'(?:docker\.io/library/|library/)?python@sha256:[0-9a-f]{64}',q)}
            need(digests=={IMAGE.split('@',1)[1]} and image['Os']=='linux')
            self.image_env=dict(x.split('=',1) for x in image['Config']['Env']);self.image_env.update(HOME='/tmp',TMPDIR='/tmp')
        args=['create','--pull','never','--name',self.name,'--label',self.tag,'--network','none','--read-only',
              '--cap-drop','ALL','--security-opt','no-new-privileges','--user',f'{self.uid}:{self.gid}','--workdir','/work',
              '--pids-limit','64','--memory',str(MEMORY),'--memory-swap',str(MEMORY),'--cpus','1','--ipc','private','--shm-size','16777216',
              '--ulimit','nofile=64:64','--ulimit','fsize=4194304:4194304','--log-driver','none','--env','HOME=/tmp','--env','TMPDIR=/tmp',
              '--tmpfs','/tmp:rw,nosuid,nodev,noexec,size=64m',
              '--mount',f'type=bind,src={self.work},dst=/work,readonly,bind-propagation=rprivate',
              '--mount',f'type=bind,src={self.harness},dst=/harness,readonly,bind-propagation=rprivate',
              '--entrypoint','/usr/local/bin/python',IMAGE,*PID1]
        self.create_attempted=True
        with checked('CREATE'):
            cid=self.control(args).decode('ascii').strip();need(ID.fullmatch(cid));self.cid=cid
        self.inspect(running=False)
        with checked('START'):
            self.control(['start',self.cid]);self.inspect(running=True)
        return self.cid
    def inspect(self,running=True):
        with checked('INSPECT_READ'): x=one(self.control(['container','inspect',self.cid]))
        inspect_policy(x,self.cid,self.name,self.nonce,self.image_id,f'{self.uid}:{self.gid}',self.image_env,self.work,self.harness,PID1)
        with checked('INSPECT_STATE'):
            state=x['State'];need(state['Status']==('running' if running else 'created') and state['Running'] is running and not state['OOMKilled'] and not state['Error'])
        return x
    def close(self):
        if not self.create_attempted:self.cleanup_verified=True;return True
        def owned():
            lines=self.control(['container','ls','-aq','--no-trunc','--filter','label='+self.tag]).decode('ascii').splitlines()
            need(len(lines)<=1 and all(ID.fullmatch(x) for x in lines));return lines
        try:
            ids=owned()
            if self.cid is not None:need(ids==[self.cid])
            for ident in ids:
                x=one(self.control(['container','inspect',ident]));need(x['Id']==ident and x['Name']=='/'+self.name and x['Config']['Labels'].get(LABEL)==self.nonce)
                self.control(['container','rm','-f',ident])
            self.cleanup_verified=not owned() and self.cid is not None
        except Exception:self.cleanup_verified=False
        return self.cleanup_verified
def inspect_policy(x,cid,name,nonce,image_id,uidgid,env,work,harness,argv):
    with checked('INSPECT_CONFIG'):
        need(x['Id']==cid and x['Name']=='/'+name and x['Image']==image_id)
        c=x['Config']; h=x['HostConfig']
        need(c['Labels'].get(LABEL)==nonce and c['User']==uidgid and c['WorkingDir']=='/work' and c['Image']==IMAGE)
        need(c['Entrypoint']==['/usr/local/bin/python'] and c['Cmd']==argv and not c['Tty'] and not c['OpenStdin'])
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
