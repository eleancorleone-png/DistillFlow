import os,sys,stat,re,json,hashlib,base64,csv,subprocess,urllib.request,urllib.error,ast,ctypes,uuid,contextlib
from pathlib import Path,PurePosixPath
stage="HOST_RUNTIME";last_token=None;code_gets=0;created=False
def need(v): 
 if not v:raise ValueError("FR029_GATE")
def sha(b):return hashlib.sha256(b).hexdigest()
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*a,**k):return None
try:
 need(os.name=="nt" and sys.version_info[:3]==(3,11,9) and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode)
 system32=Path(os.environ["SystemRoot"])/"System32"
 def native(name,*args):
  p=subprocess.run([str(system32/name),*args],capture_output=True,text=True,timeout=30)
  need(p.returncode==0 and not p.stderr);return p.stdout
 stage="HOST_EFFECTIVE_TOKEN"
 TOKEN=__native_namespace__
 def check(sid=None):
  global last_token
  last_token=TOKEN["observe"](sid)
  return last_token
 token=check();need(token["status"]=="PASS" and token["reason"]=="STANDARD_DEFAULT")
 stage="HOST_SID_BIND"
 user=list(csv.reader(native("whoami.exe","/user","/fo","csv","/nh").splitlines()))
 need(len(user)==1 and len(user[0])==2 and re.fullmatch(r"S-1-5-21(?:-[0-9]+){4}",user[0][1]))
 sid=user[0][1]
 need(check(sid)==token)
 stage="PRIVATE_PARENT"
 parent=Path(os.environ["LOCALAPPDATA"])
 # Query only current effective user's known folder and profile; no create.
 import ctypes as c
 from ctypes import wintypes as w
 k=c.WinDLL("kernel32",winmode=0x800,use_last_error=True);a=c.WinDLL("advapi32",winmode=0x800,use_last_error=True);u=c.WinDLL("userenv",winmode=0x800,use_last_error=True);sh=c.WinDLL("shell32",winmode=0x800,use_last_error=True);ole=c.WinDLL("ole32",winmode=0x800,use_last_error=True)
 def bind(dll,name,args,res):
  fn=getattr(dll,name);fn.argtypes=args;fn.restype=res;return fn
 h=w.HANDLE;dw=w.DWORD
 proc=bind(k,"GetCurrentProcess",[],h);close=bind(k,"CloseHandle",[h],w.BOOL);opent=bind(a,"OpenProcessToken",[h,dw,c.POINTER(h)],w.BOOL)
 getp=bind(u,"GetUserProfileDirectoryW",[h,w.LPWSTR,c.POINTER(dw)],w.BOOL)
 drive=bind(k,"GetDriveTypeW",[w.LPCWSTR],w.UINT)
 g=bind(sh,"SHGetKnownFolderPath",[c.c_void_p,dw,h,c.POINTER(c.c_void_p)],c.c_long);free=bind(ole,"CoTaskMemFree",[c.c_void_p],None)
 tok=h();need(opent(proc(),8,c.byref(tok)) and tok.value)
 try:
  pr=c.create_unicode_buffer(32768);size=dw(len(pr));need(getp(tok,pr,c.byref(size)) and 0<size.value<=len(pr))
 finally:need(close(tok))
 profile=Path(pr.value);gid=(c.c_ubyte*16).from_buffer_copy(uuid.UUID("f1b32785-6fba-4fcf-9d55-7b8e7f157091").bytes_le);kp=c.c_void_p()
 try:
  need(g(c.byref(gid),0x4000,None,c.byref(kp))==0 and kp.value);known=Path(c.wstring_at(kp))
 finally:
  if kp.value:free(kp)
 need(parent==known and parent!=profile and parent.is_relative_to(profile) and profile.is_absolute() and profile.resolve(strict=True)==profile and re.fullmatch(r"[A-Za-z]:\\",parent.anchor) and drive(parent.anchor)==3)
 volume=bind(k,"GetVolumeInformationW",[w.LPCWSTR,w.LPWSTR,dw,c.POINTER(dw),c.POINTER(dw),c.POINTER(dw),w.LPWSTR,dw],w.BOOL)
 fs=c.create_unicode_buffer(32);need(volume(parent.anchor,None,0,None,None,None,fs,len(fs)) and fs.value=="NTFS")
 need(parent.is_absolute() and parent.resolve(strict=True)==parent and all(k not in str(parent).casefold() for k in ("onedrive","dropbox","google drive","icloud")))
 for anc in (parent,*parent.parents):
  st=anc.lstat();need(stat.S_ISDIR(st.st_mode) and not st.st_file_attributes & 0x400)
 root=parent/"DistillFlow-FR028-20250102"
 need(not os.path.lexists(root))
 stage="CODE_FETCH_ONLY"
 url="https://raw.githubusercontent.com/eleancorleone-png/DistillFlow/4e22977154d0290e028e8f0f1ac7b1d19e184a7c/research/financial-lab/DF-FR-029-code-only-payload-v2.json"
 q=urllib.request.Request(url,method="GET",headers={"Accept-Encoding":"identity"})
 op=urllib.request.build_opener(NoRedirect())
 code_gets=1
 with op.open(q,timeout=30) as r:
  need(r.status==200 and r.geturl()==url and r.headers.get("Content-Encoding","identity").lower()=="identity")
  raw=r.read(305861)
 need(len(raw)==305860 and sha(raw)=="a8e112da2c4b9f8c7213d848640b049ab02300fe06d1223dbc929e901004d895")
 def pairs(items):
  d={}
  for key,value in items:need(key not in d);d[key]=value
  return d
 j=json.loads(raw,object_pairs_hook=pairs);need(set(j)=={"manifest","files"} and len(j["files"])==19 and set(j["manifest"])==set(j["files"]))
 # Fully validate exact payload in memory before any target write.
 decoded={}
 for name,digest in sorted(j["manifest"].items()):
  pp=PurePosixPath(name);need(not pp.is_absolute() and len(pp.parts)>=2 and all(re.fullmatch(r"[A-Za-z0-9_.-]+",x) and x not in (".","..") for x in pp.parts))
  b=base64.b64decode(j["files"][name],validate=True);need(sha(b)==digest);decoded[name]=b
 def audit(event,_):
  if event in ("socket.connect","socket.bind","socket.getaddrinfo","urllib.Request"):raise RuntimeError("NO_NETWORK")
 sys.addaudithook(audit)
 # Reuse exact V1 documented private directory guard; no fresh ACL abstraction.
 source=decoded["df-fr-023-b-author/launch.py"];need(sha(source)=="6f5ef8fd094e1eacefee3c577bc127bee7644f7444dd16d8ff85024039f9123e")
 nodes=[n for n in ast.parse(source).body if isinstance(n,ast.FunctionDef) and n.name=="_first_directory"];need(len(nodes)==1)
 ns={"os":os,"Path":Path,"re":re,"json":json,"stat":stat,"contextmanager":contextlib.contextmanager}
 exec(compile(ast.Module(body=nodes,type_ignores=[]),"pinned-v1-private-guard","exec"),ns)
 guard=ns["_first_directory"]
 stage="PRIVATE_ROOT_CREATE"
 need(check(sid)==token and not os.path.lexists(root))
 root.mkdir();created=True
 need(root.resolve(strict=True)==root)
 native("icacls.exe",str(root),"/grant:r","*"+sid+":(OI)(CI)F","*S-1-5-18:(OI)(CI)F","*S-1-5-32-544:(OI)(CI)F")
 native("icacls.exe",str(root),"/inheritance:r")
 stage="PRIVATE_ACL_VERIFY"
 with guard(str(root),Path(sys.executable).resolve().parent,expected_entries=()):pass
 code=root/"code";trial=root/"synthetic-trial";code.mkdir();trial.mkdir()
 stage="CODE_MATERIALIZE"
 for k,h in sorted(j["manifest"].items()):
  p=PurePosixPath(k);need(not p.is_absolute() and len(p.parts)>=2 and all(re.fullmatch(r"[A-Za-z0-9_.-]+",v) and v not in (".","..") for v in p.parts))
  data=decoded[k];need(sha(data)==h)
  f=code.joinpath(*p.parts);f.parent.mkdir(parents=True,exist_ok=True)
  with f.open("xb") as stream:stream.write(data);stream.flush();os.fsync(stream.fileno())
  need(sha(f.read_bytes())==h)
 stage="SYNTHETIC_QUALIFICATION"
 need(check(sid)==token)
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
 need(check(sid)==token)
 print(json.dumps({"status":"PASS_SCOPED_ORIGINAL_SYNTHETIC_PREPARATION","code_gets":code_gets,"private_root_created":created,"token_class":"STANDARD_DEFAULT","verified_ordinary":True,"python":"3.11.9","code_files":19,"rows":1440,"private_root_verified":True,"fresh_readonly":True,"real_requests":0,"real_data":False,"real_mode":"LOCKED"},sort_keys=True))
except Exception:
 print(json.dumps({"status":"HOLD","stage":stage,"code_gets":code_gets,"private_root_created":created,"token":last_token,"real_requests":0,"real_data":False,"body":None},sort_keys=True));sys.exit(2)
