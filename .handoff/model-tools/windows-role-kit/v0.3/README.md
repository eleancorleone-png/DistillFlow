# DistillFlow Windows Role Kit v0.3

This is a local installer and low-privilege development/test kit, not an agent
administrator, remote-control service, or Q01/Q04 qualification receipt.

## Double-click setup (Dev only)

Extract the entire trusted ZIP into a folder you control, then double-click
`START-DEV.cmd`. Select 1 for a fresh install plus self-check, or 2 to check
an already staged Dev install. Cancel leaves identity/permissions unchanged.
Option 1 uses the native Windows administrator confirmation when needed,
shows the fixed plan and requires the exact local approval phrase. Enter the
new Dev password once; the initial WorkspaceCheck uses a protected copy in
memory and runs as DFDevRunner, never elevated. Option 2 never creates users.
Only send the final status line, not credentials or raw logs. If an older Dev
install is present or execution policy blocks the wizard, stop and report;
do not overwrite files, re-create users, or weaken policy.

Q01 and Q04 remain separately selected manual lanes, and R51 is not supported
by the wizard. The wizard is not a generic admin runner.

## Commands

- Use 64-bit Windows PowerShell 5.1 under the host's existing policy. Do not
  turn off UAC, relax application control, change execution policy or paste
  passwords into chat.
- In a local elevated Windows PowerShell, run `.\Initialize-DistillFlowRole.ps1 -Mode Install`. It defaults to Dev, displays the exact changes, and asks for `INSTALL DEV` once. Anything else cancels before account creation. Then enter the new account password locally. For a no-change preview use `-Mode Plan`; Q01 and Q04 require explicit `-Lane` values and match their own confirmation phrases. The installer creates fresh standard
  accounts and fresh protected directories only. A preexisting account or
  directory is not adopted or rewritten; investigate partial installation
  before touching it. An interruption can leave newly created accounts disabled or enabled; never retry blindly. A missing or incomplete marker is not success. Q01, Q04, and Dev have separate roots; R51 is not a lane.
- Use `.\Initialize-DistillFlowRole.ps1 -Mode Inspect -Lane Dev` in the owner console to check that the installed identities and dedicated
  ACLs match the plan. Also have the protected operator independently verify
  effective access with real tokens before any Q01/Q04 trial. An ACL inventory
  or a denial caused by an unrelated agent sandbox is not a qualification.
- Keep the downloaded kit files together. A fresh Dev install stages the pinned
  worker in the protected `Program Files\DistillFlow-Dev\Runtime`, before the
  new account is enabled. It does not start it. If an older Dev installation
  already exists, do not rerun setup or overwrite the worker: review and
  explicitly stage the versioned worker under owner control.
- From the original desktop, open an ordinary, **non-elevated** Windows PowerShell.
  No account switching is required:

  ```powershell
  .\Start-DistillFlowDevChecks.ps1
  .\Start-DistillFlowDevChecks.ps1 -Check PythonUnit -PythonSha256 <approved-sha256>
  ```

  The default only checks workspace write/read access; PythonUnit is opt-in
  and requires an owner-staged trusted Python runtime. Enter only the local
  `DFDevRunner` password, once for the launch. It stays in process memory, not
  in arguments, logs, files, environment variables, or chat. The protected child
  validates its exact account SID, medium integrity, no impersonation and no
  elevated/sensitive token before work. If alternate logon fails or a child
  runs long, keep the local logs and stop; there is no unattended retry.
  The tests run repository code with Dev rights, not in an untrusted-code sandbox.
  The installer does not connect the agent to this identity or install Python. The same lane flag can select Q01 or Q04 explicitly; deploy them only after reviewing existing setups and specific trial authority.
  An owner-approved session under that identity is still required; an existing
  agent connection does not gain the account's rights automatically.
  `PythonUnit` executes repository tests as that account, not as administrator.
  It is **not** hostile-code isolation or a network sandbox. For untrusted code,
  use a separately approved isolation environment; do not put secrets there.

## Boundaries

- Standard developer identity cannot substitute for Q01 issuer/custodian or
  Q04 protected roles. Dot and candidate must not hold the role private keys
  or be able to issue trusted grants or alter protected originals. Install
  deliberately does not build the missing Q01 authority/observer transports
  or capture Q04 originals. Keep protected-runtime inputs under real OS controls.
- No service, scheduled elevation, WinRM, SSH server, custom remote command
  executor, broad task delegation, auto-dispatch, or credential export.
- No use of R51, OD02, NC05, production, or historical attempts.

## References

- [Windows LocalAccounts / New-LocalUser](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.localaccounts/new-localuser?view=powershell-5.1)
- [CreateDirectory with DirectorySecurity](https://learn.microsoft.com/en-us/dotnet/api/system.io.directory.createdirectory?view=netframework-4.8.1)
- [Windows file security and access rights](https://learn.microsoft.com/en-us/windows/win32/fileio/file-security-and-access-rights)
- [PowerShell language modes](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_language_modes)
- [DistillFlow prior provisioning and readback assets](https://github.com/eleancorleone-png/DistillFlow/tree/d6edb0fefc7cd2e3c3b60b47a44022c7c3b46f08/.handoff/checkpoints/DF6-W07-RUNNER-PROVISION-001)

## Tested and still pending

Run `Test-RoleKit.ps1` to check syntax, the fixed role matrix and argument
rejection before Windows operations. The archived run is on Linux with
PowerShell 7.4.13, not a Windows 5.1 deployment test. No auto-elevation or background administrator service.

For first native verification, start with **Dev only** in an owner-approved
test host or Windows Sandbox that provides LocalAccounts. Verify Plan and
Install -WhatIf before creating anything; then test Install from an
elevated console, Inspect, duplicate installer rejected, and WorkspaceCheck
plus the approved PythonUnit suite under DFDevRunner. Owner sets up or chooses
the separate standard session. An unsupported Windows Sandbox is not a substitute
for an original-host qualification. Verify inability to write Runtime and other
roles' roots with real (not inherited Codex sandbox) role tokens, before using
the kit for a private project. Do not run either Q01 or Q04 trial just to validate
the installer.

The launcher follows the [historical alternate-credential start and successful
ordinary token replay](https://github.com/eleancorleone-png/DistillFlow/blob/c3bde7e56244ac705e833169186b2d200252f00f/.handoff/checkpoints/DF6-W07-Q03-FILE-TOKEN-GATE-R2/ordinary-native-run-receipt.json)
and the [Microsoft Start-Process credential parameters](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/start-process?view=powershell-5.1).
The v0.2.1 launcher itself has not been run on Windows. Validate on Dev alone,
without any credential reset if logon is refused. Credentials are prompted
again for a later launch unless the Dev user already has its own session.
