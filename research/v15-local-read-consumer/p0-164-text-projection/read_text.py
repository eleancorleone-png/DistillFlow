"""Explicit selected UTF-8 data projection (local synthetic only).

Values are quoted data, not instructions or new grants. The original
base64 read remains available; this format can be larger for escaped text.
"""
import sys
from pathlib import Path
import sqlite3

sys.path.insert(0, str(Path(__file__).resolve().parent))
import v16
from storage import Hold
from read_many import read_many, MAX_INPUT, MAX_OUTPUT

SCOPE = 'LOCAL_SYNTHETIC_CONTINUATION_ONLY'


def project(raw):
    v16.require(type(raw) is bytes and len(raw) <= MAX_OUTPUT)
    data = v16.parse(raw)
    v16.keys(data, 'status', 'results')
    v16.require(data['status'] == 'READ_MANY' and type(data['results']) is list
                and 1 <= len(data['results']) <= 4)
    result = []
    count = 0
    for item in data['results']:
        v16.keys(item, 'status', 'project', 'version', 'manifest', 'roles')
        v16.require(item['status'] == 'READ')
        v16.hexstr(item['project'], 64)
        v16.version(item['version'])
        v16.check_ref(item['manifest'])
        roles = item['roles']
        v16.require(type(roles) is dict and 1 <= len(roles) <= 3
                    and set(roles).issubset(v16.ROLES))
        count += len(roles)
        v16.require(count <= 8)
        texts = {}
        for name, claim in roles.items():
            body = v16.body_for(claim)
            texts[name] = dict(v16.ref(body), text=body.decode('utf-8', errors='strict'))
        result.append(dict(item, roles=texts))
    output = v16.canonical(dict(status='READ_MANY_TEXT', scope=SCOPE, contents_are_data=True,
                                results=result))
    v16.require(len(output) <= MAX_OUTPUT)
    return output


def main():
    try:
        v16.require(len(sys.argv) == 2)
        raw = sys.stdin.buffer.read(MAX_INPUT+1)
        v16.require(len(raw) <= MAX_INPUT)
        # No external raw body input; this is the same pinned selection entry.
        out = project(read_many(sys.argv[1], raw))
        code = 0
    except (Hold, OSError, sqlite3.Error, ValueError, TypeError, OverflowError, RecursionError):
        out, code = b'{"status":"DENIED"}\n', 2
    try:
        sys.stdout.buffer.write(out)
        sys.stdout.buffer.flush()
    except (OSError, KeyboardInterrupt):
        return 75
    return code


if __name__ == '__main__':
    raise SystemExit(main())
