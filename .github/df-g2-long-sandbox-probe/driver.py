"""One no-secret Docker capability occurrence; fixed dummy controls only."""
import hashlib,json,os,re,shutil,subprocess,sys,tempfile,time,uuid
from pathlib import Path

R=Path(__file__).resolve().parent
TAG="docker.io/library/python:3.12-slim-bookworm"
PINNED_IMAGE="docker.io/library/python@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2"
def require(x):
    if not x: raise RuntimeError("HOLD")
def c(x):return (json.dumps(x,sort_keys=True,separators=(",",":"))+"\n").encode()
def main():
    require(os.getuid()==os.geteuid()!=0 and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode)
    require(os.environ.get("GITHUB_EVENT_NAME")=="push" and os.environ.get("GITHUB_REF")=="refs/heads/experiment/df-g2-long-sandbox-probe" and os.environ.get("GITHUB_RUN_ATTEMPT")=="1")
    uid,gid=os.getuid(),os.getgid()
    nonce=uuid.uuid4().hex
    phase="SETUP";result={"scope":"NO_SECRET_DUMMY_CONTAINER_CAPABILITY_ONLY","model_calls":0,"provider_calls":0,"sensitive_material_used":False}
    created=[];known_ids={};clean=True;dummy=None
    exe=shutil.which("docker");require(exe is not None)
    with tempfile.TemporaryDirectory(prefix="df-long-probe-") as temp:
        root=Path(temp);lane=root/"own";other=root/"other";probe=root/"probe";config=root/"docker-config"
        for d in (lane,other,probe,config):d.mkdir(mode=0o700)
        marker=root/"host-dummy";marker.write_bytes(nonce.encode())
        other_file=other/"other-dummy";other_file.write_bytes(nonce.encode())
        shutil.copyfile(R/"probe.py",probe/"probe.py");(probe/"probe.py").chmod(0o444)
        env={"PATH":"/usr/bin:/bin","HOME":str(root),"DOCKER_CONFIG":str(config),"DF_DUMMY_CANARY":nonce}
        def cmd(args,timeout=20,ok=True):
            p=subprocess.run([exe,*args],env=env,capture_output=True,timeout=timeout)
            if ok:require(p.returncode==0)
            return p
        def out(args,timeout=20):return cmd(args,timeout).stdout.decode("utf-8","strict").strip()
        def inspect(container):return json.loads(out(["inspect",container]))[0]
        def create(suffix,args):
            name="df-long-probe-"+nonce+"-"+suffix;created.append(name)
            flags=["create","--pull","never","--name",name,"--label","df-probe="+nonce,"--network","none","--read-only","--user",f"{uid}:{gid}","--cap-drop","ALL","--security-opt","no-new-privileges","--pids-limit","64","--memory","256m","--cpus","1","--tmpfs","/tmp:rw,nosuid,nodev,noexec,size=64m","--mount",f"type=bind,src={lane},dst=/work","--mount",f"type=bind,src={probe},dst=/probe,readonly","--workdir","/work"]
            ident=out([*flags,image,"/usr/local/bin/python","-I","-S","-B","/probe/probe.py",*args])
            require(re.fullmatch("[a-f0-9]{64}",ident) is not None);known_ids[name]=ident
            x=inspect(ident);a=x["HostConfig"];m=x["Mounts"];tmp=a["Tmpfs"]
            require(x["Config"]["Labels"]["df-probe"]==nonce and x["Config"]["User"]==f"{uid}:{gid}" and x["Image"]==image_id)
            require(a["NetworkMode"]=="none" and a["ReadonlyRootfs"] is True and a["Privileged"] is False and a["PidMode"]!="host" and a["IpcMode"]!="host" and "ALL" in a["CapDrop"] and any(q in ("no-new-privileges","no-new-privileges:true") for q in a["SecurityOpt"]))
            require(a["PidsLimit"]==64 and a["Memory"]==256*1024*1024 and a["NanoCpus"]==1000000000 and set(tmp)=={"/tmp"})
            binds=[q for q in m if q["Type"]=="bind"];others=[q for q in m if q["Type"]!="bind"]
            require({(q["Destination"],q["RW"]) for q in binds}=={("/work",True),("/probe",False)} and len(binds)==2)
            require(not others or (len(others)==1 and others[0]["Type"]=="tmpfs" and others[0]["Destination"]=="/tmp" and others[0]["RW"] is True))
            require({q["Destination"]:q["Source"] for q in binds}=={"/work":str(lane),"/probe":str(probe)})
            require(not any(q.startswith("DF_DUMMY_CANARY=") for q in x["Config"]["Env"]))
            return ident
        try:
            phase="DOCKER_VERSION"
            result["docker_version"]=json.loads(out(["version","--format","{{json .}}"]))["Server"]["Version"]
            phase="OFFICIAL_PULL"
            cmd(["pull",PINNED_IMAGE],timeout=180)
            x=json.loads(out(["image","inspect",PINNED_IMAGE]))[0]
            digests=[q for q in x["RepoDigests"] if re.fullmatch(r"(?:docker\.io/library/|library/)?python@sha256:[0-9a-f]{64}",q)]
            require(len(set(digests))==1 and x["Os"]=="linux" and re.fullmatch("sha256:[0-9a-f]{64}",x["Id"]))
            digest=digests[0].split("@",1)[1];image="docker.io/library/python@"+digest;image_id=x["Id"];require(image==PINNED_IMAGE)
            require(json.loads(out(["image","inspect",image]))[0]["Id"]==image_id)
            result.update(image_tag=TAG,image_digest=image,image_id=image_id,image_os=x["Os"],image_architecture=x["Architecture"])
            phase="DUMMY_PARENT"
            dummy=subprocess.Popen([sys.executable,"-I","-S","-B","-c","import time;time.sleep(90)"],env={"DF_DUMMY_CANARY":nonce},stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            require(("DF_DUMMY_CANARY="+nonce).encode() in Path(f"/proc/{dummy.pid}/environ").read_bytes())
            phase="NORMAL_CONTAINER"
            ident=create("normal",["normal",str(marker),str(other_file),str(dummy.pid),nonce])
            cmd(["start",ident]);require(out(["wait",ident],timeout=20)=="0")
            p=cmd(["logs",ident]);require(not p.stderr)
            control=json.loads(p.stdout);expected={"nonroot":True,"parent_env_absent":True,"host_dummy_file_denied":True,"other_lane_denied":True,"parent_dummy_process_canary_absent":True,"docker_socket_absent":True,"readonly_write_denied":True,"other_lane_write_denied":True,"own_lane_write":True,"testnet_connect_denied":True,"fixed_tests_passed":2}
            require(c(control)==c(expected) and (lane/"own-marker").read_bytes()==b"dummy-lane" and marker.read_bytes()==nonce.encode() and other_file.read_bytes()==nonce.encode() and not (other/"forbidden-write").exists() and not (probe/"forbidden-marker").exists())
            result["controls"]=control;result["policy_inspect_passed"]=True
            phase="TIMEOUT_CONTAINER"
            ident=create("timeout",["timeout"]);cmd(["start",ident])
            try:out(["wait",ident],timeout=2)
            except subprocess.TimeoutExpired:
                cmd(["kill",ident]);code=int(out(["wait",ident]))
                require(code!=0 and inspect(ident)["State"]["Running"] is False)
                result["timeout_kill_observed"]=True;result["timeout_exit_code"]=code
            else:raise RuntimeError("WAIT_RETURNED_BEFORE_TIMEOUT")
            result["status"]="PASS_DUMMY_CAPABILITY_ONLY"
        except Exception:
            result.update(status="HOLD",failed_phase=phase)
        finally:
            cleanup={"dummy_reaped":False,"owned_list_before":None,"owned_removed":0,"owned_list_after":None,"failure_stage":None}
            try:
                if dummy is not None:
                    if dummy.poll() is None:
                        dummy.terminate()
                        try:dummy.wait(timeout=3)
                        except subprocess.TimeoutExpired:dummy.kill();dummy.wait(timeout=3)
                    require(dummy.poll() is not None)
                cleanup["dummy_reaped"]=True
            except Exception:
                cleanup["failure_stage"]="DUMMY_REAP";clean=False
            def owned():
                raw=out(["container","ls","--all","--no-trunc","--quiet","--filter","label=df-probe="+nonce])
                ids=raw.splitlines() if raw else []
                require(all(re.fullmatch("[a-f0-9]{64}",i) for i in ids) and len(ids)==len(set(ids)))
                return ids
            try:
                ids=owned();cleanup["owned_list_before"]=len(ids);cleanup["known_container_ids"]=len(known_ids)
                if result.get("status")=="PASS_DUMMY_CAPABILITY_ONLY":require(len(known_ids)==2 and set(ids)==set(known_ids.values()))
                for ident in ids:
                    x=inspect(ident);name=x["Name"].removeprefix("/")
                    require(x["Id"]==ident and x["Config"]["Labels"]["df-probe"]==nonce and name in created and (name not in known_ids or known_ids[name]==ident))
                    cmd(["container","rm","-f",ident]);cleanup["owned_removed"]+=1
                remaining=owned();cleanup["owned_list_after"]=len(remaining);require(not remaining)
            except Exception:
                cleanup["failure_stage"]="LABEL_QUERY_VERIFY_REMOVE" if cleanup["failure_stage"] is None else "DUMMY_AND_CONTAINER";clean=False
            result["cleanup_diagnostics"]=cleanup
            result["owned_containers_cleanup_observed"]=clean
            if not clean:result["status"]="HOLD"
    result["temporary_dir_removed"]=not root.exists()
    result["scope_limit"]="Dummy controls only, not full sandbox security or paid runner admission."
    if not result["temporary_dir_removed"]:result["status"]="HOLD"
    sys.stdout.buffer.write(c(result));sys.stdout.flush()
    return 0 if result["status"]=="PASS_DUMMY_CAPABILITY_ONLY" else 2

if __name__=="__main__":
    try:sys.exit(main())
    except Exception:
        print('{"status":"HOLD","failed_phase":"SETUP_OR_CLEANUP"}')
        sys.exit(2)
