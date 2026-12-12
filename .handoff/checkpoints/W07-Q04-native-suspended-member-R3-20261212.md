# W07 Q04 bounded native Job member observation (R3)

Prior empty Job checkpoint: cc0acbe4f5f2183adfc4c54c99c7e5bee561338d.
Frozen R3 SHA-256: 6e27ecb8a71a2b864c97a4e278c601482672b402ef03a5f0260a6733e9067931.
12 author CLI/mock checks rerun successfully; independent reviewer checked 36 ownership/reap branches.
Actual original Windows tool used existing ordinary read-only executor, exact bits verified; one CreateProcessW attempt, no resume or compiler. Exit 79 is intentional HOLD for compilation.
```json
{"after":[1,0],"before":[0,0],"before_resume":[1,1],"before_resume_in_this_job":true,"child_create_calls":1,"child_created":true,"child_resume_calls":0,"cleanup_uncertainties":[],"compile_admitted":false,"compilers_started":0,"dependency_closure_verified":false,"exit_code":125,"expected_termination_code":125,"fixed_image_sha256":"5f7b89a612c9b8af1d6456cdfcd1dbe5ca630849e79aebced9bee9a6694952ec","formal_acceptance":false,"grant_verified":false,"independent_custody":false,"plan_only":false,"schema":"q04.job-member-probe.v3","status":"OBSERVED_SUSPENDED_MEMBER_TERMINATED_ONLY","writes_observed":"not_measured"}
```
One suspended child belonged to the specific held Job and was terminated and reaped; it did not execute its application code. This does not prove descendant containment, authorized exact-stage write, actual compiler closure or personal/formal acceptance. No sandbox policy, ACL, or service changes. No Work, Codex, or paid API.
