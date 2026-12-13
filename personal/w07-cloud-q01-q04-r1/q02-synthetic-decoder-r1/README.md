# Q02 — synthetic EVENT_RECORD projection, x64, R1

Run from this directory: python -B test_decoder.py ../q02-kernel-schema-r1/windows-receipt.json
(Python 3.10+, stdlib). Use exact LF bytes of Git blob 3b202cc3a0b74d0ed9bcb2e37d06d3edf3419e1f.
Only the manifest metadata was read on Windows (run 49154176572, commit 07c1e0d0585fe46a1007ab60fa6b7740c882e106).
This decoder test runs offline and never accepts a path to raw events or ETL.

The installed manifest probe matched all 18 input types and ordered names against
https://github.com/microsoft/Tx/blob/master/Generated/Microsoft_Windows_Kernel_File.cs .
It used fixed input descriptors; other returned descriptor fields could reflect
the query itself. This is NOT confirmation that live events have these headers.
The diagnostic projection admits exactly those descriptors with the synthetic
64-bit header flag only, flat little-endian UserData of 48/48/20 bytes,
strict integer types, exact length, and one pair. No generic TDH support.
See https://learn.microsoft.com/en-us/windows/win32/api/evntcons/ns-evntcons-event_record ,
https://learn.microsoft.com/en-us/windows/win32/api/evntcons/ns-evntcons-event_header ,
https://learn.microsoft.com/en-us/windows/win32/api/evntprov/ns-evntprov-event_descriptor .

V0 ThreadId is an opaque pointer, not a user TID. ExtraInformation is checked as
a raw number only, not interpreted as bytes transferred. The two read payloads
are both 48 bytes: descriptor version, not length, selects the schema.
The expected attempt, generation, session, volume/file identity, IRP, FileObject,
FileKey, thread, PID and ordering are injected test pins, not authenticated.
Equal header PIDs and zero flags are fixture constraints, not universal Windows rules.
This does not resolve IRP reuse, demonstrate file identity from kernel pointers,
or prove control of the collection source. All results HOLD_SOURCE_SCOPE.
No trace, user data, original machine, kernel session, admission or release.
