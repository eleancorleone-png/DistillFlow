# Q01 terminal object prototype: Linux fixture only

Run `python3 -IB test_store.py PATH_TO_terminal_intake.py` on Linux with a local
filesystem supporting directory fsync, hard links and flock. The pinned dependency
is .handoff/model-tools/q01-terminal-intake-r1/terminal_intake.py from
44d42bdb4715061fc2e6781b1be38fd371aca6a0. Use LF bytes; the test checks SHA256
before loading. Only test-created files in temporary owner-only directories are used.

Binding separates attempt ID and terminal nonce. The caller supplies a keyset ID,
generation and exact input pins. Neither their provenance nor a real relationship
between a sender and its ACK is established. The offline file stores a versioned
header, the unmodified synthetic 116-byte terminal and the opaque test ACK.

publish reserves an attempt with exclusive create, syncs its directory, checks
the actual inode and serialized bytes, and publishes a second name by hard link
without overwrite. Acknowledgement follows directory sync and readback. Both names
must point to the same owner-read-only regular object; root and file identity are
embedded in the header. Keep the returned ObjectPin separately for continuity.
All errors including OS exceptions mean HOLD; never infer authorization, retry
or delete a partial. readback without an earlier pin only compares the surviving
objects and supplied inputs. It cannot establish that a commit was acknowledged.

The two child-process exits are before publication and after publication sync
but before return. Negative duplicate tests are storage calls on disposable test
data, not replay of a real attempt. There is no delivery or credential handling.
No power-cut guarantee, Windows NTFS proof, hostile administrator/owner defense,
inode-reuse defense after complete deletion, authority, rollback defense or
independent storage. Filesystem metadata and cooperating local writers are trusted.
No cross-process role separation implied. Decision remains HOLD_NO_LINK.
