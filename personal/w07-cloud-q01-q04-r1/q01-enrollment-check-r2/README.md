# Q01 R2 registered verifier — offline only

Run `python -IB test_pinned.py PATH_TO_Q01_R1_DIRECTORY` with Python 3.12 and
cryptography (tested 50.0.0). The test loads unchanged enrollment.py only after
checking its exact SHA256. No persistent keys, account access or native actions.
Use LF bytes for the original source.

R1 authenticated signatures relative to supplied keys. The regression case
r1_reproduced fixes every projected field but supplies two new signing keys and
new valid signatures. That cryptographic match was never authority. R2 requires
a previously constructed Verifier holding a TrustedConfig and immutable copies
of the expected projection and challenge. Candidate keys are assertions only.
The fixture project and ordered role keys are bound via a canonical keyset
digest inside both signatures. No change to a product wire format is implied.

This tests fixed-verifier consistency, not who configured it. All signing
fixtures use ephemeral test keys in the same interpreter. No protection against
replacing the verifier/configuration, changing Python code, or rolling back
the whole process is claimed. An identical tuple can still match again; no
freshness, one-time use or real enrollment is established. R1 D1/D2 limits
remain. No W07 authorization, linking, dispatch, or release.
