# 066 · Keep W08 prepared output bound to the verified inputs

Existing live W08 and restart paths now share the existing exact delivery check. The fixed prepared packet must preserve the original task, checked intent, authorized bytes, frozen source, consumed approval and unsent state, including exact final encoded bytes. Both paths compare the assembled data against the actual checked inputs, not against claims in the newly assembled packet. They still make their last current-authorization/expiry check immediately before returning verified bytes.

If the final inputs or bytes disagree, withhold the whole packet. No new command, output path, stored result, permission, fallback or retry was added. This is defensive integrity checking in the fixed public synthetic path; it does not establish real cross-project or model use or formal qualifications. The existing local 041/053 HOLDs remain. See [hosted checks](test-logs.md) and [independent evaluation](independent-review.md).
