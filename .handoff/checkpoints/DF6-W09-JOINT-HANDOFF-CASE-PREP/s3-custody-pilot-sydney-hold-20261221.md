# S3 one-occurrence synthetic pilot: Sydney admission hold

2026-12-21 UTC+08. Prior [pilot design](s3-custody-pilot-readiness-20261220.md). Owner approved one synthetic pilot, two bounded roles, and switching to Sydney without upgrading. No additional spend or expansion requested.

- Local Codex found no AWS CLI in the inspected local process and no temporary environment identity. Owner's AWS CloudShell separate, authenticated STS returned identity type ROLE; not evidence of scoped permissions.
- Tokyo: first output was from a composite setup phase, not proof of the exact failed API. Owner console later showed project is assigned Sydney and Tokyo unavailable; the Tokyo CloudTrail lookup explicitly denied by organization policy. No further Tokyo probe.
- Sydney (`ap-southeast-2`): Owner-run CloudShell returned `DF_STAGE=CREATE_PRIVATE_BUCKET DF_ERROR=AccessDenied` and `DF_RESULT=HOLD DF_CLEANUP=DONE_FOR_CONFIRMED_CREATES`. This version separates creation, public-access configuration and versioning, so the failure was during CreateBucket. No successfully created trial resource was reported; no writer/reader creation, object write, readback, or custody result. The Sydney rejection has not been traced to a particular AWS policy or account cause; do not infer billing or copy Tokyo's cause to Sydney.
- Stop repeated deployment attempts in this project. Recover only through a legitimately approved admin providing a private versioned test bucket and the two independently scoped roles (or equivalent separately approved environment); classify any future trial by actual evidence. A qualified alternative is possible but unverified. This hold is limited to custody and does not stop local work or model-handoff engineering.

No account ID, credential, original payload, or private resource locator archived. No V1 formal acceptance increment.
