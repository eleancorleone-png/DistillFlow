from datetime import datetime,timezone
from unittest import TestCase
from writer_event_projection import classify

leaf=r"C:\fixtures\run\exact.etl"
x=b'''<Event xmlns="http://schemas.microsoft.com/win/2004/08/events/event"><System><Provider Name="Microsoft-Windows-Security-Auditing" Guid="{54849625-5478-4994-a5ba-3e3b0328c30d}"/><EventID>4663</EventID><Keywords>0x8020000000000000</Keywords><TimeCreated SystemTime="2026-01-01T00:00:01.0000000Z"/><EventRecordID>43</EventRecordID><Channel>Security</Channel></System><EventData><Data Name="SubjectUserSid">S-1-5-21-1-2-3-1001</Data><Data Name="SubjectLogonId">0xa1</Data><Data Name="ProcessId">0x42</Data><Data Name="ProcessName">C:\\fixtures\\writer.exe</Data><Data Name="HandleId">0x29</Data><Data Name="ObjectType">File</Data><Data Name="ObjectName">C:\\fixtures\\run\\exact.etl</Data><Data Name="AccessMask">0x2</Data></EventData></Event>'''
def run(*rows, match=lambda _:True):
    return classify(rows,leaf=leaf,after=datetime(2026,1,1,tzinfo=timezone.utc),
        before=datetime(2026,1,1,0,0,2,tzinfo=timezone.utc),initial_record=42,
        independently_match_process_lifetime=match)
class Probe(TestCase):
    def test_expected_observation_dedup(self):
        result,pins=run(x,x)
        self.assertEqual(result,"LOCAL_WRITE_ACCESS_OBSERVED_NOT_EXCLUSIVE")
        self.assertEqual(len(pins),1)
    def test_no_event(self): self.assertEqual(run()[0],"WRITER_UNVERIFIED")
    def test_unmatched_lifetime(self):
        self.assertEqual(run(x,match=lambda _:False)[0],"WRITER_UNVERIFIED")
    def test_scope_and_fields(self):
        for before,after in [(b"4663",b"4656"),(b"Security</Channel>",b"Other</Channel>"),
            (b"exact.etl",b"other.etl"),(b">43<",b">42<"),(b">0x2<",b">0x1<"),
            (b"00:00:01",b"00:00:03"),(b">0x29<",b">0x0<"),(b"SubjectUserSid",b"UnknownSid"),
            (b"8020000000000000",b"8010000000000000")]:
            with self.subTest(field=before):
                self.assertEqual(run(x.replace(before,after))[0],"WRITER_UNVERIFIED")
    def test_two_principals_never_certifies_one(self):
        alt=x.replace(b">43<",b">44<").replace(b"-1001",b"-1002")
        self.assertEqual(run(x,alt)[0],"WRITER_UNVERIFIED")
    def test_same_record_conflicts(self):
        self.assertEqual(run(x,x.replace(b"-1001",b"-1002"))[0],"WRITER_UNVERIFIED")
