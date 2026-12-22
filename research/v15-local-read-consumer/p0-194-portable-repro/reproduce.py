"""P186 archived synthetic comparison reproduction; no host/provider replay."""
import hashlib, pathlib, subprocess, sys, tempfile
BASE = pathlib.Path(__file__).resolve().parent.parent
A='p0-179-calculation-route/'
B='p0-183-calculation-interface/'
C='p0-185-native-dot-use/'
D='p0-186-proposal-revision/'
ORACLE_PATH='p0-171-prospective-fixture/oracle.py'
PINS={
 A+'solve_selected.py':'cda5fffceab3d6b3fbc77eca6add091f38ec960d5eb67436b114eee89d39f9c4',
 B+'calculate_plan.py':'d216d8f1bd7f184267e0224aa88c516266cc5d25390daf2f009ca7280241451c',
 C+'selected-state.json':'cc94b5144268f45b7330932407c99529a5c44a8713cbb0c23bb90ed2fe5d52c8',
 C+'native-call-receipt.json':'4145da1219c9fc5699eeb36a194c7064c64e800f2e0516ae2bb92e6d17b94091',
 D+'compare_revision.py':'35443bbdc920d5782045fd6ced1f2afa7cf089a8e2b4cd1b0d00da04e4bb73fa',
 D+'test_compare.py':'1d976ecb7bb59b43894ac6c8bd5c7963158721cae948fb1a9d51709d78b9d8d2',
 D+'new-state.json':'ff7ac4a33fefa5e4fd3079e91a4efb9889179aff68dcd260465a4d6504e932de',
 D+'new-receipt.json':'2cbb60eba44582f3f0176663d84e601122d6215066af6c8d23dc57f5927b8277',
 ORACLE_PATH:'94ea8e86ea7c80cb3e99522473e8586e383cf6648cf2eb194ab3fc5299c95913',
}
def run():
    verified={}
    for rel,pin in PINS.items():
        data=(BASE/rel).read_bytes()
        if hashlib.sha256(data).hexdigest()!=pin:raise ValueError('pin mismatch: '+rel)
        verified[rel]=data
    key=D+'test_compare.py'
    old=b"OLD=pathlib.Path('/workspace/shared/df-p185-dot-use')"
    if verified[key].count(old)!=1:raise ValueError('path anchor mismatch')
    with tempfile.TemporaryDirectory(prefix='df-p194-') as tmp:
        root=pathlib.Path(tmp)
        for rel,data in verified.items():
            out=root/(C if rel.startswith(C) else D)/pathlib.Path(rel).name
            out.parent.mkdir(parents=True,exist_ok=True)
            if rel==key:data=data.replace(old,b"OLD=HERE.parent/'p0-185-native-dot-use'")
            out.write_bytes(data)
        p=subprocess.run([sys.executable,'-I','-S','-B',str(root/key)],cwd=root,timeout=30)
        if p.returncode:return 1
    return 0
if __name__=='__main__':
    try:sys.exit(run())
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        print('HOLD_REPRO_PREREQUISITE:',exc,file=sys.stderr);sys.exit(2)
