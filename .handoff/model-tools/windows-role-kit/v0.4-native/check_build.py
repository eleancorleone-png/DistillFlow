from pathlib import Path
import re
import struct
import subprocess
import xml.etree.ElementTree as ET

root=Path(__file__).parent
exe=(root/'DistillFlow-Dev-Setup.exe').read_bytes()
assert exe.startswith(b'MZ'), 'not a Windows executable'
off=struct.unpack_from('<I',exe,0x3c)[0]
assert exe[off:off+4]==b'PE\x00\x00' and struct.unpack_from('<H',exe,off+4)[0]==0x8664
assert struct.unpack_from('<H',exe,off+24)[0]==0x20b
print('PASS: native Windows amd64 PE32+')
tree=ET.parse(root/'DevSetup.manifest')
uac=[n.attrib for n in tree.iter() if n.tag.endswith('requestedExecutionLevel')]
assert uac==[{'level':'requireAdministrator','uiAccess':'false'}]
assert b'level="requireAdministrator"' in exe and b'uiAccess="false"' in exe
print('PASS: owner UAC manifest embedded, UIAccess disabled')
pe=subprocess.check_output(['objdump','-p',str(root/'DistillFlow-Dev-Setup.exe')],text=True)
assert all(x in pe for x in ('NetUserAdd','NetLocalGroupAddMembers','LogonUserW','GetTokenInformation','ImpersonateLoggedOnUser','RevertToSelf'))
print('PASS: expected native local-account and token API imports')
assert not any(x in pe for x in ('CreateProcess','ShellExecute','WinHttp','InternetOpen','RegSetValue','CreateService','WNet','WinExec'))
print('PASS: no imported shell/process, network, registry-write or service creation entry point')
source=(root/'DevSetup.c').read_text()
assert 'UF_ACCOUNTDISABLE' in source and 'only_standard_group(sb)' in source and 'LG_INCLUDE_INDIRECT' in source
assert 'EXISTING_OR_UNVERIFIED_DO_NOT_OVERWRITE' in source
assert 'O:BAD:P' in source and 'SECURITY_MANDATORY_MEDIUM_RID' in source and 'FILE_FLAG_DELETE_ON_CLOSE' in source
print('PASS: source guards standard membership, existing objects, protected ACL and scoped probe')
assert not re.search(r'\b(NetUserDel|NetLocalGroupDelMembers|system|popen)\s*\(',source)
print('PASS: no delete-accounts or arbitrary command path in source')
print('INFO: static artifact checks only; no Windows credentials, account, ACL or UAC execution tested')
