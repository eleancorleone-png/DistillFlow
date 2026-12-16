# Native Dev check launcher v0.5 (candidate)

On a Windows system where the reviewed application is normally allowed, extract
the whole ZIP and double-click `DistillFlow-Dev-Check-v0.5.exe`. It reuses the
existing `DFDevRunner` created by the native v0.4 installer. **Do not create or
reset the account again.** The first run may ask the owner to approve one native
UAC request to copy this exact fixed worker into the existing read-only Dev
Runtime. The staging dialog creates no account, service or task, does not
loosen directory permissions, never replaces an existing file, and does not
remove Windows download markings. Later runs use the matching protected file
without re-staging. If the protected worker is unreadable to the launching
desktop, fail closed instead of changing access rights.

After staging, enter the **local Dev account password** in the console, not in
chat or in a file. The launcher uses standard Windows alternate credentials
for the one fixed child, not a new desktop logon or NETCREDENTIALS_ONLY. It
checks the actual process token before letting the child run; the child
checks it again, then tests that Runtime cannot be modified and a temporary
file in Workspace can be written, verified and removed. No user-defined
command, project script, model, service, network or scheduled action runs.
Waiting for a matching exit code is mandatory. Timeouts/failures are HOLD
without automatic retry. If a newly staged file remains after a failure, do
not delete or overwrite it blindly.

Success line: `DEV_NATIVE_CROSS_ACCOUNT_CHECK_PASS`. Report only this status
or the error text, not a password. This is one fixed smoke test, not a
persistent Dot session, PythonUnit execution, independent Q01/Q04 evidence,
or W07 acceptance. R51 and OD02 remain untouched.

**This candidate is unsigned and not yet run on Windows.** If Windows
application control blocks it, stop rather than using "Run anyway", changing
policy, or removing protection. Standard account policies or an untrusted
workspace can also keep the check from starting.

## Build and verification
```sh
zig rc DevCheck.rc DevCheck.res
zig cc -target x86_64-windows-gnu -municode -std=c11 -Wall -Wextra -Werror -Os -s \
    DevCheck.c DevCheck.res -o DistillFlow-Dev-Check-v0.5.exe -lnetapi32 -ladvapi32 -lshell32 -luser32
python3 check_build.py
```

- [Original standard-account run](https://github.com/eleancorleone-png/DistillFlow/blob/c3bde7e56244ac705e833169186b2d200252f00f/.handoff/checkpoints/DF6-W07-Q03-FILE-TOKEN-GATE-R2/ordinary-native-run-receipt.json)
- [Native v0.4 original-host receipt](https://github.com/eleancorleone-png/DistillFlow/blob/07a5a1c08a3b70bb153e911faf35a67ad83b6e67/.handoff/model-tools/windows-role-kit/v0.4-native/original-windows-first-run-receipt.json)
- [Microsoft CreateProcessWithLogonW](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-createprocesswithlogonw)
- [Microsoft WaitForSingleObject](https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-waitforsingleobject)
