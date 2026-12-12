# W07 Q04 original Windows empty Job observation R1

Follow-up to offline checkpoint fd3cc842b2387cdf0c50def4bf7b8bc05d047aee.
Desktop reconnected. The initial plain-text transfer failed byte binding and
exited 79 before executing the probe. Exact byte transfer verified reviewed
SHA-256 4fd4e2361ddd3e477b7510836a72b95e9ac62535d11372c5939a072ccf58a004
and executed the probe once. Actual Windows output:
```json
{"actual_containment_verified": false, "child_creation_attempted": false, "children_created": 0, "compile_admitted": false, "compilers_started": 0, "full_dependency_closure_verified": false, "job_limit_flags_read_back": 8192, "job_list_attribute_initialized": true, "output_pe_executions": 0, "schema": "q04.launcher-precursor.v1", "status": "HOLD_EMPTY_JOB_PRIMITIVE_OBSERVED", "write_grant_verified": false}
```
Exit 79 means HOLD remains; the read-back flag was 8192 and the empty
JOB_LIST attribute was initialized. This observed no child or filesystem
authority. No compiler was launched, no Windows stage was written, and no
outputs were executed. No Work/Codex launch or formal acceptance.
