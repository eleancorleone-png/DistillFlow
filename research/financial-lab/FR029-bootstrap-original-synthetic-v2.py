import os,sys,stat,re,json,hashlib,base64,csv,subprocess,urllib.request,urllib.error
from pathlib import Path,PurePosixPath
stage="HOST"
def need(v): 
 if not v:raise ValueError("FR029_GATE")
def sha(b):return hashlib.sha256(b).hexdigest()
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*a,**k):return None
try:
 need(os.name=="nt" and sys.version_info[:3]==(3,11,9) and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode)
 w=Path(os.environ["SystemRoot"])/"System32"
 def native(name,*args):
  p=subprocess.run([str(w/name),*args],capture_output=True,text=True,timeout=30)
  need(p.returncode==0 and not p.stderr);return p.stdout
 groups=native("whoami.exe","/groups","/fo","csv","/nh")
 need("S-1-16-8192" in groups and "S-1-16-12288" not in groups and "S-1-5-32-544" not in groups)
 user=list(csv.reader(native("whoami.exe","/user","/fo","csv","/nh").splitlines()))
 need(len(user)==1 and len(user[0])==2 and re.fullmatch(r"S-1-5-21(?:-[0-9]+){4}",user[0][1]))
 sid=user[0][1]
 stage="PRIVATE_PARENT"
 parent=Path(os.environ["LOCALAPPDATA"])
 need(parent.is_absolute() and parent.resolve(strict=True)==parent and all(k not in str(parent).casefold() for k in ("onedrive","dropbox","google drive","icloud")))
 for anc in (parent,*parent.parents):
  st=anc.lstat();need(stat.S_ISDIR(st.st_mode) and not st.st_file_attributes & 0x400)
 root=parent/"DistillFlow-FR028-20250102"
 need(not os.path.lexists(root))
 stage="CODE_FETCH_ONLY"
 url="https://raw.githubusercontent.com/eleancorleone-png/DistillFlow/4e22977154d0290e028e8f0f1ac7b1d19e184a7c/research/financial-lab/DF-FR-029-code-only-payload-v2.json"
 q=urllib.request.Request(url,method="GET",headers={"Accept-Encoding":"identity"})
 op=urllib.request.build_opener(NoRedirect())
 with op.open(q,timeout=30) as r:
  need(r.status==200 and r.geturl()==url and r.headers.get("Content-Encoding","identity").lower()=="identity")
  raw=r.read(305861)
 need(len(raw)==305860 and sha(raw)=="a8e112da2c4b9f8c7213d848640b049ab02300fe06d1223dbc929e901004d895")
 j=json.loads(raw);need(set(j)=={"manifest","files"} and len(j["files"])==19 and set(j["manifest"])==set(j["files"]))
 stage="PRIVATE_ROOT_CREATE"
 root.mkdir()
 need(root.resolve(strict=True)==root)
 native("icacls.exe",str(root),"/grant:r","*"+sid+":(OI)(CI)F","*S-1-5-18:(OI)(CI)F","*S-1-5-32-544:(OI)(CI)F")
 native("icacls.exe",str(root),"/inheritance:r")
 code=root/"code";trial=root/"synthetic-trial";code.mkdir();trial.mkdir()
 stage="CODE_MATERIALIZE"
 for k,h in sorted(j["manifest"].items()):
  p=PurePosixPath(k);need(not p.is_absolute() and len(p.parts)>=2 and all(re.fullmatch(r"[A-Za-z0-9_.-]+",v) and v not in (".","..") for v in p.parts))
  data=base64.b64decode(j["files"][k],validate=True);need(sha(data)==h)
  f=code.joinpath(*p.parts);f.parent.mkdir(parents=True,exist_ok=True)
  with f.open("xb") as stream:stream.write(data);stream.flush();os.fsync(stream.fileno())
  need(sha(f.read_bytes())==h)
 stage="SYNTHETIC_QUALIFICATION"
 p=subprocess.run([sys.executable,"-I","-B","-S",str(code/"df-fr-023-b-author"/"qualification.py"),"prepare",str(trial)],capture_output=True,text=True,timeout=180)
 if p.returncode or p.stderr:
  try:
   x=json.loads(p.stdout)
   allowed=("ENTRY","SOURCE_PINS","FRESH_TRIAL","NATIVE_READ","SYNTHETIC_CORE","EXCLUSIVE_COMMIT","FRESH_REOPEN","READONLY")
   if x.get("status")=="HOLD" and x.get("stage") in allowed and x.get("body") is None:stage=x["stage"]
  except (ValueError,TypeError,AttributeError):pass
  raise ValueError("FR029_SYNTHETIC_HOLD")
 expected={"status":"PASS_LOCAL_SYNTHETIC_PREPARATION","rows":1440,"native_clock":True,"fresh_readonly":True,"actual_market_data":False,"real_requests":0,"real_mode":"LOCKED"}
 need(json.loads(p.stdout)==expected)
 print(json.dumps({"status":"PASS_SCOPED_ORIGINAL_SYNTHETIC_PREPARATION","verified_ordinary":True,"python":"3.11.9","code_files":19,"rows":1440,"private_root_verified":True,"fresh_readonly":True,"real_requests":0,"real_data":False,"real_mode":"LOCKED"},sort_keys=True))
except Exception:
 print(json.dumps({"status":"HOLD","stage":stage,"real_requests":0,"real_data":False,"body":None},sort_keys=True));sys.exit(2)
