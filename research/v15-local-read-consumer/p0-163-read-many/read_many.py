"""Read multiple explicitly selected versions in one pinned local snapshot.

Synthetic local prototype; external pins are not access authorization.
The original P162 modules are unmodified. No creation, write, provider or retry.
"""
import sys
from pathlib import Path
import sqlite3

sys.path.insert(0, str(Path(__file__).resolve().parent))
from storage import Store, Hold
import v16

MAX_INPUT = 65536
MAX_OUTPUT = 393216
MAX_SELECTIONS = 4
MAX_ROLES = 8


def read_many(path, raw):
    v16.require(type(raw) is bytes and len(raw) <= MAX_INPUT)
    q = v16.parse(raw)
    v16.keys(q, 'checkpoint', 'project', 'selections')
    v16.check_checkpoint(q['checkpoint'])
    v16.hexstr(q['project'], 64)
    selections = q['selections']
    v16.require(type(selections) is list and 1 <= len(selections) <= MAX_SELECTIONS)
    requests = []
    for entry in selections:
        v16.keys(entry, 'selection', 'roles')
        request = dict(checkpoint=q['checkpoint'], project=q['project'],
                       selection=entry['selection'], roles=entry['roles'])
        requests.append(v16.parse_request('read', v16.canonical(request)))
    v16.require(sum(len(r['roles']) for r in requests) <= MAX_ROLES)
    with Store(path)._db() as db:
        db.execute('BEGIN')
        v16.require(v16.has_v16(db))
        v16.require(v16.checkpoint(db) == q['checkpoint'])
        projects = v16.validate_index(db)
        chain = projects.get(q['project'])
        v16.require(chain is not None)
        versions = [max(chain) if r['selection']['type'] == 'CURRENT'
                    else r['selection']['version'] for r in requests]
        v16.require(len(set(versions)) == len(versions))
        results = [v16.parse(v16.inspect(db, 'read', r, projects)) for r in requests]
        output = v16.canonical({'status': 'READ_MANY', 'results': results})
        v16.require(len(output) <= MAX_OUTPUT)
        return output


def main():
    try:
        v16.require(len(sys.argv) == 2)
        raw = sys.stdin.buffer.read(MAX_INPUT+1)
        v16.require(len(raw) <= MAX_INPUT)
        body = read_many(sys.argv[1], raw)
        code = 0
    except (Hold, OSError, sqlite3.Error, ValueError, TypeError, OverflowError, RecursionError):
        body, code = b'{"status":"DENIED"}\n', 2
    try:
        sys.stdout.buffer.write(body)
        sys.stdout.buffer.flush()
    except (OSError, KeyboardInterrupt):
        return 75
    return code


if __name__ == '__main__':
    raise SystemExit(main())
