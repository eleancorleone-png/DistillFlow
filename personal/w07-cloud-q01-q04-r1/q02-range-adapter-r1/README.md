Q02 returned-range adapter R1 (offline, Python 3.10+, no dependencies)
Use an isolated trusted checkout with exact LF Git blob bytes at 734cecfc9c6afb19182db85d9bf79d916351d578.
python -B test_range.py <archive-root>

archive() is anchored to exactly the private user-mode FILE fixture receipt and
workflow that produced job 151193174731. It independently recomputes the fixture
slice digest from the pinned C++ recipe. Only [3072,4096) was reported returned;
the requested 8192 bytes, unreturned 7168 and ETL size 32768 are not measurements
of transferred data. The interval end is excluded. No raw collector data
was replayed. The historical receipt omits the marker, nonce, actual IDs and ETL
digest. Do not synthesize them, splice another run or feed an archive report to
a live intake. Reading script inputs assumes a trusted offline checkout, not
an untrusted file picker or a permissions check.

lab() separately checks a synthetic binary projection of the *user* Sample
from that source, including FILE_ID_INFO bytes, nonce, distinct input/ETL,
generation, reader PID/TID and exact returned bytes. It treats an opaque test
object and readback as opaque, not as a decoded ETL. A caller can invent both
sides: this cannot attest the marker came from that ETL, identify the internal
OpenTraceW handle, authenticate a producer, protect a receipt or authorize
anything. Matching fields do not replace the original 5 receipts, full index,
independent pins, calibrated timestamps or kernel source scoping. No joining
to kernel manifests or other runs. Qualified bytes stay null even on a match.

Test-fixture correction: initial synthetic range_or_object negative failed
because replacing the first byte with zero did not change its actual zero
value. Changed that negative fixture only to 0x01; adapter unchanged.
