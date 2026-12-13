# Q04 · Personal durable authority/custody candidate R1

Status: **candidate only; no go, automatic dispatch or host provisioning.** The
workpack and W07 baseline are unchanged. Every operation leaves
dispatch_authorized=false; TERMINAL_EVIDENCE_READBACK describes verified
retention of an evidence object, not a Windows execution or Q04 acceptance.

## What this candidate does

- A fixed single-attempt root; a protected authority process authenticates four
  distinct opaque 256-bit role capabilities (issuer/E/K/W) by exact match. It
  does not trust a caller-supplied SID. Scope binds owner, frozen release,
  host, boot, attempt, registry and expected source bytes. Issuer and observer
  authentication use domain-separated HMACs in the private authority.
- SQLite rollback journal with synchronous EXTRA, a keyed append-only event
  chain, BEGIN IMMEDIATE, and mandatory expected-current-head compare.
  Authorization is checked inside the consumption transaction against role,
  authorization authenticity, expiry and the committed revocation state.
  Durable claim is immediately CLAIMED_UNKNOWN_NO_REPLAY. A later revoke
  cannot retroactively undo the claim. A lost reply never authorizes dispatch.
- Custodian reads the pre-registered original from a fixed path, verifies the
  same held object and stores exact raw bytes in the sealed transactional row.
  Observer API opens the database read-only, independently takes a fresh
  read-only hold of the registered source for that request, compares its
  same-object identity and bytes, and returns an authenticated observation.
  Finalization requires the current head and this exact observation; it does
  not overwrite a prior terminal. Application-role separation is not a
  distinct OS principal or independent trust/storage domain.
- Windows raw handles use FILE_ID_INFO and deny write/delete sharing during
  the held read. SQLite DB holds prevent delete sharing while open on
  Windows, but ACL-protected parent and no other writer are prerequisites,
  not enforced/commissioned by this module. FILE_ID_INFO binds concurrently
  held objects on one host; IDs can be reused after object lifetime ends.
  Linux uses inode/device and has no native Windows sharing claim.

## Reused design and pinned original contracts

Source baseline: 081b37b0db983b806d2660d10b3c2a75a72716d5. R1
commissioning contract (5dc1b39899d493b4d71a96c7b7f8abfa5546d692), the W07
operator Q04 card and good Windows held-W original proof remain unchanged.
Progression inherits no-rearm/unknown design from NC05 and lease-core
(lease_core.py blob bc2325687bf67711222ca92f851aa8d04b2ea8a5) rather than
binding test-lease state into the product. Native port header
nc05_native_fixed_port_r1.h (c265463afc5455ac7700edde6f52cbc4d75265f5)
requires a trusted native read-registration/provider and an at-use effect
fence. This implementation deliberately does not export those C symbols or
fabricate native issuer/IPC handles, and does not prove actual execution.

The authority knows both signing domains. A configured distinct W credential
can call the read-only interface; formal independence, an external immutable
head, key custody, and qualified independent originals are not established
by this file. Same-controller rollback of both private DB and its externally
remembered head is not detectable by this candidate. Missing current head,
stale/replaced object, unknown attempt, timing rollback observed by the
authority, or malformed request stays on HOLD. Keep an authenticated latest
head outside the DB and rejoin only the original attempt. No auto-recovery,
authoritative rollback acceptance, restart-and-replay, or key auto-creation.

## Entrypoints and host card

Build syntax: python -IB -m py_compile on the three Python files.
Run the bounded actual SQLite and process tests with
python -IB test_q04_authority.py -v. The test suite creates a fresh temporary
private work root on each case and never launches a product/Windows candidate.
It tests configured credential role isolation, not Windows account isolation.
Windows-only test exercises OS read/write sharing and same-object FileIdInfo.

Privately deployed bootstrap: python -IB q04_authority.py bootstrap ROOT.
Only an explicitly approved authority provisioning operation may run this,
with ACL-protected ROOT, an already-held registered original.raw, and trusted
trust.json. Bootstrap never reopens or recreates an existing DB. Pin its
returned store_id and genesis head out-of-band before request use.
Protected trust.json contains credentials (four role secrets), key (authority
secret), scope (six reference fields plus source_sha256, source_size, start,
expiry), source_id (trusted held-file identity), and store_id (null during
bootstrap, exact enrolled identity after). Scope clock uses UTC Unix seconds,
inclusive start, exclusive expiry, at most a one-hour window.

Fixed private stdio dispatch: python -IB q04_authority.py request ROOT.
The input object has exact op, role, credential, head, with grant for claim or
observation for finish only. The transport must already be trusted and never
log credential, authority key, whole requests or raw bytes. Do not pass role
credentials in command lines. Allowed operations: issue/revoke (issuer),
claim (E), seal/finish (K), observe (W), status (authenticated participant).
The program does not create a listener or implement native process binding.

Owner next on original Windows, only after separately authorizing:
1. Recover from trusted registration source the exact authority deployment,
   protected root/held source object, current head/boot/attempt and per-role
   native identities. Nothing found is inferred from aliases.
2. Confirm authority's protected filesystem rights, private channels, and
   trusted pinned native dispatcher/observer. Bind scoped role capability at
   that broker; verify exact held primary token, source and revocation-at-use
   while action remains fenced, before executing anything.
3. Obtain fresh native same-attempt K/E/W capture, custody and W-only
   readback originals in private archive. Verify links, fail-closed behavior,
   cleanup and no-replay; never substitute cloud results for this.
4. Verify safe read-only reconciliation and external trusted latest state after
   restart; if missing, HOLD and do not launch. Personal acceptance and
   formal acceptance remain false.

Windows API reference: [FILE_ID_INFO](https://learn.microsoft.com/windows/win32/api/winbase/ns-winbase-file_id_info)
and [GetFileInformationByHandleEx](https://learn.microsoft.com/windows/win32/api/fileapi/nf-fileapi-getfileinformationbyhandleex).
