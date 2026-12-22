"""Deterministic optional kit; reuse P100 fixed timestamp/stored ZIP pattern."""
import hashlib,json,zipfile,sys
from pathlib import Path
from entry import PINS
HERE=Path(__file__).resolve().parent
def h(b):return hashlib.sha256(b).hexdigest()
def build(path):
    entries={n:(HERE/n).read_bytes() for n in (*PINS,'entry.py')}
    if not all(h(entries[n])==p for n,p in PINS.items()):raise ValueError('HOLD_SOURCE')
    manifest=dict(schema='DF-P165-OPTIONAL-SYNTHETIC-KIT/1',scope='LOCAL_SYNTHETIC_CONTINUATION_ONLY',members={n:h(b) for n,b in sorted(entries.items())},entry='entry.py',release=False,private_inputs_included=False)
    entries['SOURCE-PROVENANCE.json']=(json.dumps(manifest,sort_keys=True,separators=(',',':'))+'\n').encode()
    with zipfile.ZipFile(path,'x',compression=zipfile.ZIP_STORED,allowZip64=False) as z:
        for name,b in sorted(entries.items()):
            entry=zipfile.ZipInfo(name,(2020,1,1,0,0,0));entry.create_system=3;entry.external_attr=0o100600<<16;z.writestr(entry,b)
if __name__=='__main__':
    build(Path(sys.argv[1]))
