# Actual successor parked shared entry

The same existing successor directory now has one new `shared-entry.parked.json` referencing its existing candidate and private historical snapshot. The route has three parked entries. It was staged, flushed, hash-verified and moved without overwrite in the same directory; the three original files were unchanged. The project slot from the previous attempt was not opened.

`Get-W07SuccessorParkedAdmission.ps1` uses explicitly pinned candidate identity, historical digest, ticket digest, and route digest. It takes held read handles and never calls the lease-acquisition API that appends HELD. A mismatch holds. This is the new candidate's actual **parked** read-side entry, not the existing synthetic trial schema, and not a production Broker or capture permit.

Bind the eventual single project runtime to the same successor root; perform actual protected route validation and reservation within one shared serialization boundary, with Q02 and RT still parked. FILE must have a real authorized effect owner and current issuer, protected original holding and an enrolled protected observer. The compiled SCM candidate still cannot activate capture, nor does this staged route supply the missing references. No service, account, permission, signing root, registration or live run was created.
