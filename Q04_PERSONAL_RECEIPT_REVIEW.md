# Q04 Personal terminal receipt review (R53)
 
The read-only product entry is `distillflow.verify`. It contains no sender,
signer, enrollment, role configuration, or authority issuer.

- `review_retained_q04_terminal` is an SDK adapter for the existing R1 archived terminal
  receipt format. It invokes the archived `join_retained` implementation byte-for-byte
  and adds explicit non-authorization flags. The original archive is unchanged.
  Supply its existing scope, independently retained launcher and observer digest pins,
  and held raw originals. Its bounded matching status is not a current grant or
  verdict on any unresolved history.
- `reconcile_q04(expected=..., originals=..., cutoff=...)` is a **distinct, unadopted**
  prospective review profile, `DF.W07.Q04.PERSONAL.REVIEW/0.1`, not a replacement for
  NC05, R4b, protected native interfaces, or the expanded signing original. It can
  report precisely which roles' records match the nominated cut, plus a given terminal
  outcome and its digest. A matching recorded failure is not promoted into success.

For the prospective profile, the authorized independent host retains the project,
task, attempt, effect-scope label, epoch, release and manifest digests, grant ID,
authority and revocation head digests, the review cutoff (UTC seconds), and six
trusted AEM R1-shaped original bindings, in order: registrar.enroll, I.grant,
E.terminal, K.seal, W.observe, authority.tip. It separately supplies the observed
binding and exact canonical raw JSON for each. Each record binds the same scope and
its role, source and time; the grant has an exclusive expiry, the terminal has a
reported outcome/result digest, and both custodian and observer bind the terminal
raw digest. The current authority tip must align with the independently retained
cut and be active. Missing, mismatched, stale-at-cut or denied inputs remain HOLD.

The SDK **does not obtain or authenticate the trust roots, effective Windows
permissions, protected object control, trusted clock or head freshness**. Source IDs,
hashes, a coherent packet, and an equal effect-scope label do not establish role
independence, freshness, non-rollback, or isolation from old effects. Never source
both the pins and the observed originals from an untrusted candidate.
Do not export raw originals or production pins through public archives. Do not
create a replacement enrollment, retry UNKNOWN, or use a new name to discard old
history. Historical UNKNOWN/HOLD, #17 and 013-P1 independent physical evidence
remain unchanged. No approval request to alter these gates is bundled with this change.
