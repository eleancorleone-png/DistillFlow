"""Static scope and PE checks; does not execute on Windows."""
import pathlib, re, struct, subprocess, unittest
root=pathlib.Path(__file__).resolve().parent
src=(root/'RoleSetup.c').read_text()
manifest=(root/'RoleSetup.manifest').read_text()
exe=root/'DistillFlow-W07-Role-Setup.exe'
class Scope(unittest.TestCase):
    def test_fixed_roles(self):
        self.assertEqual(re.findall(r'\.account=L"([^"]+)"',src),['DFQ01Authority','DFQ01Observer','DFR55Observer'])
        self.assertEqual(set(re.findall(r'\.domain=L"([^"]+)"',src)),{'DistillFlow-Q01','DistillFlow-R55'})
        for forbidden in ('DFDevRunner','DFR51Observer','W07Runner'):
            self.assertNotIn(forbidden,src)
    def test_no_launch_or_open_listener(self):
        for forbidden in ('CreateProcess','ShellExecute','WinExec','CreateService','WinHttp','WSAStartup','SystemParametersInfo','NetUserDel','RegSetValue','SetNamedSecurityInfo','schtasks'):
            self.assertNotIn(forbidden,src)
    def test_no_caller_parameters_and_elevation_visible(self):
        self.assertIn('argc!=1',src)
        self.assertIn('GetConsoleMode(GetStdHandle(STD_INPUT_HANDLE)',src)
        self.assertIn('requireAdministrator',manifest)
        self.assertIn('uiAccess="false"',manifest)
    def test_failure_and_existing_objects(self):
        self.assertIn('NERR_UserNotFound||!path_absent(r->root)',src)
        self.assertIn('UF_NORMAL_ACCOUNT|UF_ACCOUNTDISABLE',src)
        self.assertIn('disable_fresh(&roles[i])',src)
        self.assertIn('verify_same_sid(r->sid)',src)
    def test_bounded_token_and_acl_probes(self):
        for required in ('TokenPrimary','SECURITY_MANDATORY_MEDIUM_RID','WinBuiltinAdministratorsSid','WRITE_DAC','WRITE_OWNER','FILE_DELETE_CHILD','FILE_FLAG_DELETE_ON_CLOSE','CROSS_ROLE_ACCESS_OR_UNVERIFIED','Q04_AUTHORITY_CROSS_ROLE_ACCESS','ANCESTOR_WRITE_OR_UNVERIFIED'):
            self.assertIn(required,src)
        self.assertIn('0x1200a9',src)
    def test_passwords_not_mirrored(self):
        self.assertIn('~ENABLE_ECHO_INPUT',src)
        self.assertIn('SecureZeroMemory(roles[i].pass',src)
        self.assertIn('PASSWORDS_MUST_BE_DISTINCT',src)
    def test_status_not_dispatch(self):
        self.assertIn('W07_ROLE_BOOTSTRAP_PASS_NO_DISPATCH',src)
    def test_exe_format_and_embedded_manifest(self):
        blob=exe.read_bytes()
        self.assertEqual(blob[:2],b'MZ')
        off=struct.unpack_from('<I',blob,0x3c)[0]
        self.assertEqual(blob[off:off+4],b'PE\x00\x00')
        self.assertEqual(struct.unpack_from('<H',blob,off+4)[0],0x8664)
        self.assertIn(b'requireAdministrator',blob)
        self.assertIn(b'uiAccess="false"',blob)
        info=subprocess.check_output(['objdump','-p',str(exe)],text=True)
        for name in ('NetUserAdd','NetUserGetInfo','NetUserSetInfo','LogonUserW'):
            self.assertIn(name,info)
        for name in ('ShellExecute','CreateProcess','CreateService','WinHttp','NetUserDel'):
            self.assertNotIn(name,info)
if __name__=='__main__':unittest.main(verbosity=2)
