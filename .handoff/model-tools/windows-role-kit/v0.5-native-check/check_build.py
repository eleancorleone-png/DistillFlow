from pathlib import Path
import re, struct, subprocess, xml.etree.ElementTree as ET
r=Path(__file__).parent
p=r/'DistillFlow-Dev-Check-v0.5.exe'
exe=p.read_bytes()
o=struct.unpack_from('<I',exe,0x3c)[0]
assert exe.startswith(b'MZ') and exe[o:o+4]==b'PE\0\0' and struct.unpack_from('<H',exe,o+4)[0]==0x8664
print('PASS Windows x86-64 PE')
manifest=ET.parse(r/'DevCheck.manifest')
assert [n.attrib for n in manifest.iter() if n.tag.endswith('requestedExecutionLevel')]==[{'level':'asInvoker','uiAccess':'false'}]
assert b'level="asInvoker"' in exe
print('PASS asInvoker manifest with no UIAccess')
imports=subprocess.check_output(['objdump','-p',str(p)],text=True)
for symbol in ('CreateProcessWithLogonW','ResumeThread','WaitForSingleObject','GetExitCodeProcess','OpenProcessToken','NetUserGetInfo'):
    assert symbol in imports
assert not any(x in imports for x in ('NetUserAdd','NetUserSetInfo','NetUserDel','CreateService','WinHttp','InternetOpen','RegSetValue','WinExec','CreateProcessAsUser'))
print('PASS fixed alternate local credentials, no account mutation/service/network APIs')
s=(r/'DevCheck.c').read_text()
assert 'CreateProcessWithLogonW(name,L".",pass,0,p->worker,cmd,CREATE_SUSPENDED|CREATE_NO_WINDOW' in s
assert s.index('SecureZeroMemory(pass,sizeof(pass));\n    if(!started)') > s.index('CreateProcessWithLogonW(')
assert 'LOGON_NETCREDENTIALS_ONLY' not in s
print('PASS fixed worker, local account and SecureZeroMemory after credential use')
assert 'CopyFileW(p->self,p->worker,TRUE)' in s and 'OWNER_STAGE_NOT_COMPLETED' in s and 'WORKER_BYTES_CHANGED' in s
assert 'ShellExecuteExW(&q)' in s and 'q.lpFile=p->self;q.lpParameters=L"--stage-dev-check"' in s
print('PASS one-time owner copy only to exact versioned worker, refusal of mismatch')
assert 'OpenProcessToken(pi.hProcess,TOKEN_QUERY' in s and 'verify_token(t,p->sid)' in s
assert 'ResumeThread(pi.hThread)!=1' in s and 'HOLD_CHILD_MAY_BE_ACTIVE_DO_NOT_RETRY' in s
assert 'code!=expected' in s and 'FILE_FLAG_DELETE_ON_CLOSE' in s
print('PASS primary Dev token check, finite wait, exact exit sentinel and isolated temporary probe')
assert len(re.findall(r'\bCreateProcessWithLogonW\(',s))==1
print('PASS one launch call site and no retry loop')
print('INFO cross-build/static only: no native account logon or launch executed')
