"""Exhaustive offline cases on ordinary data; no file or platform operations."""
from itertools import product
from archive_status import Fact, Raw, Index, archive_status

counts = {}
for f,r,i,s,t,b,d in product(Fact,Raw,Index,(False,True),(False,True),(False,True),(False,True)):
    actual=archive_status(f,r,i,same_scope=s,trusted_execution_fact=t,bound_raw_identity_and_bytes=b,target_readback=d)
    expected="UNKNOWN"
    if s and t:
        if f is Fact.NOT_RUN and not b and not d and r is not Raw.VERIFIED: expected="NOT_RUN"
        if f is Fact.EXECUTED and r is Raw.MISSING and not b and not d: expected="EXECUTED_RAW_MISSING"
        if f is Fact.EXECUTED and r is Raw.VERIFIED and b and d:
            if i is Index.BROKEN: expected="INDEX_BROKEN"
            if i is Index.BOUND: expected="VERIFIED_FOR_SCOPE"
    assert actual==expected
    counts[actual]=counts.get(actual,0)+1
assert sum(counts.values())==768
for v in (1,"true",None):
    assert archive_status(Fact.EXECUTED,Raw.VERIFIED,Index.BOUND,same_scope=v,trusted_execution_fact=True,bound_raw_identity_and_bytes=True,target_readback=True)=="UNKNOWN"
print(counts)
