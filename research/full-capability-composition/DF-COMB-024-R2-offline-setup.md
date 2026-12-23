# DF-COMB-024: R2 private offline setup

Only for the exact DF-COMB-023-A-R2 Linux x86_64 CPython 3.12.16, glibc >=2.34 private diagnostic profile. The historical 023 consumer encountered uv default cache read-only (rc2 before venv creation); this recipe changes no R2 bytes, dependencies, permissions or global configuration. No diagnostic execution is required for setup readiness. Use ordinary stdlib-core if that meets the actual task; no silent downgrade to legacy. See official uv cache configuration https://docs.astral.sh/uv/reference/environment/#uv_cache_dir .

Supply absolute trusted paths R2, BASE (your own writable scratch), PY (existing CPython), UV (existing uv; measured 0.13.15). Supply external PIN from independently retained R2 receipt and PROFILE explicitly. No credentials needed. In one clean shell (do not inherit arbitrary environment overrides), fail-fast:

```sh
set -eu
umask 077
W=$(mktemp -d "$BASE/comb024-onboard-XXXXXXXX")
mkdir -m700 "$W/cache" "$W/tmp" "$W/home"
export UV_CACHE_DIR="$W/cache" TMPDIR="$W/tmp" HOME="$W/home" UV_PYTHON_DOWNLOADS=never
printf '%s\n' "$W"
"$PY" -I -S -B - "$R2" "$PIN" "$PROFILE" "$W" <<'PYCODE'
import hashlib,io,json,os,pathlib,platform,stat,sys,zipfile
P=pathlib.Path; H=lambda b:hashlib.sha256(b).hexdigest(); src,pin,sel,w=sys.argv[1:]; w=P(w)
assert sel=='mcp-diagnostic-2.15.1' and pin=='8754e0f3b27272413df2009923969fb6bd8381d5ffb11b29c39486a38999da5f', 'DENIED profile/pin'
assert sys.platform=='linux' and platform.machine()=='x86_64' and sys.version_info[:3]==(3,12,16) and platform.libc_ver()[0]=='glibc' and tuple(map(int,platform.libc_ver()[1].split('.'))) >= (2,34)
assert w.is_absolute() and w.resolve()==w and w.stat().st_uid==os.getuid() and stat.S_IMODE(w.stat().st_mode)==0o700
raw=P(src).read_bytes(); assert len(raw)==9983597 and H(raw)==pin,'DENIED outer byte pin'
def entries(raw):
 d={}
 with zipfile.ZipFile(io.BytesIO(raw)) as z:
  for i in z.infolist():
   n=i.filename;q=pathlib.PurePosixPath(n)
   assert n and str(q)==n and not q.is_absolute() and '..' not in q.parts and '\\' not in n and n not in d and stat.S_ISREG(i.external_attr>>16) and not i.is_dir()
   d[n]=z.read(i)
 return d
def manifest(d,m,fn):
 assert set(d)==set(m)|{fn}; assert all(m[n]=={'bytes':len(d[n]),'sha256':H(d[n])} for n in m)
def dump(d,target):
 target.mkdir(mode=0o700)
 for n,b in d.items():
  f=target/n;f.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
  with f.open('xb') as fp:fp.write(b)
  assert f.stat().st_uid==os.getuid() and stat.S_IMODE(f.stat().st_mode)==0o600 and f.read_bytes()==b
 for q in target.rglob('*'):
  assert q.stat().st_uid==os.getuid() and not q.is_symlink() and stat.S_IMODE(q.stat().st_mode)==(0o700 if q.is_dir() else 0o600)
a=entries(raw); assert H(a['MANIFEST.json'])=='3fe55adfbf4d074e666c38b1e3721d484e38f7caab699af9e128fdf33c6bf76f'; m=json.loads(a['MANIFEST.json']);manifest(a,m['files'],'MANIFEST.json'); p=json.loads(a['PROFILES.json']); assert m['version']==p['version']=='DF-COMB-023-A/2-R2' and p['default']=='stdlib-core' and set(p['profiles'])=={'stdlib-core',sel}; prof=p['profiles'][sel];assert prof['package_version']=='DF-COMB-022-B/1' and prof['bridge_version']=='DF-COMB-022-B-BRIDGE/1'
o='optional/mcp-diagnostic-2.15.1/'; br=a[o+'DF-COMB-022-B-candidate.zip']; cl=a[o+'DF-COMB-022-B-official-wheel-closure.zip']; lock=a[o+'deps.lock']; assert H(br)==prof['artifact_sha256']=='f2d04e86c723afdbedd293edd6bc547d4369a635480f4c5ee9669e87aeda52af';assert H(cl)==prof['closure_sha256']=='c5da57e1a6ee0a985c9b2cb6eeef966f90f7f2363991641c725cc63d17f9de9b';assert H(lock)==prof['dependency_lock_sha256']=='548626e791de134afe8a689bd894aab9659469288414d7e5ac0d7b20eee1b205';assert len(lock.decode().splitlines())==28
b=entries(br);manifest(b,json.loads(b['manifest.json']),'manifest.json'); bridge=b['DF-COMB-022-B-bridge.zip'];assert H(bridge)==prof['bridge_sha256']=='3fd8681fffbe0514b6aa3ddacbe513e900a62eb78063498e6a84d9cf21fa5168';bd=entries(bridge);manifest(bd,json.loads(bd['manifest.json']),'manifest.json');assert len(bd)==159
c=entries(cl);wm=json.loads(c['manifest.json']);assert len(wm)==29 and set(c)=={'manifest.json','all.lock','NOTICE.txt'}|{'wheels/'+e['wheel'] for e in wm};assert all(len(c['wheels/'+e['wheel']])==e['size'] and H(c['wheels/'+e['wheel']])==e['sha256'] for e in wm);assert [k for k in c if 'pyjwt-' in k.lower()]==['wheels/pyjwt-2.15.1-py3-none-any.whl']
dump(a,w/'candidate'); dump(b,w/'diagnostic');dump(c,w/'closure')
print('EXACT selected R2, B, closure, bridge and locked input; private paths ready')
PYCODE
O="$W/candidate/optional/mcp-diagnostic-2.15.1"
"$UV" venv --offline --no-config --python "$PY" --no-python-downloads "$W/venv" >"$W/venv.stdout" 2>"$W/venv.stderr"
VP="$W/venv/bin/python"
"$UV" --offline --no-config pip sync --python "$VP" --no-index --no-cache --find-links "$W/closure/wheels" --require-hashes --only-binary :all: "$O/deps.lock" >"$W/sync.stdout" 2>"$W/sync.stderr"
"$UV" --offline --no-config pip check --python "$VP" --no-python-downloads >"$W/check.stdout" 2>"$W/check.stderr"
"$VP" -I -B - "$O/deps.lock" "$W/venv" <<'PYCODE' >"$W/versions.stdout" 2>"$W/versions.stderr"
import importlib.metadata as m,sys,re,pathlib
norm=lambda s:re.sub(r'[-_.]+','-',s).lower()
expected={}
for line in pathlib.Path(sys.argv[1]).read_text().splitlines():
 spec=line.split()[0];name,ver=spec.split('==');expected[norm(name.split('[')[0])]=ver
actual={norm(d.metadata['Name']):d.version for d in m.distributions()}
assert sys.version_info[:3]==(3,12,16) and pathlib.Path(sys.prefix)==pathlib.Path(sys.argv[2]) and sys.prefix!=sys.base_prefix
assert len(expected)==len(actual)==28 and len(list(m.distributions()))==28 and actual==expected and actual['pyjwt']=='2.15.1' and 'mcp' not in actual
for name in sorted(actual):print(name+'=='+actual[name])
print('READINESS_PASS: exact 28 hash-locked distributions, PyJWT 2.15.1, no external MCP')
PYCODE
```

Use the same preflight in separate fresh scratch for wrong profile or wrong external PIN; must fail before extracting any candidate/closure/venv. Preserve failure logs; never reuse partial install, retry automatically, fetch network dependencies, change permissions, use --system, --seed, all.lock, old versions, or invoke legacy diagnostic. Actual runtime readiness is limited to this exact package and host; no C19/C02/production/auth/security/cross-host/G2 or release qualification. Existing verified ordinary core fallback retains its original scope and remains separate.