"""One fixed, synthetic CAR Sites receipt -> private local AEM.
The caller selects the trusted Site MCP read tool outside receipt data.
This does not authenticate the UI that submitted the receipt, claim a native
subscription or acknowledge any upstream outbox row. No network in this CLI.
"""
from hashlib import sha256
import json
import sys

from car_receipt_adapter import relay
from storage import Hold, Store

TASK = 'CAR-AEM-R3-SMOKE-001'
EVENT = 'CAR-AEM-R3-RECEIPT-001'
STREAM = 'car:site-r3-synthetic'
ORIGINAL = ('{"schema":"car.synthetic.receipt.v1","task_id":"CAR-AEM-R3-SMOKE-001",'
            '"receipt_id":"CAR-AEM-R3-RECEIPT-001","result":"pass"}')
_FIELDS = {'schema','task_id','receipt_id','original_text','sha256','size',
           'encoding','complete','inserted','scope','task_closed'}


def preserve_readback(store, record, *, trusted_source):
    if type(trusted_source) is not str or trusted_source not in ('chat','dot'):
        raise Hold('SOURCE_CLASS_UNVERIFIED')
    grant = ('CAR', TASK, trusted_source, STREAM)
    raw = ORIGINAL.encode('utf-8')
    expected = dict(schema='car.synthetic.outbox.v1',task_id=TASK,receipt_id=EVENT,
                    original_text=ORIGINAL,sha256=sha256(raw).hexdigest(),size=len(raw),
                    encoding='utf-8',complete=True,inserted=False,scope='synthetic_only',
                    task_closed=False)
    if (type(record) is not dict or set(record) != _FIELDS
            or any(type(record[k]) is not type(v) or record[k] != v
                   for k,v in expected.items())):
        raise Hold('FIXTURE_READBACK_NOT_VERIFIED')
    envelope = dict(project=grant[0],task=grant[1],source=grant[2],stream_id=grant[3],
                    event_id=EVENT,part_id='receipt',kind='native_result_text',
                    complete=True,sha256=expected['sha256'])
    result = relay(store,envelope,raw,trusted_grant=grant,authenticated=True)
    return dict(result, source_actor_qualification='not_proven_by_record',
                wire_payload_scope='synthetic_only')


def main():
    if len(sys.argv) not in (3,4) or (sys.argv[1],len(sys.argv)) not in (('init',3),('archive-readback',4)):
        return 2
    try:
        if sys.argv[1] == 'init':
            Store.create(sys.argv[2])
            value = dict(status='created_private')
        else:
            def unique(pairs):
                m = dict(pairs)
                if len(m) != len(pairs):
                    raise Hold('DUPLICATE_KEYS')
                return m
            data=sys.stdin.buffer.read(4097)
            if len(data)>4096:
                raise Hold('OVERSIZED_RECORD')
            value=preserve_readback(Store(sys.argv[2]),json.loads(data,object_pairs_hook=unique),trusted_source=sys.argv[3])
        print(json.dumps(value,sort_keys=True))
        return 0
    except (OSError,ValueError,Hold,RecursionError):
        print('{"status":"hold","task_closed":false}')
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
