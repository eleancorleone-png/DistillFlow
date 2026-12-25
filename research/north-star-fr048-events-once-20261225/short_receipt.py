import hashlib,json,pathlib
root=pathlib.Path(__file__).resolve().parent
r=json.loads((root/'chain-receipt.json').read_bytes())
artifact=(root/'owner-research-navigation.json').read_bytes()
assert hashlib.sha256(artifact).hexdigest()==r['artifact_sha256']
assert r['status']=='PASS_ACTUAL_SCOPED_FR_M11_EXIT_TO_SIGNED_LOCAL_SDK_EFFECT'
a=json.loads(artifact)
assert len(a['references'])==9 and a['real_data'] is False and a['acceptance']['M11_formal']=='HOLD'
# Bounded machine output includes useful actual structured navigation and scope.
summary={'receipt':r,'navigation':a}
out=json.dumps(summary,ensure_ascii=False,separators=(',',':'))
assert len(out.encode())<16000
print(out)
