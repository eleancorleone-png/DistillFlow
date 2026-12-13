# Q03 return-to-host comparison R1

Read only, Python 3.10+, no dependency or ETW calls. Run in this folder, one lane at a time. The references are authenticated-connector excerpts of two distinct cloud jobs (not full logs, ETLs or native readback). SHA-256 covers each marker starting at DF_Q03 through the closing brace, excluding timestamp/newline. Never combine jobs or borrow their attempt IDs, registrations, or approvals.

- python -I -B preflight.py --test
- python -I -B preflight.py FILE
- python -I -B preflight.py RT
- python -I -B preflight.py FILE --platform  (or RT; build and process width only)
- python -I -B preflight.py FILE --template  (or RT)
- PowerShell: Get-Content -Raw -LiteralPath .\my-file-plan.json | python -I -B preflight.py FILE --compare

--compare takes one UTF-8 JSON plan on stdin, maximum 16 KiB. Never send paths, keys or original data. bindings are unique lowercase 64-hex reference digests from the authorized caller's registry, domain-separated by field, host, lane and generation. A reference here is only a claim: not accessed, never trusted. Use null for unavailable. source_sha256 and (RT only) monitor_sha256 compare exact CRLF bytes of the cloud sources, not a production allowlist. Compare each actual manifested local build separately. Build drift does not prove incompatibility. FILE is only PRIVATE_E3, never fallback to sequential E2. RT preserves exact legacy test, including zero offset and null target. Unknown fields, missing sections and duplicate keys fail closed. Exit 0 means a report was generated, NEVER authorization, even when plan_differences is empty.

The two reports name the remaining required inputs. In both: fresh exclusive ETW slot (Q02, Q03 FILE, RT serialized), current scoped admission and protected, independent readback from the same attempt are not supplied. Unknown termination means reconcile, not retry. No authorization, execution, workload generation, positive source selection, seal, or release is performed here. A positive case needs genuine native lane-specific unsigned STOP increase without wrapping, not EventsLost, dropped queue entries, marker counts, paired clouds, or an edited input.
