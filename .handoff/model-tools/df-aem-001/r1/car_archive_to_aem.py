"""Transfer the fixed R4 archive readback to a separate private AEM store.

Only an authorized coordinator may supply the authenticated tool response.
It determines the source surface independently. The server record is not
proof of Chat origin, unattended start, or cross-service source identity.
"""
import json
import re
import sys
from hashlib import sha256

from car_receipt_adapter import relay
from storage import Hold, Store

TASK = 'CAR-AEM-R4-SMOKE-001'
EVENT = 'CAR-AEM-R4-RECEIPT-001'
STREAM = 'car:site-r4-synthetic'
FIXTURE_SHA = '09e7ba6d4750f8a77de709f1b079cb77e089bc83cfcca3363257e9c61fcdab59'
_FIELDS = {'schema','task_id','receipt_id','original_text','archive_hex','sha256',
           'archive_sha256','size','encoding','mapping','complete','inserted',
           'scope','operation','independent_custody','task_closed'}


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise Hold('DUPLICATE_RECEIPT_KEYS')
    return obj


def transfer(store, record, *, trusted_source):
    if type(trusted_source) is not str or trusted_source not in ('dot','chat'):
        raise Hold('SOURCE_CLASS_UNVERIFIED')
    if type(record) is not dict or set(record) != _FIELDS:
        raise Hold('BAD_R4_ARCHIVE_RECORD')
    if (record['schema'] != 'car.synthetic.archive.v1' or record['task_id'] != TASK
            or record['receipt_id'] != EVENT or record['encoding'] != 'utf-8'
            or record['scope'] != 'synthetic_same_host_only' or record['operation'] != 'archive_readback'
            or record['complete'] is not True or record['inserted'] is not False
            or record['independent_custody'] is not False or record['task_closed'] is not False
            or type(record['size']) is not int or not 0 < record['size'] <= 512
            or type(record['original_text']) is not str
            or len(record['original_text']) > 512 or type(record['archive_hex']) is not str
            or len(record['archive_hex']) != 2*record['size']
            or not re.fullmatch(r'[0-9A-F]+',record['archive_hex'])):
        raise Hold('BAD_R4_ARCHIVE_RECORD')
    try:
        raw = record['original_text'].encode('utf-8', errors='strict')
        doc = json.loads(raw, object_pairs_hook=_unique)
    except (ValueError, RecursionError) as e:
        raise Hold('INVALID_ARCHIVE_BYTES') from e
    expected = dict(schema='car.synthetic.receipt.v1',task_id=TASK,receipt_id=EVENT,result='pass')
    digest = sha256(raw).hexdigest()
    mapping = dict(task_id=TASK,receipt_id=EVENT,blob_sha256=digest)
    if (digest != FIXTURE_SHA or doc != expected or len(raw) != record['size'] or bytes.fromhex(record['archive_hex']) != raw
            or record['sha256'] != digest or record['archive_sha256'] != digest
            or type(record['mapping']) is not dict or record['mapping'] != mapping):
        raise Hold('R4_ARCHIVE_BYTES_OR_MAPPING_MISMATCH')
    grant=('CAR',TASK,trusted_source,STREAM)
    envelope=dict(project=grant[0],task=grant[1],source=grant[2],stream_id=grant[3],
        event_id=EVENT,part_id='receipt',kind='native_result_text',complete=True,sha256=digest)
    return dict(relay(store,envelope,raw,trusted_grant=grant,authenticated=True),
                source_store_scope='same_host_synthetic',native_subscription=False,
                source_actor_proof='not_asserted_by_record')


def main():
    if len(sys.argv)!=3 or sys.argv[2] not in ('chat','dot'):
        return 2
    try:
        data=sys.stdin.buffer.read(4097)
        if len(data)>4096:
            raise Hold('OVERSIZED_SOURCE')
        result=transfer(Store(sys.argv[1]),json.loads(data,object_pairs_hook=_unique),
                        trusted_source=sys.argv[2])
    except (OSError,ValueError,RecursionError,Hold):
        print('{"status":"hold","task_closed":false}')
        return 2
    print(json.dumps(result,sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
