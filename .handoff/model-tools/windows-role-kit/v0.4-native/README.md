# DistillFlow native Dev installer (candidate)

This is a narrowly scoped Win32 replacement for the PowerShell-dependent Dev
bootstrap on the original Windows host. It does not run PowerShell, change any
execution policy, install a service, accept arbitrary commands, or configure
Q01, Q04, R51 or OD02. It requires normal owner approval through the Windows UAC
manifest and one visible local confirmation. Use only where your application
control policies approve this exact reviewed build. **The candidate is unsigned.
Do not override SmartScreen, Defender, or enterprise application control if they
block it.**

What it does, after confirmation:

1. Stops if the exact account or dedicated Program Files directory is already
   present, or the target is unverifiable. It never repairs an old install.
2. Creates a dedicated local standard user, initially disabled, with only the
   built-in Users group; creates the single project root with separate protected
   runtime and dev-writable workspace using explicit Windows ACLs.
3. Verifies the pinned identity, enables just the new user and uses a local
   credential to obtain a standard Windows token. Password input is hidden;
   only this process handles it and clears its buffers.
4. Checks exact SID, primary and non-elevated token, medium integrity, no
   Administrators SID or sensitive privilege. With that same token it tests
   read-only Runtime and one temporary Workspace file, then removes the probe
   by closing the handle. It does not launch arbitrary code or create a Dev
   session for Dot.

Only after the last check prints `DEV_NATIVE_SETUP_AND_ACCESS_CHECK_PASS`.
A failure can leave a new account disabled or enabled and a partially created
root. Nothing is destroyed or rolled back without separate review; do not rerun
blindly. It does not implement the PowerShell worker, Dev sign-in, Q01/Q04 role
services, or W07 acceptance.

Build for x64 Windows from Linux using the pinned Zig release:

```sh
zig rc DevSetup.rc DevSetup.res
zig cc -target x86_64-windows-gnu -municode -std=c11 -Wall -Wextra -Werror -Os -s \
  DevSetup.c DevSetup.res -o DistillFlow-Dev-Setup.exe -lnetapi32 -ladvapi32 -lshell32
python3 check_build.py
```

Sources: [NetUserAdd](https://learn.microsoft.com/en-us/windows/win32/api/lmaccess/nf-lmaccess-netuseradd),
[Group membership](https://learn.microsoft.com/en-us/windows/win32/api/lmaccess/nf-lmaccess-netlocalgroupaddmembers),
and [Windows application manifests](https://learn.microsoft.com/en-us/windows/win32/sbscs/application-manifests).
