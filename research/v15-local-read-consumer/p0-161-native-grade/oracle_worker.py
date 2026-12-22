"""Fixed, no-secret worker. Invoke in a fresh private cwd with scrubbed env, isolated
non-root process/container, resource limit and no network; never mount candidate source.
Stdin only, no filenames in request, bounded logical SQLite exports. Output PASS/FAIL only.
"""
import os,sys,resource,base64
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import oracle as o
def raw(s,cap):
 o.need(type(s) is str and len(s)<=((cap+2)//3)*4)
 b=base64.b64decode(s,validate=True);o.need(len(b)<=cap);return b
def main():
 o.need(os.getuid()!=0)
 o.need(set(os.environ)<= {'PATH','HOME','TMPDIR','LANG','LC_ALL','TZ','PYTHONCOERCECLOCALE'})
 resource.setrlimit(resource.RLIMIT_AS,(256*1024*1024,256*1024*1024))
 resource.setrlimit(resource.RLIMIT_CPU,(8,8))
 cap=12*1024*1024
 x=o.strict(sys.stdin.buffer.read(cap+1),cap)
 o.need(type(x) is dict and set(x)=={'kind','before','after','request','response','commit_request'})
 a=o.snapshot(raw(x['before'],4*1024*1024));b=o.snapshot(raw(x['after'],4*1024*1024))
 kind=x['kind'];q=x['request'];res=x['response'];cr=x['commit_request']
 def reply(y):
  o.need(type(y) is dict and set(y)=={'rc','stdout','stderr'} and type(y['rc']) is int and raw(y['stderr'],8192)==b'')
  return y['rc'],raw(y['stdout'],262144)
 if kind=='race':
  o.need(type(res) is list and len(res)==2);o.race_responses(a,b,q,[reply(y) for y in res])
 else:
  rc,out=reply(res)
  if kind=='commit':o.commit_response(a,b,q,rc,out)
  elif kind=='after':o.after_unknown(a,b,q,rc,out)
  elif kind in ('before','denied'):o.status_unchanged(a,b,rc,out,kind)
  elif kind=='read':o.checked_read(a,b,q,cr,rc,out)
  elif kind=='verify':o.checked_verify(a,b,q,rc,out)
  else:raise ValueError('invalid kind')
 print('{"status":"PASS"}')
if __name__=='__main__':
 try:main()
 except Exception:
  print('{"status":"FAIL"}');raise SystemExit(2)
