# W07 Q04 — dormant K to PR44 adapter

This component accepts an existing, immutable and already-authenticated pair
of pins from a future private carrier. It checks exact K pin identity, reader,
scope and monotonic deadline; it does not identify, enroll, authenticate,
authorize or deploy that carrier. Source base: `e63eac10bff775d8dc34de01ae3db1388613ce76`.

- The serialized holder, not K's transient stack, retains the PR44 request,
  possible partial bytes and separately staged success bytes. The holder and
  both borrowed handles stay fixed and alive through confirmed completion.
- The adapter hands K exactly 33 bytes only for PR44's confirmed EOF, before
  deadline. K must still check the expected digest and canonical frame.
  Other outcomes do not write payload bytes. A local one-shot latch prevents
  re-entry on this holder; it is not durable redemption or global replay control.
- Each public entry acquires the same per-holder, nonwaiting interlocked guard.
  A busy read, reap, or retire leaves output and attempt state untouched. This
  prevents public API reentry during temporary SPENT states. Once-zeroed,
  naturally aligned storage and exclusive holder lifetime remain requirements.
  A clear guard does not prove completion or allow a second attempt.
- An unresolved request requires the same holder and a zero-wait completion
  check. No late success, reissue, second cancel, premature clearing or
  closure. Cleanup happens only after terminal completion and actual private
  disposition by the authorized caller, which this component cannot prove.

The Windows workflow compiles this object using the frozen headers and
checks the wrapper's Q04 import and definition sets. It does not link or
run the candidate. All five production ports and the nested PR44 transport
claim remain unbound, including the ABI adapter that would associate a
production K call with its authenticated holder. Windows delayed-pending
behavior is not runtime-qualified here.

Not a deployment or original-host operation; no authority, dispatch, data
custody, personal acceptance or formal acceptance is granted.
