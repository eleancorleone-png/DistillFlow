"""Static restrictions and PE resource verification (not a host ACL test)."""
import struct,subprocess
from pathlib import Path
s=Path('repair.c').read_text()
f=Path('DistillFlow-R51-Directory-Repair.exe')
b=f.read_bytes(); i=struct.unpack_from('<I',b,0x3c)[0]
im=subprocess.check_output(['objdump','-p',str(f)],text=True).lower()
conditions=[
 b[i:i+6]==b'PE\0\0\x64\x86' and b'requireAdministrator' in b and b'uiAccess="false"' in b,
 'dir?MAXIMUM_ALLOWED:GENERIC_READ' in s and 'NO_INHERITANCE' in s and '#define DIR_READ (FILE_READ_ATTRIBUTES|SYNCHRONIZE)' in s,
 s.count('SetSecurityInfo(o[i].h,SE_FILE_OBJECT,DACL_SECURITY_INFORMATION')==1 and 'for(int i=0;i<2;i++){\n        if(!actual_acl' in s,
 'expected_acl(o[i].orig,observer,i==1)' in s and 'AceCount+1' in s and 'memcmp(a,b,a->AceSize)' in s,
 'listener(asciileaf)' in s and all(x in s for x in ['held_hash(o[2].h,b,offpin)','held_hash(o[3].h,b,listenpin)']),
 s.index('wcscmp(confirmation,L"YES")')<s.index('SetSecurityInfo(o[i].h,SE_FILE_OBJECT,DACL_SECURITY_INFORMATION'),
 all(x not in im for x in ['netuseradd','netusersetinfo','logonuser','setnamedsecurityinfo','findfirstfile','findnextfile','wininet','winhttp','ws2_32','createprocess','shellexecute','writefile']),
 'REVIEWER_DISABLED_NO_DISPATCH' in s,
]
for i,cond in enumerate(conditions,1): print(('PASS' if cond else 'FAIL'),i)
assert all(conditions)
