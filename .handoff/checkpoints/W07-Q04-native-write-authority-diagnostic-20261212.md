# Q04 original Windows scoped-authority diagnostic

Original-host read-only R1a completed: primary token medium (8192), not elevated, not AppContainer, four restricting SIDs, no impersonation token detected in the primary probe. Six checked parent components were ordinary directories on an NTFS volume; DACL present, inheritance present. Observations are passive, not a continuous retained-path proof or a permissions grant.
The first attempt stopped at the token-size check and is retained along with R1a. Cold review matched four packed files and verified the Linux-only refusal cases; it did not independently invoke Windows.
Private artifact SHA-256 53424df99128542f7779c6f7761cf3185d6f4a62b14e88f5b6e5c3ca12238619.
[Microsoft restricted-token rules](https://learn.microsoft.com/en-us/windows/win32/api/securitybaseapi/nf-securitybaseapi-createrestrictedtoken): further restricting the existing token intersects its restricting SIDs; it cannot add the missing fresh authorizing SID. This is distinct from a dedicated platform-enforced single-use execution capability.
No ACL/account/machine setting changes, compiler or target execution. A supported original-host process-tree single-leaf write capability is not verified; do not broaden the workspace or change acceptance to consume the test.
