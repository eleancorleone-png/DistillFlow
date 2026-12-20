# 134 native Windows isolation: launch gate and bounded probe design

Candidate includes a guarded executable controller and a scoped first-run workflow, but remains HOLD_NO_VERIFIED_WORKER_BASELINE. No ref change, runner change, compilation, or runtime result. The 80f7169 Codex host entry point remains on HOLD. This review does not reopen 131 or 133 and does not affect 132.

## Reuse and non-reuse

- 120.ps1 at 30a7490: reuse private directory DACL shape, finite waits, and cleanup ordering. Do not reuse WMI-backed profile discovery, checkout ACL modification, or general redirected ProcessStartInfo as isolation controls.
- 129 at 30a7490: reuse ordinary fresh identity and private staging design, not SDK access or synthetic host transport. No installed product is needed for this probe.
- 131 and 133 establish occurrence-capture bounds, not AppContainer, network, or token evidence. Do not run their files.

## Entry condition

Prefer an existing worker with bounded ordinary-user file access, verified job nesting and a network-off boundary not administered by the probe. No such fixed worker receipt found on this lane. If separately approved on exact Windows Runner, use same-host loopback as the sole proof target. Do not claim effective external egress isolation or enable actual Codex from a solely same-host test, even if binding to a non-loopback NIC address. Decline any need for reusable ACL expansion, KVM/Hyper-V, broker, external endpoint or global networking changes.

## Native probe, smallest allowed execution

- The controller runs with authorized ordinary identity in a unique private temp root; fixed, reviewed probe binary and no product execution, auth/session reuse, DNS, dynamic modules, paths to external programs, COM/WMI, or arbitrary commands. The only child is the same fixed binary with a single closed mode flag. Pre-create the one private DACL allowing this specific fresh AppContainer SID only the access required by the exact binary and directory; system/runtime dependency failure is HOLD, never broaden shared ACLs.
- Use CreateAppContainerProfile with a never-reused random identity; its actual SID is the reference. Read-only NetworkIsolationGetAppContainerConfig; no configuration override, refuse if the fresh SID is exempt or the result is unknown. SECURITY_CAPABILITIES has an empty capability list. Use STARTUPINFOEX with documented process attributes, no unexpected handles, environment block constructed from approved keys and fixed numeric endpoint (exclude model/API/proxy/secrets). No inherited process/token/job/socket/registry handles. Only named-as-STDIN/STDOUT/STDERR anonymous pipe ends are on each explicit HANDLE_LIST; close controller's duplicate writer immediately and success requires EOF.
- Create the primary process suspended; own a non-inheritable job handle, no BREAKAWAY_OK or SILENT_BREAKAWAY_OK, KILL_ON_JOB_CLOSE, active process limit two. Assign primary to the job and independently verify retained handle identity, token and job membership before ResumeThread. Never allow breakaway in response to nested-job incompatibility. Parent starts exact known child only and both stay alive behind separate finite pipe gates while controller obtains and retains both process handles. Read GetProcessTimes, exact image path, TokenIsAppContainer, TokenAppContainerSid, TokenCapabilities, TokenIntegrityLevel and non-elevated identity for both; check same reference SID, no network caps and no added caps. IsProcessInJob against the exact job handle for both plus QueryInformationJobObject PID list exactly two. No reliance on stdout claims, process names, or job notifications. If child receipt arrives but token readback fails, terminate and report HOLD.
- Runner-supervised inert listening TCP service on 127.0.0.1 only, OS-assigned port, no outbound routing/forwarding. Outside probe, use the same ordinary identity under otherwise equivalent conditions to connect before and after the restricted check; listener actually accepts those two attempts. Inside each retained live process, attempt one connection to exactly that literal address and port. Require explicit Winsock WSAEACCES (10013) in both and listener sees neither attempt. No timeout/refused listener controls; ambient policy/positive mismatch is HOLD. Optional IPv6 requires a separate actually reachable local control and a separately stated result; IPv4 test doesn't imply IPv6. No endpoints outside runner.
- Release the gates, close all intended write endpoints, wait both retained handles and verify clean exit, EOF and independently queried job ActiveProcesses == 0; on unexpected behavior terminate the job, preserve a allowlisted failure code and mark HOLD. Delete random profile, private tree, and endpoints, and verify cleanup. No auto retry. Before reporting remove exact private paths, random SID, and port from public logs; retain only status/control category and fixed build provenance.

## Result semantics

Only after all above observed: PASS_BOUNDED_PARENT_CHILD_LOOPBACK_DENIAL. Reachable, same-host TCP is not an Internet-policy control; child membership does not cover independently brokered processes. A Windows AppContainer often inherits its parent's token, not guaranteed (verify); job completion-port messages aren't guaranteed and job membership excludes WMI-created processes (do not try that route). Broker capability, exact default Windows Runner image policy, effective non-loopback/IPv6 isolation and the complete Codex executable/child chain remain unverified. Actual Codex and real model remain unlaunched.

## Primary platform contracts

- https://learn.microsoft.com/en-us/windows/win32/secauthz/implementing-an-appcontainer
- https://learn.microsoft.com/en-us/windows/win32/secauthz/appcontainer-for-legacy-applications-
- https://learn.microsoft.com/en-us/windows/win32/api/netfw/nf-netfw-networkisolationgetappcontainerconfig
- https://learn.microsoft.com/en-us/windows/desktop/ProcThread/creating-processes
- https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects
- https://learn.microsoft.com/windows/win32/api/jobapi2/nf-jobapi2-queryinformationjobobject

GitHub's hosted Windows runner is administrative; the workflow starts the controller as a temporary ordinary local identity in a dedicated ACL'd staging directory. The account and profile must be deleted with the exact SID/path and no WMI. Independent launch approval is separate; branch pin and attempt one are necessary. Refusing any unknown/dirty state is intended.
