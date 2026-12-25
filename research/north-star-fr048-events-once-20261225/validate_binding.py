"""Preflight exact base checkout, public source pins, and task-specific files."""
import hashlib, pathlib, subprocess
ROOT=pathlib.Path(__file__).resolve().parent
BASE='090674696e9fcf47f8613bd82bee1d286bab575d'
PATHS={
 'research/financial-lab/DF-FR-037-evidence-1.part':'676b242b639a2dad739f118a51986ec3d1605a00',
 'research/financial-lab/DF-FR-037-evidence-2.part':'cdf51c3fc05cce8d81e5cd09b4527d4ce3b579c2',
 'research/financial-lab/DF-FR-037-receipt.json':'c1b3749a13476213b684e76aca6f81b5c037fc74',
 'research/financial-lab/DF-FR-040-receipt.json':'ee9f76d1d9bfac533553093d7af2c546a0c62e6c',
 'research/financial-lab/DF-FR-041-receipt.json':'12c4e3e1752e407253c2b64199490f57ef10cbad',
 'research/financial-lab/DF-FR-042-receipt.json':'74da61bef1201d642d95e45dac75c89b2b88d8ed',
 'research/financial-lab/DF-FR-043-receipt.json':'da9c4fec20c894fcab31b58686c50be70b5608cb',
 'research/financial-lab/DF-FR-044-receipt.json':'e7697d915bbaa3f2701ac75003f0bd783695add8',
 'research/financial-lab/DF-FR-045-receipt.json':'9547ef0aab8429e785f0fc1ed2dde098b5eaf24f',
 'research/financial-lab/DF-FR-046-receipt.json':'6ad09a187a1bd403dc9ced2ad8088229e70d9046',
 'research/financial-lab/DF-FR-047-receipt.json':'c52df26fa9d1a32d30ae23f2140e380b87d78339'
}
RUN_DIR='research/north-star-fr048-events-once-20261225/'
RUN_FILES={
 'package.json','package-lock.json','signer/LICENSE',
 'signer/standardwebhooks/__init__.py','signer/standardwebhooks/webhooks.py',
 'project-extension-v2.py','produce_and_sign.py','receive_and_index.mjs',
 'validate_binding.py','short_receipt.py','locked-inputs.sha256',
}
WORKFLOW='.github/workflows/north-star-fr048-events-once-20261225.yml'
def raw_git(*args):
 return subprocess.run(['git',*args], cwd=ROOT,capture_output=True,check=True,timeout=10).stdout
def git(*args):return raw_git(*args).strip().decode()
def tree(ref):
 entries={}
 for rec in raw_git('ls-tree','--full-tree','-r','-z',ref).split(b'\0'):
  if not rec:continue
  meta,path=rec.split(b'\t',1)
  mode,kind,oid=meta.decode().split()
  path=path.decode('utf8')
  assert path not in entries,'DUPLICATE_TREE_PATH'
  assert mode=='100644' and kind=='blob','NOT_REGULAR_BLOB'
  entries[path]=oid
 return entries
assert len(git('rev-list','--parents','-n','1','HEAD').split())==2,'HEAD_ONE_PARENT'
assert len(git('rev-list','--parents','-n','1','HEAD^').split())==2,'PARENT_ONE_PARENT'
assert git('rev-parse','HEAD^^')==BASE,'BASE_COMMIT'
parent=tree('HEAD^')
head=tree('HEAD')
expected_staging=set(PATHS)|{RUN_DIR+p for p in RUN_FILES}
assert set(parent)==expected_staging,'STAGING_EXACT_TREE_NO_WORKFLOWS'
assert set(head)==expected_staging|{WORKFLOW},'HEAD_EXACT_TREE_ONE_WORKFLOW'
assert all(head[k]==v for k,v in parent.items()),'ONLY_WORKFLOW_ADDED'
for path,oid in PATHS.items():
 assert git('rev-parse',BASE+':'+path)==oid,'FIXED_BASE_BLOB'
 assert parent[path]==head[path]==oid,'STAGING_HEAD_BLOB'
 assert git('cat-file','-t',oid)=='blob','SOURCE_BLOB'
assert not (ROOT/'workload').exists() and not (ROOT/'terminal.json').exists() and not (ROOT/'effect.sqlite').exists(),'CLEAN_RUN'
print('PASS_ISOLATED_STAGING_THEN_ONE_WORKFLOW_WITH_11_FIXED_PUBLIC_BLOBS')
