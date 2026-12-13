# Q03 FILE separate-process observer, prepared bounded fixture

Build and run only with a known authorized Windows hosted standard runner with MSVC x64:
`python -I -B -S run.py`. No original Windows, ETW, kernel capture, account
creation, privilege changes, service, or authorization. No external data or files
are accepted.

The parent creates two known byte-identical 11-byte files under its fresh
temporary directory. It anchors one by volume+128-bit FileId, obtains a distinct
read-only open and checks denied write only on its own fixture. A separate
process (same account) gets exactly one inherited read-only handle through an
explicit kernel handle whitelist, checks pinned identity and exact known
content+SHA256+TRUE/zero EOF, and exits. Parent confirms the same open's shared
cursor advanced. A byte-identical different FileId is refused. Case count is
five assertion groups, not five original runs.

The separate, non-dispatching helper only observes an already-held read-only
Windows disk handle and expects an externally authenticated, ordinary
non-administrator registered SID. It fail-closes on missing SID or changed
primary token, and opens no pathname. Authentic registration, role provisioning,
same-attempt/host epoch and source-lock binding, ancestor rights, true custody,
and trustworthy current state are outer prerequisites NOT provided or
represented by the fixture. There is no input path into this helper from the
fixture runner; even success is local readback only, never authorization.

No logical inference that OpenTraceW's path-based consumer uses the held
object, or that separate processes on the same runner account are independent
trust principals. Does not exercise ETW enumeration, STOP, header decoding
or positive loss. Qualification and original acceptance remain HOLD.

Original implementation lineage:
[Q03 FILE across STOP R2](https://github.com/eleancorleone-png/DistillFlow/blob/081b37b0db983b806d2660d10b3c2a75a72716d5/personal/w07-cloud-q01-q04-r1/q03-file-across-stop-cloud-r2/probe.cpp).
[Windows handle inheritance](https://learn.microsoft.com/windows/win32/procthread/inheritance)
and [CreateProcessW](https://learn.microsoft.com/windows/win32/api/processthreadsapi/nf-processthreadsapi-createprocessw).
